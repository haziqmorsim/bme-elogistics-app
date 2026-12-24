#!/usr/bin/env python3
"""The company-server version: settings, addresses, the storage folder, taking the data over. Synthetic data only.
   BM_TEST_SRC / BM_TEST_DST: two empty PostgreSQL databases for the copy test (left out when not set)."""
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'vm'), str(ROOT / 'vm' / 'backend'), str(ROOT / 'vm' / 'move'), str(ROOT / 'app' / 'backend')]
P = F = 0


def check(name, ok, info=''):
    global P, F
    P, F = P + bool(ok), F + (not ok)
    if not ok:
        print('FAIL', name, '<-', str(info)[:300])


import engine  # noqa: E402

# ── settings (the backend's own checks: backend.test.js) ──
good = dict(BASE_PATH='/elogistic', PUBLIC_ORIGIN='https://autopro.boilermech.com', DB_NAME='elogistic_db', DB_USER='elogistic_user',
            DB_PASSWORD="p@ss/w:o#rd'1", SESSION_SECRET='x' * 40, DATA_DIR='/tmp/none', DB_PORT='1433', LOGIN_MODE='own')
c = engine.settings(good)
e = engine.program_environment(c)
check('a password with signs in it reaches the database whole', 'mssql://elogistic_user:p%40ss%2Fw%3Ao%23rd%271@127.0.0.1:1433/elogistic_db' == e['BOILERMECH_DATABASE_URL'], e['BOILERMECH_DATABASE_URL'])
check('Claude and e-mail are off without settings', e['BM_AI_DISABLED'] == '1' and 'SMTP_HOST' not in e)
for name, change in (('placeholder left in', {'DB_PASSWORD': '<X>'}), ('database elsewhere', {'DB_SERVER': '10.0.0.9'}), ('path with a slash', {'BASE_PATH': '/a/b'})):
    try:
        engine.settings({**good, **change})
        check('refused: ' + name, False)
    except SystemExit as exc:
        check('refused: ' + name, good['DB_PASSWORD'] not in str(exc), exc)
e = engine.program_environment(engine.settings({**good, 'ANTHROPIC_API_KEY': 'k', 'SMTP_HOST': 'relay', 'AI_GATEWAY_TOKEN': 't', 'AI_GATEWAY_PATH': '/v1/messages'}))
check('the gateway goes before a key, and the relay', e['BM_AI_API_URL'] == 'http://127.0.0.1:3100/v1/messages' and 'ANTHROPIC_API_KEY' not in e and e['SMTP_SECURITY'] == 'relay')
try:
    engine.start(c)
    check('not started by hand', False)
except SystemExit:
    check('not started by hand', True)

# ── PostgreSQL's words into SQL Server's ──
try:
    import db_mssql
except ImportError:
    print('(mssql-python is not installed: the statements are not checked)')
    db_mssql = None
if db_mssql:
    S = {'bm_app_settings': {'key': 'NVARCHAR(450) COLLATE C', 'value': 'NVARCHAR(MAX) COLLATE C', 'updated_at': 'NVARCHAR(100) COLLATE C'}, 'bm_users': {'id': 'BIGINT', 'email': 'NVARCHAR(850) COLLATE C', 'active': 'INT'},
         'bm_scan_sources': {'ref': 'NVARCHAR(450) COLLATE C', 'data': 'VARBINARY(MAX)', 'name': 'NVARCHAR(MAX) COLLATE C'}}
    T = lambda q: db_mssql.translate(q, S)          # noqa: E731
    p = T('INSERT INTO bm_app_settings(key,value,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value')
    check('insert or update is one MERGE that holds its place', p.sql.startswith('MERGE INTO dbo.bm_app_settings WITH (HOLDLOCK)') and 'WHEN MATCHED THEN UPDATE SET [value]=excluded.value' in p.sql and p.order == [0, 1, 2] and p.sql.endswith(';'), p.sql)
    p = T("SELECT value FROM bm_app_settings WHERE key LIKE 'a[b%' AND value='what? LIMIT 5' ORDER BY key LIMIT ? OFFSET ?")
    check('LIKE, LIMIT and words inside text', "[key] COLLATE" in p.sql and "N'a\\[b%' ESCAPE" in p.sql and "N'what? LIMIT 5'" in p.sql and p.sql.endswith('OFFSET ? ROWS FETCH NEXT ? ROWS ONLY') and p.order == [1, 0], (p.sql, p.order))
    check('LIMIT without an order', T('SELECT 1 FROM bm_users LIMIT 1').sql == 'SELECT 1 FROM bm_users ORDER BY (SELECT NULL) OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY')
    p = T('DELETE FROM bm_users WHERE id NOT IN (SELECT id FROM bm_users ORDER BY id DESC LIMIT 25)')
    check('LIMIT inside brackets', p.sql.endswith('ORDER BY id DESC OFFSET 0 ROWS FETCH NEXT 25 ROWS ONLY)'), p.sql)
    check('one row held', 'FROM bm_users WITH (UPDLOCK,ROWLOCK) WHERE' in T('SELECT * FROM bm_users WHERE id=? FOR UPDATE').sql)
    p = T('SELECT ref FROM bm_scan_sources WHERE NOT (ref = ANY(?)) AND LENGTH(data)>LENGTH(name)')
    check('a list, and the size of a file and of a text', 'OPENJSON(?)' in p.sql and p.lists == {0} and 'DATALENGTH(data)>(DATALENGTH(name)/2)' in p.sql, p.sql)
    check('RETURNING', T('UPDATE bm_users SET active=? WHERE id=? RETURNING *').sql == 'UPDATE bm_users SET active=? OUTPUT INSERTED.* WHERE id=?')
    p = T('INSERT INTO bm_users(email,active) VALUES(?,1) ON CONFLICT DO NOTHING RETURNING id')
    check('twice the same is no error when asked so', p.quiet and p.sql == 'INSERT INTO dbo.bm_users([email],[active]) OUTPUT INSERTED.id VALUES(?,1)', p.sql)
    check('no table is made or changed', all(T(q).kind == 'none' for q in ('CREATE TABLE IF NOT EXISTS x (id INT)', ' CREATE UNIQUE INDEX IF NOT EXISTS i ON x(id)', 'ALTER TABLE bm_users ADD COLUMN IF NOT EXISTS y TEXT')))
    p = T('UPDATE bm_users SET email=?,active=? WHERE id=?')
    check('numbers for a text column are written as before', [db_mssql._value(v, i, p) for i, v in enumerate((1.1, 2.6, 3))] == ['1.1', 3, 3])
    try:
        T("SELECT payload::jsonb->>'x' FROM bm_users")
        check('a statement without a translation is refused', False)
    except db_mssql.DatabaseError:
        check('a statement without a translation is refused', True)
sql = (ROOT / 'vm' / 'backend' / 'db' / 'migrations' / '001-create-tables.sql').read_text(encoding='utf-8')
made = set(re.findall(r'CREATE TABLE dbo\.\[(\w+)\]', sql))
asked = {m.lower() for p in [ROOT / 'app' / 'server.py', *(ROOT / 'app' / 'backend').glob('*.py'), *(ROOT / 'vm' / 'backend').glob('*.py')]
         for m in re.findall(r'CREATE TABLE IF NOT EXISTS (\w+)', p.read_text(encoding='utf-8'))}
check('every table the program knows is made', not asked - made - {'fee_data_list'}, sorted(asked - made))

# ── the storage folder ──
import cloud_store as cs  # noqa: E402
tmp = Path(tempfile.mkdtemp())
os.environ['BM_STORAGE_DIR'] = str(tmp / 'store')
sha = hashlib.sha256(b'abc').hexdigest()
check('storage folder is on', cs.enabled() and cs.provider() == 'Folder on this server')
cs.put('blobs/' + sha, b'abc')
cs.put('files/invoice_pdf_storage/a b.pdf', b'%PDF')
check('kept, read, sized', cs.get('blobs/' + sha) == b'abc' and cs.head('files/invoice_pdf_storage/a b.pdf')['size'] == 4 and cs.get('files/none') is None and cs.head('files/none') is None)
check('documents are spread over folders', (tmp / 'store' / 'blobs' / sha[:2] / sha).is_file())
for bad in ('../x', 'files/../../x', 'files/a\\b', 'files/c:x', ''):
    try:
        cs.put(bad, b'1')
        check('refused name ' + bad, False)
    except cs.StoreError:
        check('refused name ' + bad, True)
cs.delete('files/invoice_pdf_storage/a b.pdf')
check('deleted', cs.get('files/invoice_pdf_storage/a b.pdf') is None)
os.environ.pop('BM_STORAGE_DIR')
check('without the setting everything is as before', cs.config()['mode'] in ('supabase', 's3'))

# ── the pages ──
import build_web  # noqa: E402
web = build_web.build(tmp / 'web')
t = (web / 'index.html').read_text(encoding='utf-8')
check('no script inside a page', all(not re.search(r'<script(?![^>]*\bsrc=)[^>]*>', (web / n).read_text(encoding='utf-8')) for n in ('index.html', 'login.html', 'quotation_workbench.html', 'invoice_verification.html', 'driver.html')))
check('the shell comes first', t.index('vm_shell.js') < t.index('.js', t.index('vm_shell.js') + 12))
check('the pages of Vercel are untouched', '/elogistic' not in (ROOT / 'app' / 'web' / 'index.html').read_text(encoding='utf-8'))
check('nothing Chinese was added', not re.search(r'[\u4e00-\u9fff]', ''.join(p.read_text(encoding='utf-8') for p in (ROOT / 'vm').rglob('*') if 'node_modules' not in p.parts and p.suffix in ('.py', '.js', '.html', '.ps1', '.xml', '.config', '.example') and p.name != 'test_vm.py')))
cfg = (ROOT / 'vm' / 'deploy' / 'web.config').read_text(encoding='utf-8')
csp = re.search(r'Content-Security-Policy" value="([^"]+)"', cfg).group(1)
check('the policy of the guide, but for one word', csp == "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'", csp)
check('no style and no picture inside a page', not any(re.search(r'<style|\sstyle=|data:image', re.sub(r'<!--[\s\S]*?-->', '', (web / n).read_text(encoding='utf-8'))) for n in ('index.html', 'login.html', 'quotation_workbench.html', 'invoice_verification.html', 'driver.html')))
check('no picture inside a style file', not any('data:' in p.read_text(encoding='utf-8') for p in web.glob('*.css')) and len(list(web.glob('vmimg_*'))) > 5)
check('the policy helper is the second script', re.search(r'vm_shell\.js[^>]*></script><script src="/elogistic/vm_policy\.js', t) is not None)
# ── the copy ──
SRC, DST = os.environ.get('BM_TEST_SRC'), os.environ.get('BM_TEST_DST')
if SRC and DST:
    import psycopg
    import pg_copy
    with psycopg.connect(SRC) as a, psycopg.connect(DST) as b:
        for x in (a, b):
            pg_copy.clear(x)
            x.execute('DROP VIEW IF EXISTS v1')
            x.commit()
        a.execute('''CREATE TABLE people (id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, name TEXT NOT NULL UNIQUE, n DOUBLE PRECISION, amount NUMERIC(12,2) DEFAULT 0, big BYTEA,
            j JSONB, at TIMESTAMPTZ DEFAULT now(), tags TEXT[], ok BOOLEAN, low TEXT GENERATED ALWAYS AS (lower(name)) STORED, CHECK (n < 1e300));
            CREATE TABLE visits (id BIGSERIAL PRIMARY KEY, person BIGINT NOT NULL REFERENCES people(id) ON DELETE CASCADE, note TEXT);
            CREATE UNIQUE INDEX one_note ON visits(person, lower(note)) WHERE note IS NOT NULL;
            CREATE TABLE "Odd Name" ("a b" TEXT, "select" INT); CREATE TABLE empty_one (x INT PRIMARY KEY);
            CREATE TABLE bm_sessions (token_hash TEXT PRIMARY KEY, user_id BIGINT);
            CREATE TABLE bm_app_settings (key TEXT PRIMARY KEY, value TEXT); CREATE VIEW v1 AS SELECT 1''')
        a.execute("INSERT INTO people(name,n,amount,big,j,tags,ok) VALUES (%s,%s,%s,%s,%s,%s,%s),('b',0.1+0.2,3,NULL,NULL,NULL,NULL)",
                  ('A\tb\\n \u00e9\u4f60 "q"\n\\N', 1e-17 / 3, '1234567.89', bytes(range(256)) * 9, json.dumps({'k': ['\u2028', 1.10]}), ['x,y', '{"', ''], True))
        a.execute("INSERT INTO visits(person,note) SELECT 1, 'note ' || g FROM generate_series(1,5000) g")
        a.execute("DELETE FROM visits WHERE id%7=0")
        a.execute("INSERT INTO \"Odd Name\" VALUES ('x',1); INSERT INTO bm_sessions VALUES('t',1); INSERT INTO bm_app_settings VALUES('mail','sealed'),('theme','blue')")
        a.commit()
        quiet = lambda *x: None
        s = pg_copy.dump(a, tmp / 'db', quiet)
        check('what is not a table is named', s['other'] == ['view v1'], s['other'])
        pg_copy.load(b, tmp / 'db', quiet)
        one = lambda x, q: x.execute(q).fetchall()
        for q in ('SELECT * FROM people ORDER BY id', 'SELECT * FROM visits ORDER BY id', 'SELECT * FROM "Odd Name"'):
            check('the same: ' + q, one(a, q) == one(b, q))
        check('sign-ins and flow addresses stay behind', one(b, 'SELECT count(*) FROM bm_sessions')[0][0] == 0 and one(b, 'SELECT key FROM bm_app_settings') == [('theme',)])
        nxt = lambda x: x.execute("INSERT INTO visits(person,note) VALUES(2,'new') RETURNING id").fetchone()[0]
        check('counting goes on where it was', nxt(a) == nxt(b) == 5001)
        check('and for identity columns', one(b, "INSERT INTO people(name) VALUES('c') RETURNING id")[0][0] == 3)
        for bad, why in (("INSERT INTO visits(person) VALUES(99)", psycopg.errors.ForeignKeyViolation), ("INSERT INTO people(name) VALUES('b')", psycopg.errors.UniqueViolation)):
            b.commit()
            try:
                b.execute(bad)
                check('rule kept: ' + bad, False)
            except why:
                check('rule kept: ' + bad, True)
            b.rollback()
        a.rollback()
        # a damaged file: nothing of it stays, and what was there before is still there
        import gzip
        f = tmp / 'db' / 'visits.copy.gz'
        text = gzip.decompress(f.read_bytes())
        f.write_bytes(gzip.compress(text.replace(b'note 12\n', b'note 13x\n', 1)))
        try:
            pg_copy.load(b, tmp / 'db', quiet, replace=True)
            check('a damaged export is refused', False)
        except RuntimeError as exc:
            check('a damaged export is refused', 'visits' in str(exc), exc)
        check('and the database is as before', one(b, 'SELECT count(*) FROM visits')[0][0] >= 4286)
        f.write_bytes(gzip.compress(text))
        b.rollback()
        pg_copy.load(b, tmp / 'db', quiet, replace=True)
        check('replaced by a good one', one(b, 'SELECT count(*) FROM visits')[0][0] == 4286)
        b.rollback()

    # the files: from the bucket, from OneDrive only, twice the same, changed, gone
    import export_from_cloud as ex
    docs = {k: ('%PDF ' + k).encode() * 20 for k in 'abcd'}
    H = {k: hashlib.sha256(v).hexdigest() for k, v in docs.items()}

    class Bucket:
        def __init__(self): self.d = {'blobs/' + H['a']: docs['a'], 'files/invoice_pdf_storage/a.pdf': docs['a'], 'blobs/' + H['c']: b'changed'}
        def enabled(self): return True
        def get(self, k): return self.d.get(k)

    class Drive:
        def _fetch(self, item, timeout=0): return docs[item]
    f = ex.Files.__new__(ex.Files)
    f.cs, f.od, f.out, f.bucket, f.flow = Bucket(), Drive(), tmp / 'files', True, True
    ex.time.sleep = lambda s: None
    check('from the bucket', f.fetch('blobs/' + H['a'], H['a'], None) == (docs['a'], ''))
    check('only in OneDrive', f.fetch('blobs/' + H['b'], H['b'], {'id': 'b'}) == (docs['b'], ''))
    check('a changed file is not taken', f.fetch('blobs/' + H['c'], H['c'], None)[0] is None and 'changed' in f.fetch('blobs/' + H['c'], H['c'], None)[1])
    check('a missing file says so', f.fetch('blobs/' + H['d'], H['d'], None) == (None, 'not found'))
    f.write('blobs/' + H['a'], docs['a'])
    check('kept where the server looks for it', f.here('blobs/' + H['a'], H['a']) and (tmp / 'files' / 'blobs' / H['a'][:2] / H['a']).is_file() and not f.here('blobs/' + H['a'], H['b']))
print('test_vm: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
