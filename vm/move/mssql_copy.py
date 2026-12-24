"""The files written by pg_copy.dump (one PostgreSQL database) into the tables of a SQL Server database.

The tables are there already (db/migrations/001-create-tables.sql). Everything goes in as one transaction; afterwards every
row is read back from SQL Server and compared, value by value, with the file it came from."""
import collections
import gzip
import hashlib
import json
from pathlib import Path

# only of use in the cloud: a copy of the fee list for reports there, and copies that saved traffic
LEFT_OUT = {'fee_data_list': 'a copy for reports, made again from the same fees in the cloud; the program does not read it',
            'bm_snapshots': 'copies that saved traffic to the cloud'}
_BACK = {'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t', 'v': '\v'}


def _text(cell):
    if '\\' not in cell:
        return cell
    out, i = [], 0
    while i < len(cell):
        ch = cell[i]
        if ch == '\\':
            i += 1
            ch = _BACK.get(cell[i], cell[i])
        out.append(ch)
        i += 1
    return ''.join(out)


def _reader(kind):
    if kind in ('bigint', 'integer', 'smallint'):
        return int
    if kind in ('double precision', 'real'):
        return float
    if kind == 'bytea':
        return lambda s: bytes.fromhex(_text(s)[2:])
    if kind == 'text' or kind.startswith('character varying'):
        return _text
    raise ValueError('a column of the kind %s was not expected' % kind)


def read_rows(folder, t):
    """The rows of one table, as they were in the cloud."""
    make = [_reader(c['type']) for c in t['columns']]
    path = Path(folder) / (t['name'] + '.copy.gz')
    if not t['rows'] or not path.is_file():
        return
    with gzip.open(path, 'rt', encoding='utf-8', newline='\n') as f:
        for line in f:
            cells = line.rstrip('\n').split('\t')
            if len(cells) != len(make):
                raise ValueError('%s: a row does not have the right number of columns' % t['name'])
            yield tuple(None if c == '\\N' else m(c) for m, c in zip(make, cells))


def _mark(row):
    h = hashlib.sha256()
    for v in row:
        b = b'\0' if v is None else b'b' + bytes(v) if isinstance(v, (bytes, bytearray)) else b's' + v.encode('utf-8', 'surrogatepass') if isinstance(v, str) else b'n' + repr(float(v)).encode() if isinstance(v, float) else b'n' + str(int(v)).encode()
        h.update(len(b).to_bytes(8, 'big') + b)
    return h.digest()


def _q(n):
    return '[' + str(n).replace(']', ']]') + ']'


def tables(cur):
    cur.execute("SELECT t.name,c.name,c.is_identity FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id WHERE t.schema_id=SCHEMA_ID('dbo') ORDER BY t.name,c.column_id")
    out = collections.OrderedDict()
    for name, col, ident in cur.fetchall():
        out.setdefault(name, {})[col] = bool(ident)
    return out


def _order(cur, names):
    """Tables that others point to come first."""
    cur.execute('SELECT OBJECT_NAME(parent_object_id),OBJECT_NAME(referenced_object_id) FROM sys.foreign_keys')
    after = collections.defaultdict(set)
    for a, b in cur.fetchall():
        after[a].add(b)
    out = []

    def put(n):
        if n in out:
            return
        for m in after[n]:
            put(m)
        out.append(n)
    for n in names:
        put(n)
    return out


def rows_there(cur):
    cur.execute("SELECT COALESCE(SUM(p.rows),0) FROM sys.partitions p JOIN sys.tables t ON t.object_id=p.object_id WHERE p.index_id IN (0,1) AND t.schema_id=SCHEMA_ID('dbo')")
    return int(cur.fetchone()[0])


def plan(cur, folder):
    s = json.loads((Path(folder) / 'schema.json').read_text(encoding='utf-8'))
    there, wrong = tables(cur), []
    if not there:
        raise RuntimeError('The database has no tables yet. Run 001-create-tables.sql first.')
    todo = {}
    for t in s['tables']:
        if t['name'] in LEFT_OUT:
            continue
        if t['name'] not in there:
            wrong.append('table ' + t['name'])
            continue
        wrong += ['column %s.%s' % (t['name'], c['name']) for c in t['columns'] if c['name'] not in there[t['name']]]
        todo[t['name']] = t
    if wrong:
        raise RuntimeError('The new database does not have: ' + ', '.join(wrong) + '. Nothing was changed.')
    return s, there, [todo[n] for n in _order(cur, list(there)) if n in todo]


def load(cx, folder, say=print):
    """Empties the tables, reads the files in and compares. The caller's connection must be an administrator's."""
    cur = cx.cursor()
    s, there, todo = plan(cur, folder)
    last = {x['table']: int(x['last']) for x in s['sequences'] if x['table'] and x['called']}
    try:
        for n in reversed(_order(cur, list(there))):
            cur.execute('DELETE FROM dbo.' + _q(n))
        for t in todo:
            name, cols = _q(t['name']), [c['name'] for c in t['columns']]
            ident = any(there[t['name']][c] for c in cols)
            if t['rows']:
                if ident:
                    cur.execute('SET IDENTITY_INSERT dbo.%s ON' % name)
                sql = 'INSERT INTO dbo.%s(%s) VALUES(%s)' % (name, ','.join(map(_q, cols)), ','.join('?' * len(cols)))
                for row in read_rows(folder, t):
                    try:
                        cur.execute(sql, row)
                    except Exception as exc:
                        raise RuntimeError('%s: a row was refused: %s' % (t['name'], str(exc)[-300:])) from None
                if ident:
                    cur.execute('SET IDENTITY_INSERT dbo.%s OFF' % name)
        wrong = compare(cur, folder, todo, say)
        if wrong:
            raise RuntimeError('Not the same after reading back: ' + ', '.join(wrong))
        cx.commit()
    except BaseException:
        cx.rollback()
        raise
    for name, n in last.items():         # the next number goes on after the last one that was ever given
        if any(there.get(name, {}).values()):
            cur.execute("DBCC CHECKIDENT(N'dbo.%s',RESEED,%d) WITH NO_INFOMSGS" % (name, n))
    cx.commit()
    return todo


def compare(cur, folder, todo, say=print):
    wrong = []
    for i, t in enumerate(todo):
        want = collections.Counter(_mark(r) for r in read_rows(folder, t))
        cur.execute('SELECT %s FROM dbo.%s' % (','.join(_q(c['name']) for c in t['columns']), _q(t['name'])))
        n = 0
        while True:
            part = cur.fetchmany(200)
            if not part:
                break
            for r in part:
                n += 1
                want[_mark(r)] -= 1
        ok = n == t['rows'] and not any(want.values())
        say('  %2d / %d  %-36s %8d rows  %s' % (i + 1, len(todo), t['name'], n, 'same' if ok else 'NOT THE SAME'))
        if not ok:
            wrong.append(t['name'])
    return wrong
