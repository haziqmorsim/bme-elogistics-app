"""1C97: the invoice PDFs and Excel workbooks in the company's OneDrive through a Power Automate flow. A stand-in flow and a stand-in bucket, a temporary
database: nothing leaves this machine. Synthetic data only."""
import base64, datetime, hashlib, io, json, os, re, sys, tempfile, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
os.environ['BOILERMECH_DATABASE_URL'] = 'postgresql://u:p@sandbox.supabase.co/postgres'
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c97.sqlite')
for k in ('SUPABASE_SECRET_KEY', 'SUPABASE_SERVICE_ROLE_KEY', 'BM_ONEDRIVE_FLOW_URL', 'BM_HOSTED'):
    os.environ.pop(k, None)
os.environ.update(BM_EGRESS_METER='0', BM_USAGE_METER='0')   # no background writer on the test database
os.environ.update(BM_STORAGE_ENDPOINT='https://acct.r2.cloudflarestorage.com', BM_STORAGE_BUCKET='bm', BM_STORAGE_KEY_ID='id', BM_STORAGE_SECRET='s')
passed = failed = 0
def check(name, ok, info=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, '<-', str(info)[:400])
def raises(fn, words):
    try: fn(); return False
    except Exception as e: return words in str(e) or print('   said:', e)
sha = lambda b: hashlib.sha256(b).hexdigest()
pdf = lambda t: b'%PDF-1.4 synthetic ' + t.encode() + os.urandom(300)

import cloud_store as cs, onedrive_store as od, mail_store
R2, DRIVE, FLOW = {}, {}, {'calls': [], 'down': '', 'n': 0, 'cut': 0, 'exists': False}
def r2(method, key, body=b'', extra=None, timeout=60):
    if method == 'PUT': R2[key] = bytes(body); return 200, {}, b''
    if method == 'DELETE': R2.pop(key, None); return 204, {}, b''
    if key not in R2: return 404, {}, b''
    return 200, {'content-length': str(len(R2[key]))}, R2[key] if method == 'GET' else b''
cs._request = r2
def flow(req, timeout):
    b = json.loads(req.data); FLOW['calls'].append(b)
    if FLOW['down']: raise urllib.error.HTTPError(req.full_url, int(FLOW['down']), 'x', {}, io.BytesIO(b''))
    if b['op'] == 'put':
        if any(v['name'] == b['name'] for v in DRIVE.values()): raise urllib.error.HTTPError(req.full_url, 502, 'exists', {}, io.BytesIO(b''))
        FLOW['n'] += 1; i = 'b!drive.item%d' % FLOW['n']
        blob = base64.b64decode(b['content']); blob = blob[:len(blob) - FLOW['cut']] if FLOW['cut'] else blob
        DRIVE[i] = {'name': b['name'], 'blob': blob}
        return 200, json.dumps({'id': i, 'size': str(len(blob))}).encode()
    if b['id'] not in DRIVE: raise urllib.error.HTTPError(req.full_url, 502, 'gone', {}, io.BytesIO(b''))
    return 200, json.dumps({'content': base64.b64encode(DRIVE[b['id']]['blob']).decode()}).encode()
od._open_url = flow
od.time.sleep = lambda s: None
URL = 'https://prod-1.southeastasia.logic.azure.com/workflows/abc/triggers/manual/paths/invoke?sig=SECRETSIG'
import db_backend
conn = lambda: db_backend.connect(ROOT / 'postgresql_connection', timeout=20)
with conn() as c:
    c.execute('CREATE TABLE IF NOT EXISTS bm_private_evidence_blobs (sha256 TEXT PRIMARY KEY, data BYTEA NOT NULL, size_bytes BIGINT NOT NULL, created_at TEXT NOT NULL)')
    c.execute(cs.TABLE)
    c.execute('CREATE TABLE IF NOT EXISTS invoice_pdf_library (id INTEGER PRIMARY KEY, original_name TEXT, file_hash TEXT)'); c.commit()
def invoice(blob, name):
    with conn() as c: c.execute('INSERT INTO invoice_pdf_library(original_name,file_hash) VALUES(?,?)', (name, sha(blob))); c.commit()
def save(blob, kind='', name=''):
    with conn() as c: r = cs.save_blob(c, sha(blob), blob, None, kind, name); c.commit(); return r
def load(blob):
    with conn() as c: return cs.load_blob(c, sha(blob))

# ---- not set up: exactly as before
old1, old2, photo = pdf('old one'), pdf('old two'), b'\xff\xd8\xff' + os.urandom(400)
check('not set up: a PDF goes to the bucket as before', save(old1, 'Invoice', 'old one.pdf') == 'bucket' and save(photo) == 'bucket' and load(old1) == old1 and not FLOW['calls'])
with conn() as c:
    c.execute('INSERT INTO bm_private_evidence_blobs(sha256,data,size_bytes,created_at) VALUES(?,?,?,?)', (sha(old2), old2, len(old2), 'x')); c.commit()
invoice(old1, 'old one.pdf'); invoice(old2, 'old two.pdf')
evidence = pdf('evidence'); save(evidence)

# ---- connecting
check('not an address of Power Automate', raises(lambda: od.connect('https://example.com/x'), 'not a Power Automate address'))
FLOW['down'] = '401'; check('“Anyone” is missing: says so', raises(lambda: od.connect(URL), 'Who can trigger the flow')); FLOW['down'] = ''
FLOW['cut'] = 5; check('a file kept shorter is noticed', raises(lambda: od.connect(URL), 'instead of')); FLOW['cut'] = 0
check('… and nothing was switched on', not od.enabled())
name = od.connect(URL)
check('a small PDF is saved and read back, then the address is kept', od.enabled() and name in {v['name'] for v in DRIVE.values()})
with conn() as c: kept = c.execute("SELECT value FROM bm_app_settings WHERE key='onedrive'").fetchone()[0]
check('the address is encrypted in the database and never sent to the page', 'SECRETSIG' not in kept and 'SECRETSIG' not in json.dumps(od.status(ROOT)))

# ---- new documents
FLOW['calls'].clear(); before = set(R2)
new = pdf('new'); got = save(new, 'Invoice', 'EX-100/26: March?.pdf')
f = next(v for v in DRIVE.values() if v['blob'] == new)
check('a new PDF is kept in OneDrive only, with a readable name', got == 'onedrive' and set(R2) == before and f['name'] == 'Invoice - EX-100 26 March - %s.pdf' % sha(new)[:8], f['name'])
check('it opens again', load(new) == new)
check('the same PDF twice is one file', save(new, 'Invoice', 'again.pdf') == 'onedrive' and sum(v['blob'] == new for v in DRIVE.values()) == 1)
n0 = len(DRIVE); q0 = pdf('signed work order')
check('any other PDF (evidence, work order, delivery) stays in the bucket', save(q0) == 'bucket' and len(DRIVE) == n0 and load(q0) == q0)
check('a photo stays in the bucket', save(b'\xff\xd8\xff' + b'1' * 400) == 'bucket')
i = next(k for k, v in DRIVE.items() if v['blob'] == new); DRIVE[i]['name'] = 'renamed by somebody.pdf'
check('a file renamed in OneDrive still opens (found by its id)', load(new) == new)
DRIVE[i]['blob'] = new + b'changed'; check('a file changed in OneDrive is never shown as the original', load(new) is None); DRIVE[i]['blob'] = new

# ---- mirrored files: the invoice library, the Land to Land workbook, supplier quotations
folder = Path(tempfile.mkdtemp())
for d in ('invoice_pdf_storage', 'supplier_quote_sources', 'excel_source_library/versions'): (folder / d).mkdir(parents=True)
q = pdf('library'); p = folder / 'invoice_pdf_storage' / (sha(q) + '.pdf'); p.write_bytes(q)
s1 = pdf('quote'); sp = folder / 'supplier_quote_sources' / (sha(s1) + '.pdf'); sp.write_bytes(s1)
xb = b'PK\x03\x04 synthetic workbook'; x = folder / 'excel_source_library' / 'versions' / (sha(xb) + '.xlsx'); x.write_bytes(xb)
check('an invoice of the library goes to OneDrive only', cs.push(p, folder, 'EX-200.pdf') and any(v['name'].startswith('Invoice - EX-200 - ') for v in DRIVE.values()) and not any(k.endswith(p.name) for k in R2))
n0 = len(DRIVE); check('a supplier quotation PDF does not', cs.push(sp, folder, 'Example quote.pdf') and len(DRIVE) == n0 and any(k.endswith(sp.name) for k in R2))
FLOW['cut'] = 3   # Microsoft 365 changes Office files a little: the copy is still a copy
check('the Excel workbook: a copy in OneDrive, the one BoilerMech reads stays in the bucket', cs.push(x, folder, 'Example register.xlsx') and any(v['name'] == 'Excel - Example register - %s.xlsx' % sha(xb)[:8] for v in DRIVE.values()) and any(k.endswith(x.name) for k in R2)); FLOW['cut'] = 0
n0 = len(DRIVE); cs.push(x, folder, 'Example register.xlsx'); check('… once', len(DRIVE) == n0)
p.unlink(); check('opened on another computer: fetched from OneDrive', cs.ensure_local(p, folder) and p.read_bytes() == q)
p.unlink(); x.unlink(); sp.unlink(); r = cs.sync(folder)
check('the regular pass brings the others back and leaves the invoice for when it is opened', x.read_bytes() == xb and sp.is_file() and not p.is_file() and not r['failed'], r)

# ---- OneDrive down: nothing is lost, nobody waits twice
FLOW['down'] = '502'; od._state['downUntil'] = 0; late = pdf('late'); FLOW['calls'].clear()
invoice(late, 'late.pdf')
check('OneDrive down: the invoice goes to the bucket', save(late, 'Invoice', 'late.pdf') == 'bucket' and R2['blobs/' + sha(late)] == late and load(late) == late)
calls = len(FLOW['calls']); save(pdf('later'), 'Invoice', 'later.pdf'); check('… and for two minutes the flow is not tried again', len(FLOW['calls']) == calls)
check('… the page is told why', 'could not finish' in od.status(ROOT)['lastError'])
FLOW['down'] = ''; od._state['downUntil'] = 0
half = pdf('half'); DRIVE['cut'] = {'name': od.file_name('Invoice', 'half.pdf', sha(half)), 'blob': b''}
x2 = b'PK\x03\x04 older workbook'; R2['files/excel_source_library/versions/' + sha(x2) + '.xlsx'] = x2
with conn() as c: c.execute("INSERT INTO bm_cloud_files(path,sha256,size_bytes,uploaded_at) VALUES(?,?,?,'x')", ('excel_source_library/versions/' + sha(x2) + '.xlsx', sha(x2), len(x2))); c.commit()
check('a file left by a save that was cut off does not block the next one', save(half, 'Invoice', 'half.pdf') == 'onedrive' and load(half) == half)

# ---- the invoices and workbooks saved before
w = od.status(ROOT); check('the page counts what is still in the old storage', w['waiting'] == 4 and w['excel'] == 1, w)
check('the daily call copies nothing before the move was started', od.daily(ROOT) is None)
od.start_moving(); r = od.move_batch(ROOT)
check('they are copied (from the bucket and from the database); nothing else is', r['left'] == 0 and r['copied'] == 4 and not r['failed'] and not any(v['blob'] in (evidence, q0, s1, photo) for v in DRIVE.values()), r)
check('… and nothing was removed', 'blobs/' + sha(old1) in R2 and load(old2) == old2)
check('… again: nothing to do', od.move_batch(ROOT) == {'copied': 0, 'failed': [], 'left': 0})
R2.pop('blobs/' + sha(late)); check('a bucket copy that is gone: read from OneDrive', load(late) == late); R2['blobs/' + sha(late)] = late
i1 = next(k for k, v in DRIVE.items() if v['blob'] == old1); keep = DRIVE.pop(i1)
r = od.clean_batch(ROOT)
check('old copies are removed after the check; one whose file was deleted from OneDrive is kept', r['removed'] == 2 and r['left'] == 1 and 'blobs/' + sha(old1) in R2 and 'blobs/' + sha(late) not in R2, r)
check('… photos, evidence and the Excel workbooks are untouched', load(photo) == photo and load(evidence) == evidence and 'files/excel_source_library/versions/' + sha(x2) + '.xlsx' in R2)
with conn() as c: n = c.execute('SELECT COUNT(*) FROM bm_private_evidence_blobs').fetchone()[0]
check('… and the database is freed', n == 0, n)
check('every document still opens', load(old1) == old1 and load(old2) == old2 and load(late) == late)
DRIVE[i1] = keep; od._bad.clear(); r = od.clean_batch(ROOT); check('the last one follows when its file is back', r['removed'] == 1 and r['left'] == 0 and load(old1) == old1, r)

# ---- the real database driver: a % in a query without values is text, not a place for a value
class Cur:
    description = None; rowcount = 0
    def execute(self, q, v=()): SENT.append((q, v))
class Cx:
    def cursor(self): return Cur()
SENT = []; pg = db_backend._PGConnection.__new__(db_backend._PGConnection); pg._cx, pg._ddl, pg.row_factory = Cx(), [], None
pg.execute("SELECT path FROM bm_cloud_files WHERE path LIKE 'blobs/%'"); pg.execute('SELECT 1 FROM t WHERE a=?', ('x',)); pg.execute('SELECT 1')
check('LIKE without values reaches PostgreSQL as it is', SENT[0][1] is None and SENT[1][1] == ('x',) and SENT[2][1] == (), SENT)

# ---- names, pages, settings files
check('file names OneDrive accepts, never longer than needed', od.file_name('Invoice', 'a' * 64, 'b' * 64) == 'Invoice - bbbbbbbb.pdf' and len(od.file_name('Invoice', 'x' * 300 + '.pdf', 'c' * 64)) < 125 and not re.search(r'[\\/:*?"<>|#%]', od.file_name('Quotation', 'a/b\\c:d*e?f"g<h>i|j#k%.pdf', 'd' * 64)))
read = lambda p: (ROOT / p).read_text(encoding='utf-8')
html, js, srv = read('web/admin.html'), read('web/admin_storage.js'), read('server.py')
check('the page: panel, steps with texts to copy, script', all(t in html for t in ('id="storagePanel"', 'id="driveX1"', 'id="driveX2"', 'id="driveX3"', 'admin_storage.js', 'href="#storagePanel"')))
check('administrators only', "if user.get('role')!='admin':return self.respond(403,{'error':'Only an administrator can change where the PDFs are kept'})" in srv)
check('no Chinese on the page', not re.search(r'[\u4e00-\u9fff]', js + html + read('backend/onedrive_store.py')))
import pg_launcher as PL
with tempfile.TemporaryDirectory() as d:
    d = Path(d); (d / 'home').mkdir(); url = 'BOILERMECH_DATABASE_URL=postgresql://postgres.example:pw@example.pooler.supabase.com:5432/postgres\n'
    (d / '.env.supabase.postgres').write_text(url, encoding='utf-8'); (d / 'home' / 'app.env.postgres').write_text(url.replace('pw', 'old'), encoding='utf-8')
    PL.settle_env_files(d, d / 'home'); keep_root, PL.root = PL.root, d; os.environ['BM_KEYS_FILE'] = str(d / 'home' / 'keys.env')
    try: dsn = PL.load_config()
    except SystemExit as e: dsn = str(e)
    PL.root = keep_root
    check('one database file is enough: .env.postgres is not needed and not brought back', dsn == url.split('=', 1)[1].strip() and not (d / '.env.postgres').exists(), dsn)
print(f'{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
