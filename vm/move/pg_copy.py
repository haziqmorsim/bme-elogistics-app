"""The tables of one PostgreSQL database written to files, and read back into an empty one — with nothing but psycopg.

Written tables carry their columns, defaults, keys, checks and indexes, a row count and a SHA-256 of their contents; after
reading back, both are worked out again from the new database and compared."""
import gzip
import hashlib
import json
from pathlib import Path

SETTINGS = ("SET statement_timeout=0", "SET idle_in_transaction_session_timeout=0", "SET timezone='UTC'", "SET datestyle='ISO, MDY'",
            "SET intervalstyle='postgres'", "SET extra_float_digits=1", "SET bytea_output='hex'", "SET client_encoding='UTF8'")
# signed-in browsers, one-time codes and half-finished uploads belong to the old address: the tables come along, empty
EMPTY = ('bm_sessions', 'bm_password_resets', 'bm_upload_parts', 'bm_egress_stats')
# the addresses of the Power Automate flows, sealed with the old database's password: of no use on a server without internet
SETTINGS_LEFT = "SELECT %s FROM public.bm_app_settings WHERE key NOT IN ('mail','onedrive')"


def q(name):
    return '"' + str(name).replace('"', '""') + '"'


def rows(cx, sql, args=None):
    return cx.execute(sql, args).fetchall()


def prepare(cx):
    for s in SETTINGS:
        cx.execute(s)


def schema(cx):
    out = {'tables': [], 'sequences': [], 'other': []}
    for oid, name in rows(cx, "SELECT c.oid::bigint,c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                              "WHERE n.nspname='public' AND c.relkind='r' ORDER BY c.relname"):
        cols = [dict(zip(('name', 'type', 'notnull', 'default', 'identity', 'generated', 'collation'), r)) for r in rows(cx, """
            SELECT a.attname, format_type(a.atttypid,a.atttypmod), a.attnotnull, pg_get_expr(d.adbin,d.adrelid), a.attidentity::text, a.attgenerated::text,
                   CASE WHEN a.attcollation<>t.typcollation THEN (SELECT collname FROM pg_collation WHERE oid=a.attcollation) END
            FROM pg_attribute a JOIN pg_type t ON t.oid=a.atttypid LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
            WHERE a.attrelid=%s AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum""", (oid,))]
        cons = [dict(zip(('name', 'kind', 'def'), r)) for r in rows(cx, "SELECT conname,contype::text,pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conrelid=%s AND contype IN ('p','u','c','f') ORDER BY array_position(ARRAY['p','u','c','f'],contype::text),conname", (oid,))]
        idx = [r[0] for r in rows(cx, "SELECT pg_get_indexdef(i.indexrelid) FROM pg_index i WHERE i.indrelid=%s AND i.indisvalid AND NOT EXISTS "
                                      "(SELECT 1 FROM pg_constraint k WHERE k.conindid=i.indexrelid AND k.contype IN ('p','u')) ORDER BY 1", (oid,))]
        out['tables'].append({'name': name, 'columns': cols, 'constraints': cons, 'indexes': idx})
    out['sequences'] = [dict(zip(('name', 'type', 'start', 'inc', 'table', 'column', 'identity'), r)) for r in rows(cx, """
        SELECT s.relname, format_type(q.seqtypid,NULL), q.seqstart::text, q.seqincrement::text, t.relname, a.attname, coalesce(a.attidentity::text,'')<>''
        FROM pg_class s JOIN pg_namespace n ON n.oid=s.relnamespace JOIN pg_sequence q ON q.seqrelid=s.oid
        LEFT JOIN pg_depend d ON d.objid=s.oid AND d.classid='pg_class'::regclass AND d.refclassid='pg_class'::regclass AND d.deptype IN ('a','i')
        LEFT JOIN pg_class t ON t.oid=d.refobjid LEFT JOIN pg_attribute a ON a.attrelid=t.oid AND a.attnum=d.refobjsubid
        WHERE n.nspname='public' ORDER BY s.relname""")]
    for s in out['sequences']:
        s['last'], s['called'] = [(str(a), bool(b)) for a, b in rows(cx, 'SELECT last_value,is_called FROM public.' + q(s['name']))][0]
    out['extensions'] = [r[0] for r in rows(cx, "SELECT DISTINCT e.extname FROM pg_extension e WHERE e.extname IN ('pg_trgm','citext','btree_gin','unaccent')")]
    out['other'] = [f'{k} {n}' for k, n in rows(cx, """
        SELECT 'view',c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('v','m','p','f')
        UNION ALL SELECT 'function',p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public'
             AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid=p.oid AND d.deptype='e')
        UNION ALL SELECT 'trigger',t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal
        UNION ALL SELECT 'type',t.typname FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname='public' AND t.typtype IN ('e','d') ORDER BY 1,2""")]
    return out


def real_columns(t):
    return [c['name'] for c in t['columns'] if not c['generated']]


def _select(t, source=True):
    cols = ','.join(q(c) for c in real_columns(t))
    if t['name'] == 'bm_app_settings' and source:
        return SETTINGS_LEFT % cols + ' ORDER BY ctid'
    return 'SELECT %s FROM public.%s ORDER BY ctid' % (cols, q(t['name']))


def _stream(cx, sql):
    with cx.cursor() as cur, cur.copy('COPY (' + sql + ') TO STDOUT') as cp:
        for block in cp:
            yield bytes(block)


def dump(cx, folder, say=print):
    """One steady picture of the whole database (REPEATABLE READ, read only)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    prepare(cx)
    cx.commit()
    cx.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    s = schema(cx)
    for i, t in enumerate(s['tables']):
        h, n, size = hashlib.sha256(), 0, 0
        with gzip.open(folder / (t['name'] + '.copy.gz'), 'wb', compresslevel=5) as f:
            if t['name'] not in EMPTY:
                for b in _stream(cx, _select(t)):
                    h.update(b)
                    f.write(b)
                    n += b.count(b'\n')
                    size += len(b)
        t.update(rows=n, sha256=h.hexdigest(), bytes=size)
        say('  %2d / %d  %-36s %8d rows  %8.1f MB%s' % (i + 1, len(s['tables']), t['name'], n, size / 1e6, '   (left empty on purpose)' if t['name'] in EMPTY else ''))
    cx.rollback()
    (folder / 'schema.json').write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding='utf-8')
    return s


def _column(c):
    x = q(c['name']) + ' ' + c['type']
    if c['collation']:
        x += ' COLLATE ' + q(c['collation'])
    if c['generated']:
        x += ' GENERATED ALWAYS AS (' + c['default'] + ') STORED'
    elif c['identity']:
        x += ' GENERATED ' + ('ALWAYS' if c['identity'] == 'a' else 'BY DEFAULT') + ' AS IDENTITY'
    elif c['default'] is not None:
        x += ' DEFAULT ' + c['default']
    return x + (' NOT NULL' if c['notnull'] else '')


def existing(cx):
    return [r[0] for r in rows(cx, "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r' ORDER BY 1")]


def load(cx, folder, say=print, replace=False):
    """All or nothing: one transaction."""
    folder = Path(folder)
    s = json.loads((folder / 'schema.json').read_text(encoding='utf-8'))
    prepare(cx)
    cx.commit()
    try:
        if replace:
            clear(cx)
        for e in s.get('extensions') or []:
            cx.execute('CREATE EXTENSION IF NOT EXISTS ' + q(e))
        plain = [x for x in s['sequences'] if not x['identity']]
        for x in plain:
            cx.execute('CREATE SEQUENCE public.%s AS %s START WITH %d INCREMENT BY %d' % (q(x['name']), x['type'], int(x['start']), int(x['inc'])))
        for t in s['tables']:
            cx.execute('CREATE TABLE public.%s (%s)' % (q(t['name']), ', '.join(_column(c) for c in t['columns'])))
        for x in plain:
            if x['table']:
                cx.execute('ALTER SEQUENCE public.%s OWNED BY public.%s.%s' % (q(x['name']), q(x['table']), q(x['column'])))
        for t in s['tables']:
            if t['rows']:
                with cx.cursor() as cur, cur.copy('COPY public.%s (%s) FROM STDIN' % (q(t['name']), ','.join(q(c) for c in real_columns(t)))) as cp:
                    with gzip.open(folder / (t['name'] + '.copy.gz'), 'rb') as f:
                        while True:
                            b = f.read(1 << 20)
                            if not b:
                                break
                            cp.write(b)
        for kinds in ('puc', 'f'):
            for t in s['tables']:
                for k in t['constraints']:
                    if k['kind'] in kinds:
                        cx.execute('ALTER TABLE public.%s ADD CONSTRAINT %s %s' % (q(t['name']), q(k['name']), k['def']))
        for t in s['tables']:
            for d in t['indexes']:
                cx.execute(d)
        for x in s['sequences']:
            name = q(x['name'])
            if x['identity']:
                name = rows(cx, 'SELECT pg_get_serial_sequence(%s,%s)', ('public.' + q(x['table']), x['column']))[0][0]
            else:
                name = 'public.' + name
            cx.execute('SELECT setval(%s::regclass,%s::bigint,%s)', (name, x['last'], x['called']))
        wrong = verify(cx, s, say)
        if wrong:
            raise RuntimeError('Not the same after reading back: ' + ', '.join(wrong))
        cx.commit()
    except BaseException:
        cx.rollback()
        raise
    cx.execute('ANALYZE')
    cx.commit()
    return s


def verify(cx, s, say=print):
    wrong = []
    for i, t in enumerate(s['tables']):
        h, n = hashlib.sha256(), 0
        if t['rows']:
            for b in _stream(cx, _select(t, source=False)):
                h.update(b)
                n += b.count(b'\n')
        else:
            n = rows(cx, 'SELECT count(*) FROM public.' + q(t['name']))[0][0]
        ok = n == t['rows'] and (not t['rows'] or h.hexdigest() == t['sha256'])
        say('  %2d / %d  %-36s %8d rows  %s' % (i + 1, len(s['tables']), t['name'], n, 'same' if ok else 'NOT THE SAME'))
        if not ok:
            wrong.append(t['name'])
    return wrong


def clear(cx):
    """Everything this program made earlier in this database (used by “replace”: the test copy before the real one)."""
    for name in existing(cx):
        cx.execute('DROP TABLE public.%s CASCADE' % q(name))
    for (name,) in rows(cx, "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='S'"):
        cx.execute('DROP SEQUENCE IF EXISTS public.%s CASCADE' % q(name))
