"""SQL Server behind the same small interface as db_backend (the company's own server, vm/).

The program's statements are written for PostgreSQL. Here each one is put into SQL Server's words (once; the result is
kept), values always travel as parameters, and a row comes back exactly as from PostgreSQL. The tables are made by the
numbered files in db/migrations, run by an administrator: this program's login may only read and write rows, so
"CREATE TABLE IF NOT EXISTS" and the like are not sent at all."""
import json
import os
import queue
import re
import threading
import time
from urllib.parse import parse_qs, unquote, urlsplit

import mssql_python as _drv

COLLATE = 'Latin1_General_100_CS_AS_KS_WS_SC'      # as the tables: A and a are different
LOOSE = 'Latin1_General_100_CI_AS_KS_WS_SC'        # LIKE finds both, as in PostgreSQL's ILIKE
LOCK_WAIT = 60000


class DatabaseError(Exception):
    sqlstate = None
    number = 0


class IntegrityError(DatabaseError):
    sqlstate = '23000'


class OperationalError(DatabaseError):
    pass


_LOST = {'08001', '08S01', '08003', '08007', 'HYT00', 'HYT01', '01000'}


def _translated_error(exc):
    text = re.sub(r'^Driver Error: .*?; DDBC Error: ', '', str(exc))[:900]
    number, state = getattr(exc, 'native_error', 0) or 0, getattr(exc, 'sqlstate', None)
    if isinstance(exc, _drv.IntegrityError):
        out = IntegrityError(text)
        state = '23505' if number in (2601, 2627) else '23000'
    elif isinstance(exc, _drv.OperationalError) or state in _LOST or number in (1205, 1222):
        out = OperationalError(text)
    else:
        out = DatabaseError(text)
    out.number = number
    out.sqlstate = '42P01' if number == 208 else state
    return out


# ── the tables as they are in this server: which column is what ──────────────────────────────────────────────────────
_SCHEMA = {}
_SCHEMA_LOCK = threading.Lock()


def _read_schema(raw):
    cur = raw.cursor()
    cur.execute("SELECT t.name,c.name,y.name,c.max_length,c.collation_name FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id "
                "JOIN sys.types y ON y.user_type_id=c.user_type_id WHERE t.schema_id=SCHEMA_ID('dbo') ORDER BY t.name,c.column_id")
    out = {}
    for table, col, kind, size, coll in cur.fetchall():
        if kind == 'nvarchar':
            kind = 'NVARCHAR(%s) COLLATE %s' % ('MAX' if size < 0 else size // 2, coll)
        elif kind == 'varbinary':
            kind = 'VARBINARY(MAX)'
        elif kind == 'float':
            kind = 'FLOAT(53)'
        out.setdefault(table, {})[col] = kind.upper() if ' COLLATE ' not in kind else kind
    raw.rollback()
    return out


# ── from PostgreSQL's words to SQL Server's ──────────────────────────────────────────────────────────────────────────
_RESERVED = ('key', 'file')     # the columns whose names are words of SQL Server
_LITERAL = re.compile(r"'(?:[^']|'')*'")
_MARK = re.compile('\x01(\\d+)\x02')


def _split(text):
    """The parts between the commas that are not inside brackets."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        elif ch == ',' and not depth:
            out.append(text[start:i].strip())
            start = i + 1
    out.append(text[start:].strip())
    return out


def _closing(text, at):
    depth = 0
    for i in range(at, len(text)):
        depth += {'(': 1, ')': -1}.get(text[i], 0)
        if not depth:
            return i
    raise ValueError('brackets')


def _columns(text):
    return re.sub(r'(?<![\w.\[@])((?:\w+\.)?)(%s)(?![\w(\]])' % '|'.join(_RESERVED), lambda m: m.group(1) + '[' + m.group(2) + ']', text)


class Plan:
    """One statement: the text to send, which values go where, and what the answer means."""
    __slots__ = ('sql', 'order', 'lists', 'quiet', 'kind', 'text', 'whole')

    def __init__(self, sql, order, lists=(), quiet=False, kind='run', text=(), whole=()):
        self.sql, self.order, self.lists, self.quiet, self.kind = sql, order, frozenset(lists), quiet, kind
        self.text, self.whole = frozenset(text), frozenset(whole)      # values for a text column, and for a whole-number column


_DDL = re.compile(r'^\s*(?:CREATE\s+(?:UNIQUE\s+)?(?:TABLE|INDEX|EXTENSION|SEQUENCE)|ALTER\s+TABLE|DROP\s+(?:TABLE|INDEX)|COMMENT\s+ON|REVOKE|GRANT)\b', re.I)


def translate(query, schema):
    q = query.strip().rstrip(';').strip()
    if re.match(r'^PRAGMA\s+(?:journal_mode|busy_timeout|synchronous|wal_autocheckpoint)', q, re.I):
        return Plan('', [], kind='none')
    m = re.match(r'^PRAGMA\s+table_info\((\w+)\)$', q, re.I)
    if m:
        return Plan("SELECT ORDINAL_POSITION-1,COLUMN_NAME,DATA_TYPE,IS_NULLABLE,COLUMN_DEFAULT,0 FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA='dbo' AND TABLE_NAME=N'%s' ORDER BY ORDINAL_POSITION" % m.group(1), [])
    if _DDL.match(q):
        return Plan('', [], kind='none')
    if re.match(r'^BEGIN\s+IMMEDIATE', q, re.I):
        return Plan(_lock(749210110), [], kind='run')
    m = re.match(r'^SELECT\s+pg_advisory_xact_lock\((\d+)\)$', q, re.I)
    if m:
        return Plan(_lock(int(m.group(1))), [], kind='run')
    m = re.match(r"^SET\s+LOCAL\s+lock_timeout\s*=\s*'(\d+)(ms|s)'$", q, re.I)
    if m:
        return Plan('SET LOCK_TIMEOUT %d' % (int(m.group(1)) * (1000 if m.group(2).lower() == 's' else 1)), [])
    if re.match(r'^SET\s+(?:LOCAL\s+)?(?:statement_timeout|idle_in_transaction)', q, re.I):
        return Plan('', [], kind='none')
    fixed = _FIXED.get(' '.join(q.split()))
    if fixed:
        return Plan(fixed, list(range(fixed.count('?'))))
    if re.search(r'::jsonb?\b|\bjsonb_\w+|->|\bstring_agg\b|\bmd5\s*\(|\bpg_\w+', _LITERAL.sub("''", q), re.I):
        raise DatabaseError('This statement has no SQL Server version: ' + ' '.join(q.split())[:200])

    literals = []

    def keep(m):
        literals.append(m.group(0))
        return '\x01%d\x02' % (len(literals) - 1)
    q = _LITERAL.sub(keep, q)
    count = [0]

    def number(_):
        count[0] += 1
        return '@%d@' % (count[0] - 1)
    q = re.sub(r'\?|%s', number, q)
    q = q.replace('"', '')
    q = re.sub(r'\bpublic\.(?=\w)', 'dbo.', q, flags=re.I)
    q = re.sub(r'\bsqlite_master\b', '#sqlite_master', q)
    lists = set()
    quiet = False
    text, whole = set(), set()
    kinds_of = _kinds(q, schema)
    for m in re.finditer(r'(\w+)\s*(?:=|<>|!=|<=|>=|<|>)\s*@(\d+)@', q):
        kind = kinds_of.get(m.group(1), '')
        (text if kind.startswith('NVARCHAR') else whole if kind in ('INT', 'BIGINT') else set()).add(int(m.group(2)))

    # who is meant by a table's name
    insert = re.match(r'^INSERT\s+(OR\s+IGNORE\s+)?INTO\s+(?:dbo\.)?(\w+)\s*(\()?', q, re.I)
    if insert:
        q, quiet = _insert(q, insert, schema, text, whole)
    else:
        m = re.search(r'\bRETURNING\s+(.+)$', q, re.I | re.S)
        if m:
            wanted, q = m.group(1).strip(), q[:m.start()].rstrip()
            out = 'OUTPUT ' + ','.join('INSERTED.' + c for c in _split(wanted))
            if re.match(r'^DELETE\b', q, re.I):
                out = out.replace('INSERTED.', 'DELETED.')
            w = _top(q, r'\bWHERE\b')
            q = q[:w] + out + ' ' + q[w:] if w >= 0 else q + ' ' + out
        if re.search(r'\bFOR\s+UPDATE\b', q, re.I):
            q = re.sub(r'\s+FOR\s+UPDATE(\s+OF\s+\w+)?(\s+NOWAIT|\s+SKIP\s+LOCKED)?\s*$', '', q, flags=re.I)
            q = re.sub(r'(\bFROM\s+(?:dbo\.)?\w+)', r'\1 WITH (UPDLOCK,ROWLOCK)', q, count=1, flags=re.I)

    # x = ANY(?) with a list
    def any_of(m):
        i = int(m.group(1))
        lists.add(i)
        return ' IN (SELECT value COLLATE %s FROM OPENJSON(@%d@))' % (COLLATE, i)
    q = re.sub(r'\s*=\s*ANY\s*\(\s*@(\d+)@\s*\)', any_of, q, flags=re.I)

    # LIKE: both upper and lower case, \ keeps the next sign as it is, and [ means itself
    def like(m):
        value = m.group(2)
        if value.startswith('\x01'):
            i = int(value[1:-1])
            literals[i] = literals[i].replace('[', '\\[')
        else:
            value = "REPLACE(%s,N'[',N'\\[')" % value
        return ' COLLATE %s %sLIKE %s ESCAPE N\'\\\'' % (LOOSE, (m.group(1) or '').upper(), value)
    q = re.sub(r'\s+(NOT\s+)?I?LIKE\s+(\x01\d+\x02|@\d+@)', like, q, flags=re.I)

    def length(m):
        name = m.group(1).split('.')[-1]
        tables = [t for t in schema if re.search(r'\b%s\b' % re.escape(t), q)]
        kinds = {schema[t][name] for t in tables if name in schema[t]}
        return 'DATALENGTH(%s)' % m.group(1) if kinds and all(k.startswith('VARBINARY') for k in kinds) else '(DATALENGTH(%s)/2)' % m.group(1)
    q = re.sub(r'\b(?:OCTET_)?LENGTH\s*\(\s*([\w.]+)\s*\)', length, q, flags=re.I)
    q = re.sub(r'\bSUBSTR\s*\(', 'SUBSTRING(', q, flags=re.I)
    if re.search(r'\bto_regclass\s*\(', q, re.I):
        literals[:] = [x.replace("'public.", "'dbo.") for x in literals]
        q = re.sub(r'\bto_regclass\s*\(', 'OBJECT_ID(', q, flags=re.I)
    q = re.sub(r'\bcurrent_schema\s*\(\s*\)', 'SCHEMA_NAME()', q, flags=re.I)
    q = re.sub(r'\binformation_schema\.(\w+)', lambda m: 'INFORMATION_SCHEMA.' + m.group(1).upper(), q, flags=re.I)
    if 'INFORMATION_SCHEMA.' in q:
        q = re.sub(r'\b(table_name|table_schema|column_name|data_type|ordinal_position|is_nullable|column_default)\b', lambda m: m.group(1).upper(), q, flags=re.I)
    q = re.sub(r'\b([\w.]+)::text\b', r'CAST(\1 AS NVARCHAR(MAX))', q, flags=re.I)
    q = re.sub(r'\bCAST\s*\((.+?)\s+AS\s+TEXT\s*\)', r'CAST(\1 AS NVARCHAR(MAX))', q, flags=re.I)

    # LIMIT n [OFFSET m]  ->  OFFSET m ROWS FETCH NEXT n ROWS ONLY (which needs an ORDER BY)
    while True:
        m = re.search(r'\bLIMIT\s+(\d+|@\d+@)(?:\s+OFFSET\s+(\d+|@\d+@))?', q, re.I)
        if not m:
            break
        head = q[:m.start()].rstrip()
        inner = head.count('(') - head.count(')')      # how deep the LIMIT itself stands
        depth, ordered = 0, False
        for x in re.finditer(r'[()]|\bORDER\s+BY\b|\bSELECT\b', head, re.I):
            w = x.group(0).upper()
            if w == '(':
                depth += 1
            elif w == ')':
                depth -= 1
            elif depth == inner:
                ordered = w.startswith('ORDER')
        q = head + ('' if ordered else ' ORDER BY (SELECT NULL)') + ' OFFSET %s ROWS FETCH NEXT %s ROWS ONLY' % (m.group(2) or '0', m.group(1)) + q[m.end():]

    q = _columns(q)
    q = _MARK.sub(lambda m: 'N' + literals[int(m.group(1))], q)
    order = []

    def place(m):
        order.append(int(m.group(1)))
        return '?'
    q = re.sub(r'@(\d+)@', place, q)
    return Plan(q, order, lists, quiet, 'run', text, whole)


def _top(q, word):
    """Where this word stands outside every bracket (or -1)."""
    depth = 0
    for m in re.finditer(r'[()]|' + word, q, re.I):
        if m.group(0) == '(':
            depth += 1
        elif m.group(0) == ')':
            depth -= 1
        elif not depth:
            return m.start()
    return -1


def _kinds(q, schema):
    """{column: kind} for the tables a statement names (left out when two tables disagree)."""
    out = {}
    for t in schema:
        if re.search(r'\b%s\b' % re.escape(t), q):
            for c, k in schema[t].items():
                k = k.split(' ')[0].split('(')[0]
                out[c] = k if out.get(c, k) == k else ''
    return out


def _note(values, cols, kinds, text, whole):
    for v, c in zip(values, cols):
        m = re.fullmatch(r'@(\d+)@', v)
        if m:
            k = kinds.get(c.strip('[]'), '')
            (text if k.startswith('NVARCHAR') else whole if k in ('INT', 'BIGINT') else set()).add(int(m.group(1)))


def _insert(q, head, schema, text, whole):
    """INSERT … [ON CONFLICT …] [RETURNING …]"""
    table, quiet = head.group(2), bool(head.group(1))
    kinds = schema.get(table) or schema.get(table.lower()) or {}
    m = re.search(r'\bRETURNING\s+(.+)$', q, re.I | re.S)
    wanted = ''
    if m:
        wanted, q = m.group(1).strip(), q[:m.start()].rstrip()
    out = ' OUTPUT ' + ','.join('INSERTED.' + c for c in _split(wanted)) if wanted else ''
    c = re.search(r'\bON\s+CONFLICT\s*(?:\(([^)]*)\))?\s*DO\s+(NOTHING|UPDATE\s+SET\s+(.+))$', q, re.I | re.S)
    body = q[:c.start()].rstrip() if c else q
    # the columns and the values
    at = head.end() - 1 if head.group(3) else head.end()
    if head.group(3):
        end = _closing(body, at)
        cols, rest = _split(body[at + 1:end]), body[end + 1:].strip()
    else:
        cols, rest = list(kinds), body[at:].strip()
    names = ','.join('[%s]' % x.strip('[]') for x in cols)
    one = re.match(r'^VALUES\s*\(', rest, re.I)
    if one:
        start = one.end() - 1
        end = _closing(rest, start)
        single = not rest[end + 1:].strip()
    if not c or not one or not single or (c and not c.group(1)):
        if one:
            _note(_split(rest[start + 1:end]), cols, kinds, text, whole)
            rest = rest.replace(rest[:one.end()], 'VALUES(', 1)
        return 'INSERT INTO dbo.%s(%s)%s %s' % (table, names, out, rest), quiet or bool(c)
    values = _split(rest[start + 1:end])
    _note(values, cols, kinds, text, whole)
    def cast(k, v):
        kind, _, coll = kinds.get(k.strip('[]'), '').partition(' COLLATE ')
        return 'CAST(%s AS %s)%s' % (v, kind, ' COLLATE ' + coll if coll else '') if kind else v
    typed = ','.join(cast(k, v) for k, v in zip(cols, values))
    keys = [x.strip() for x in c.group(1).split(',')]
    sql = 'MERGE INTO dbo.%s WITH (HOLDLOCK) AS %s USING (VALUES(%s)) AS excluded(%s) ON %s' % (
        table, table, typed, names, ' AND '.join('%s.[%s]=excluded.[%s]' % (table, k, k) for k in keys))
    if c.group(3):
        sql += ' WHEN MATCHED THEN UPDATE SET ' + ','.join(
            '[%s]=%s' % tuple(p.strip() for p in part.split('=', 1)) for part in _split(c.group(3)))
    sql += ' WHEN NOT MATCHED THEN INSERT(%s) VALUES(%s)%s;' % (names, ','.join('excluded.[%s]' % x.strip('[]') for x in cols), out)
    return sql, False


def _lock(number):
    # held until the end of the transaction, like PostgreSQL's; waits for the one who has it
    return ("DECLARE @got INT; EXEC @got=sp_getapplock @Resource=N'elogistic-%d',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=%d; "
            "IF @got<0 THROW 51222,N'Another person is saving at the same moment. Please try again.',1;" % (number, LOCK_WAIT))


# statements that are easier to read in SQL Server's own words than to work out from PostgreSQL's
_FIXED = {' '.join(k.split()): v for k, v in {
    "SELECT COUNT(*) || ':' || COALESCE(MAX(id),0) || ':' || COUNT(read_at) || ':' || COALESCE(MAX(read_at),'') || ':' || COALESCE(MAX(email_status),'') FROM bm_notifications WHERE user_id=?":
        "SELECT CONCAT(COUNT(*),N':',COALESCE(MAX(id),0),N':',COUNT(read_at),N':',COALESCE(MAX(read_at),N''),N':',COALESCE(MAX(email_status),N'')) FROM bm_notifications WHERE user_id=?",
    "SELECT pg_database_size(current_database())":
        "SELECT SUM(CAST(size AS BIGINT))*8192 FROM sys.database_files",
    "SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public' ORDER BY tablename":
        "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') ORDER BY name",
    "SELECT DISTINCT table_name FROM information_schema.columns WHERE table_schema='public' AND data_type='bytea'":
        "SELECT DISTINCT TABLE_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='dbo' AND DATA_TYPE='varbinary'",
}.items()}


# ── quotations are kept as JSON text: the few lists that need parts of it ────────────────────────────────────────────
_PARTS = {}              # id -> (updated_at, size, parts): worked out once for each saved version of a quotation
_PARTS_LOCK = threading.Lock()


def _word(v):
    """What PostgreSQL's ->> answers."""
    if v is None or isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False)


def _get(d, *names):
    for n in names:
        d = d.get(n) if isinstance(d, dict) else None
    return d


def _work_out(payload):
    p = json.loads(payload)
    meta = lambda k: _word(_get(p, 'meta', k))          # noqa: E731
    size = lambda k: len(p[k]) if isinstance(_get(p, k), list) else 0          # noqa: E731
    library = {'quotationNumber': _word(_get(p, 'quotationNumber')), 'formerNumbers': _get(p, 'formerNumbers'),
               'meta': {**{k: meta(k) for k in ('project', 'destination', 'origin', 'customer', 'direction', 'site', 'distanceKm')}, 'routeMode': _word(_get(p, 'meta', 'route', 'mode'))},
               **{k: _get(p, k) for k in ('managementDecision', 'decisionHistory', 'finalizedAt', 'cooReview', 'reviews')},
               'tripId': _get(p, 'meta', 'tripId'), 'selectedSupplierId': _get(p, 'selectedSupplierId'),
               **{k: _word(_get(p, k)) for k in ('createdBy', 'createdByUserId', 'updatedBy', 'updatedByUserId')},
               'suppliersCount': size('suppliers'), 'sectionsCount': size('sections')}
    budget = {'n': _word(_get(p, 'quotationNumber')), **{k: meta(k) for k in ('project', 'customer', 'destination')}, 'totals': _get(p, 'totals'),
              'selectedSupplierId': _word(_get(p, 'selectedSupplierId')), 'managementDecision': _get(p, 'managementDecision'), 'finalizedAt': _word(_get(p, 'finalizedAt'))}
    dump = lambda d: json.dumps(d, ensure_ascii=False, separators=(',', ':'))          # noqa: E731
    return {'number': library['quotationNumber'], 'import': meta('sourceImportKey'), 'decision': dump(_get(p, 'managementDecision')), 'finalized': _word(_get(p, 'finalizedAt')),
            'library': dump(library), 'budget': dump(budget), **{k: library[k] for k in ('createdBy', 'createdByUserId', 'updatedBy', 'updatedByUserId')}}


def _parts(cx, ids=None):
    """[(id, created_at, updated_at, parts)]; only a quotation that was saved since the last time is read whole."""
    where, args = ('', ()) if ids is None else (' WHERE id=ANY(?)', (list(ids),))
    rows = cx._plain('SELECT id,created_at,updated_at,LENGTH(payload) FROM quotation_documents' + where, args)
    with _PARTS_LOCK:
        need = [r[0] for r in rows if _PARTS.get(r[0], (None, None))[:2] != (r[2], r[3])]
    fresh = {}
    for i in range(0, len(need), 50):
        for rid, upd, size, payload in cx._plain('SELECT id,updated_at,LENGTH(payload),payload FROM quotation_documents WHERE id=ANY(?)', (need[i:i + 50],)):
            fresh[rid] = (upd, size, _work_out(payload))
    with _PARTS_LOCK:
        _PARTS.update(fresh)
        if ids is None:
            for gone in set(_PARTS) - {r[0] for r in rows}:
                del _PARTS[gone]
        return [(r[0], r[1], r[2], (fresh.get(r[0]) or _PARTS[r[0]])[2]) for r in rows]


def _library(cx, _args):
    people = cx._plain('SELECT id,username,display_name FROM bm_users', ())
    by_id = {str(i): shown for i, _, shown in people}
    by_name = {str(u or '').lower(): shown for _, u, shown in people}

    def who(uid, name):
        return by_id.get(uid) if uid is not None else by_name.get(name.lower()) if name is not None else None
    rows = sorted(_parts(cx), key=lambda r: r[2], reverse=True)
    return [(i, c, u, p['library'], who(p['createdByUserId'], p['createdBy']), who(p['updatedByUserId'], p['updatedBy'])) for i, c, u, p in rows]


def _without_source(text):
    d = json.loads(text)
    if isinstance(d, dict):
        d.pop('excelSource', None)
    return json.dumps(d, ensure_ascii=False, separators=(',', ':'))


_BY_HAND = {
    "SELECT payload::jsonb->>'quotationNumber' FROM quotation_documents": lambda cx, a: [(p['number'],) for *_, p in _parts(cx)],
    "SELECT id,payload::jsonb->>'quotationNumber' FROM quotation_documents": lambda cx, a: [(i, p['number']) for i, _, _, p in _parts(cx)],
    "SELECT id,payload::jsonb->>'quotationNumber' FROM quotation_documents ORDER BY created_at,id":
        lambda cx, a: [(i, p['number']) for i, c, _, p in sorted(_parts(cx), key=lambda r: (r[1], r[0]))],
    "SELECT payload::jsonb->'managementDecision', payload::jsonb->>'finalizedAt' FROM quotation_documents WHERE id=?":
        lambda cx, a: [(json.loads(p['decision']), p['finalized']) for *_, p in _parts(cx, a)],
    "SELECT (payload::jsonb - 'excelSource')::text,updated_at FROM quotation_documents WHERE id=?":
        lambda cx, a: [(_without_source(t), u) for t, u in cx._plain('SELECT payload,updated_at FROM quotation_documents WHERE id=?', a)],
    "SELECT id, updated_at, (payload::jsonb - 'excelSource')::text FROM quotation_documents WHERE id = ANY(?)":
        lambda cx, a: [(i, u, _without_source(t)) for i, u, t in cx._plain('SELECT id,updated_at,payload FROM quotation_documents WHERE id=ANY(?)', a)],
    "SELECT payload FROM land_records WHERE active=1 AND regexp_replace(upper(invoice_no), '[^A-Z0-9]', '', 'g')=?":
        lambda cx, a: [(t,) for t, n in cx._plain('SELECT payload,invoice_no FROM land_records WHERE active=1 AND invoice_no IS NOT NULL', ())
                       if re.sub(r'[^A-Z0-9]', '', n.upper()) == a[0]],
    "SELECT id, payload::jsonb->'meta'->>'sourceImportKey' FROM quotation_documents": lambda cx, a: [(i, p['import']) for i, _, _, p in _parts(cx)],
}
_LIBRARY = re.compile(r"^SELECT q\.id, q\.created_at, q\.updated_at, jsonb_build_object\( 'quotationNumber'")
_BUDGET = re.compile(r"^SELECT id, jsonb_build_object\('n', p->>'quotationNumber'.* FROM \(SELECT id, payload::jsonb AS p FROM quotation_documents WHERE id IN \([?,]*\)\) q$")


def _by_hand(query):
    if 'jsonb' not in query and 'regexp_replace' not in query:
        return None
    flat = ' '.join(query.split())
    if flat in _BY_HAND:
        return _BY_HAND[flat]
    if _LIBRARY.match(flat):
        return _library
    if _BUDGET.match(flat):
        return lambda cx, a: [(i, p['budget']) for i, _, _, p in _parts(cx, a)]
    return None


# ── connections ──────────────────────────────────────────────────────────────────────────────────────────────────────
class _Raw:
    """One connection of the driver, with what the pool wants to know about it."""

    def __init__(self, dsn):
        u = urlsplit(dsn)
        extra = {k: v[0] for k, v in parse_qs(u.query).items()}
        quote = lambda s: '{' + str(s).replace('}', '}}') + '}'          # noqa: E731
        who = 'Trusted_Connection=yes' if extra.get('trusted') == '1' else 'UID=%s;PWD=%s' % (quote(unquote(u.username or '')), quote(unquote(u.password or '')))
        text = 'Server=%s,%d;Database=%s;%s;Encrypt=yes;TrustServerCertificate=yes;' % (u.hostname, u.port or 1433, quote(unquote(u.path.lstrip('/'))), who)
        try:
            self.cx = _drv.connect(text, autocommit=False, timeout=0)
        except _drv.Error as exc:
            raise OperationalError(re.sub(r'(?i)(pwd|password)=\S+', r'\1=***', str(exc))[:400]) from None
        self.closed = self.broken = False
        self.run('SET LOCK_TIMEOUT %d; SET XACT_ABORT OFF; SET NOCOUNT OFF; SET QUOTED_IDENTIFIER ON' % LOCK_WAIT)
        self.cx.commit()

    def run(self, sql, args=()):
        cur = self.cx.cursor()
        try:
            cur.execute(sql, tuple(args)) if args else cur.execute(sql)
            names = [d[0] for d in cur.description] if cur.description else None
            rows = [tuple(r) for r in cur.fetchall()] if names else []
            count = len(rows) if names else cur.rowcount
        except _drv.Error as exc:
            err = _translated_error(exc)
            if os.environ.get('BM_SQL_DEBUG') == '1':
                print('SQL Server refused:', sql, flush=True)
            self.broken = self.broken or err.sqlstate in _LOST - {'HYT00', 'HYT01'}
            raise err from None
        finally:
            try:
                cur.close()
            except Exception:  # noqa: BLE001
                pass
        return names, rows, count

    def commit(self):
        try:
            self.cx.commit()
        except _drv.Error as exc:
            self.broken = True
            raise _translated_error(exc) from None

    def rollback(self):
        self.cx.rollback()

    def close(self):
        self.closed = True
        self.cx.close()


class _Pool:
    """At most 16 connections at once; one that rested for a while is asked before it is used again."""

    def __init__(self, dsn):
        self.dsn, self.idle, self.slots = dsn, queue.LifoQueue(maxsize=8), threading.BoundedSemaphore(16)

    def get(self, timeout=12):
        if not self.slots.acquire(timeout=timeout):
            raise TimeoutError('SQL Server connection pool busy; please retry')
        try:
            while True:
                try:
                    raw, since = self.idle.get_nowait()
                except queue.Empty:
                    break
                rest = time.monotonic() - since
                if raw.closed or raw.broken or rest > 300 or (rest > 25 and not self._alive(raw)):
                    self._drop(raw)
                    continue
                return raw
            try:
                return _Raw(self.dsn)
            except OperationalError:
                time.sleep(0.6)
                return _Raw(self.dsn)
        except BaseException:
            self.slots.release()
            raise

    @staticmethod
    def _alive(raw):
        try:
            raw.run('SELECT 1')
            raw.rollback()
            return True
        except Exception:  # noqa: BLE001
            return False

    @staticmethod
    def _drop(raw):
        try:
            raw.close()
        except Exception:  # noqa: BLE001
            pass

    def put(self, raw):
        try:
            try:
                raw.rollback()
            except Exception:  # noqa: BLE001
                raw.broken = True
            if raw.broken or raw.closed:
                self._drop(raw)
                return
            try:
                self.idle.put_nowait((raw, time.monotonic()))
            except queue.Full:
                self._drop(raw)
        finally:
            self.slots.release()


class Row(tuple):
    def __new__(cls, values, fields):
        obj = super().__new__(cls, values)
        obj._fields = fields
        return obj

    def __getitem__(self, key):
        return super().__getitem__(self._fields.index(key) if isinstance(key, str) else key)

    def keys(self):
        return list(self._fields)


class Cursor:
    def __init__(self, owner, names=None, rows=(), rowcount=0, lastrowid=None):
        self._owner, self._names, self._rows, self._at = owner, names or [], rows, 0
        self.rowcount, self.lastrowid = rowcount, lastrowid

    def _row(self, r):
        return r if self._owner.row_factory is None else Row(r, self._names)

    def fetchone(self):
        if self._at >= len(self._rows):
            return None
        self._at += 1
        return self._row(self._rows[self._at - 1])

    def fetchall(self):
        out, self._at = [self._row(r) for r in self._rows[self._at:]], len(self._rows)
        return out

    def __iter__(self):
        while True:
            r = self.fetchone()
            if r is None:
                return
            yield r


_POOLS, _POOLS_LOCK, _PLANS = {}, threading.Lock(), {}


def _value(v, i, plan):
    if v is None or isinstance(v, str):
        return v if type(v) in (str, type(None)) else str(v)
    if i in plan.lists:
        return json.dumps([str(x) for x in v], ensure_ascii=True)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return bytes(v)
    if i in plan.text:                      # a number for a text column: written as PostgreSQL writes it
        return ('true' if v else 'false') if isinstance(v, bool) else repr(v) if isinstance(v, float) else str(v)
    if isinstance(v, bool):
        return int(v)
    if i in plan.whole and isinstance(v, float):
        return int(round(v))
    return v


class Connection:
    def __init__(self, dsn, timeout=15):
        with _POOLS_LOCK:
            if dsn not in _POOLS:
                _POOLS[dsn] = _Pool(dsn)
            self._pool = _POOLS[dsn]
        self._raw = self._pool.get(12)
        self._released, self.row_factory, self._dsn = False, None, dsn
        if dsn not in _SCHEMA:
            with _SCHEMA_LOCK:
                if dsn not in _SCHEMA:
                    try:
                        _SCHEMA[dsn] = _read_schema(self._raw.cx)
                    except BaseException:
                        self.close()
                        raise

    def _plan(self, query):
        key = (self._dsn, query)
        plan = _PLANS.get(key)
        if plan is None:
            plan = translate(query, _SCHEMA[self._dsn])
            if len(_PLANS) > 4000:
                _PLANS.clear()
            _PLANS[key] = plan
        return plan

    def _send(self, plan, args):
        args = tuple(args or ())
        if plan.kind == 'none':
            return None, [], 0
        try:
            return self._raw.run(plan.sql, [_value(args[i], i, plan) for i in plan.order])
        except IntegrityError as exc:
            if plan.quiet and exc.number in (2601, 2627):       # ON CONFLICT DO NOTHING
                return [], [], 0
            raise

    def _plain(self, query, args):
        return self._send(self._plan(query), args)[1]

    def execute(self, query, args=None):
        own = _by_hand(query)
        if own:
            rows = own(self, tuple(args or ()))
            return Cursor(self, [], rows, len(rows))
        m = _IDENTITY.match(query)
        if m and 'RETURNING' not in query.upper():
            names, rows, count = self._send(self._plan(query.strip().rstrip(';') + ' RETURNING id'), args)
            return Cursor(self, None, (), count, rows[0][0] if rows else None)
        names, rows, count = self._send(self._plan(query), args)
        return Cursor(self, names, rows, count)

    def executemany(self, query, rows):
        plan = self._plan(query)
        for r in rows:
            self._send(plan, r)

    def executescript(self, script):
        for statement in script.split(';'):
            if statement.strip():
                self.execute(statement)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        if not self._released:
            self._released = True
            self._pool.put(self._raw)

    def __enter__(self):
        return self

    def __exit__(self, kind, exc, tb):
        try:
            self.rollback() if kind else self.commit()
        finally:
            self.close()


_IDENTITY = re.compile(r'^\s*INSERT\s+INTO\s+(bm_users|supplier_submissions)\b', re.I)


def connect(dsn, timeout=15):
    return Connection(dsn, timeout)


_drv.pooling(enabled=False)          # the pool above looks after the connections
