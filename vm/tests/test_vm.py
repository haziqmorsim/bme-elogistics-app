#!/usr/bin/env python3
"""The company-server version: settings, addresses, the storage folder, taking the data over. Synthetic data only.
   BM_TEST_SRC / BM_TEST_DST: two empty PostgreSQL databases for the copy test (left out when not set)."""
import hashlib
import importlib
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


import run_vm  # noqa: E402

# ── settings ──
good = dict(PORT='3010', BASE_PATH='/elogistic', PUBLIC_ORIGIN='https://autopro.boilermech.com', DB_NAME='elogistic_db', DB_USER='elogistic_app',
            DB_PASSWORD="p@ss/w:o#rd'1", SESSION_SECRET='x' * 40, DATA_DIR='/tmp/none', DB_PORT='5433')
c = run_vm.settings(good)
e = run_vm.program_environment(c)
check('a password with signs in it reaches the database whole', 'p%40ss%2Fw%3Ao%23rd%271@127.0.0.1:5433/elogistic_db' in e['BOILERMECH_DATABASE_URL'], e['BOILERMECH_DATABASE_URL'])
check('Claude and e-mail are off without settings', e['BM_AI_DISABLED'] == '1' and 'SMTP_HOST' not in e)
for name, change in (('no secret', {'SESSION_SECRET': ''}), ('placeholder left in', {'DB_PASSWORD': '<X>'}), ('open to the network', {'HOST': '0.0.0.0'}), ('database elsewhere', {'DB_SERVER': '10.0.0.9'}),
                     ('short secret', {'SESSION_SECRET': 'short'}), ('shared without token', {'LOGIN_MODE': 'shared'}), ('path with a slash', {'BASE_PATH': '/a/b'}), ('port in words', {'PORT': 'x'})):
    try:
        run_vm.settings({**good, **change})
        check('refused: ' + name, False)
    except SystemExit as exc:
        check('refused: ' + name, 'x' * 40 not in str(exc) and good['DB_PASSWORD'] not in str(exc), exc)
e = run_vm.program_environment(run_vm.settings({**good, 'ANTHROPIC_API_KEY': 'k', 'SMTP_HOST': 'relay', 'AI_GATEWAY_TOKEN': '<T>'}))
check('own Claude key and the relay', e['ANTHROPIC_API_KEY'] == 'k' and e['BM_AI_DISABLED'] == '0' and e['SMTP_SECURITY'] == 'relay' and 'BM_AI_GATEWAY_TOKEN' not in e)
e = run_vm.program_environment(run_vm.settings({**good, 'ANTHROPIC_API_KEY': 'k', 'AI_GATEWAY_TOKEN': 't', 'AI_GATEWAY_PATH': '/v1/messages'}))
check('the gateway goes before the key', e['BM_AI_API_URL'] == 'http://127.0.0.1:3100/v1/messages' and 'ANTHROPIC_API_KEY' not in e)

# ── the page after signing in ──
B = '/elogistic'
for v, want in (('/elogistic/profile.html', 1), ('/elogistic/index.html#open=quote:1', 1), ('https://example.com', 0), ('//example.com', 0), ('/elogistic/../auth', 0), ('/elogistic/%2e%2e/auth', 0),
                ('/elogistic\\evil', 0), ('/elogistic/login', 0), ('/elogistic/login.html', 0), ('/elogistic/api/x', 0), ('/other/', 0), ('/elogisticx/', 0), ('/elogistic//example.com', 0), ('/elogistic/a\r\nb', 0), (None, 0)):
    got = run_vm.safe_return(v, B)
    check('return to %r' % (v,), got == (v if want else B + '/'), got)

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
check('nothing Chinese was added', not re.search(r'[\u4e00-\u9fff]', ''.join(p.read_text(encoding='utf-8') for p in (ROOT / 'vm').rglob('*') if p.suffix in ('.py', '.js', '.html', '.ps1', '.xml', '.config', '.example') and p.name != 'test_vm.py')))
cfg = (ROOT / 'vm' / 'deploy' / 'web.config').read_text(encoding='utf-8')
csp = re.search(r'Content-Security-Policy" value="([^"]+)"', cfg).group(1)
check('the policy of the guide, but for one word', csp == "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'", csp)
check('no style and no picture inside a page', not any(re.search(r'<style|\sstyle=|data:image', re.sub(r'<!--[\s\S]*?-->', '', (web / n).read_text(encoding='utf-8'))) for n in ('index.html', 'login.html', 'quotation_workbench.html', 'invoice_verification.html', 'driver.html')))
check('no picture inside a style file', not any('data:' in p.read_text(encoding='utf-8') for p in web.glob('*.css')) and len(list(web.glob('vmimg_*'))) > 5)
check('the policy helper is the second script', re.search(r'vm_shell\.js[^>]*></script><script src="/elogistic/vm_policy\.js', t) is not None)
import run_vm  # noqa: E402
pics = run_vm.Pictures()
one = pics.put(1, 'image/png', b'x' * 10)
check('a picture is only for who sent it', pics.get(1, one) == ('image/png', b'x' * 10) and pics.get(2, one) is None and pics.get(1, 'nope') is None)
pics.ALL = 25
two, three = pics.put(1, 'image/png', b'y' * 10), pics.put(1, 'image/png', b'z' * 10)
check('the oldest makes room', pics.get(1, one) is None and pics.get(1, two) and pics.get(1, three))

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
