"""V1C23: files in a private cloud bucket, this PC keeps a cache.

  · Supabase Storage with only the project's secret key (bucket made the first time), or any S3-compatible bucket
    (Cloudflare R2 …) with signed requests.
  · New invoice PDFs / evidence go to the bucket, not into the database; old ones are moved out only after the
    bucket's copy was downloaded and its SHA-256 matched.
  · A new PC (empty folders) gets the files back; the administrator page shows how full the free plan is.
Stand-in bucket and a temporary database only; nothing leaves this machine.
"""
import datetime
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c23.sqlite')
for k in ('SUPABASE_SECRET_KEY', 'SUPABASE_SERVICE_ROLE_KEY', 'BM_STORAGE_ENDPOINT', 'BM_STORAGE_BUCKET', 'BM_STORAGE_KEY_ID', 'BM_STORAGE_SECRET'):
    os.environ.pop(k, None)
import cloud_store as cs   # noqa: E402
import supabase_admin   # noqa: E402

# ── S3 signature: the published AWS example (GET /test.txt, examplebucket) ──
hd, auth = cs.sign('GET', 'examplebucket.s3.amazonaws.com', '/test.txt', {'range': 'bytes=0-9'},
                   'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'AKIAIOSFODNN7EXAMPLE',
                   'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', 'us-east-1', datetime.datetime(2013, 5, 24, tzinfo=datetime.timezone.utc))
check('S3 signing matches the AWS reference example', auth.endswith('Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41'), auth)

check('without settings: off, files stay on this PC', not cs.enabled())
os.environ['SUPABASE_SECRET_KEY'] = 'sb_secret_' + 'K' * 32
real_url = supabase_admin._url
supabase_admin._url = lambda: 'https://abcdefghijklmnopqrst.supabase.co'
check('only the Supabase secret key → Supabase Storage on', cs.enabled() and cs.provider() == 'Supabase Storage' and cs.config()['bucket'] == 'boilermech-files')
os.environ['BM_STORAGE_ENDPOINT'] = 'https://acct.r2.cloudflarestorage.com'
os.environ.update(BM_STORAGE_BUCKET='bm', BM_STORAGE_KEY_ID='id', BM_STORAGE_SECRET='s')
check('S3 settings take over (Cloudflare R2)', cs.provider() == 'Cloudflare R2' and cs.config()['mode'] == 's3')
for k in ('BM_STORAGE_ENDPOINT', 'BM_STORAGE_BUCKET', 'BM_STORAGE_KEY_ID', 'BM_STORAGE_SECRET'):
    os.environ.pop(k)

# ── a stand-in Supabase Storage ──
BUCKETS, OBJ, CALLS = set(), {}, []


class Resp(io.BytesIO):
    def __init__(self, body=b'', status=200):
        super().__init__(body)
        self.status = status
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake(req, timeout=0):
    url, m = req.full_url, req.get_method()
    path = urllib.parse.unquote(url.split('/storage/v1/')[1])
    CALLS.append((m, path, dict(req.header_items())))
    if req.get_header('Authorization') != 'Bearer ' + os.environ['SUPABASE_SECRET_KEY']:
        raise urllib.error.HTTPError(url, 403, 'x', {}, io.BytesIO(b'{"message":"Invalid signature"}'))
    if path == 'bucket' and m == 'POST':
        b = json.loads(req.data)
        if b['public'] is not False:
            raise AssertionError('bucket must be private')
        if b['id'] in BUCKETS:
            raise urllib.error.HTTPError(url, 409, 'x', {}, io.BytesIO(b'{"message":"The resource already exists"}'))
        BUCKETS.add(b['id'])
        return Resp(b'{}')
    if path.startswith('object/list/') and m == 'POST':
        b = json.loads(req.data)
        pre = b['prefix'] + '/' if b['prefix'] else ''
        return Resp(json.dumps([{'name': k[len(pre):], 'metadata': {'size': len(v)}} for k, v in OBJ.items()
                                if k.startswith(pre) and '/' not in k[len(pre):] and b['search'] in k[len(pre):]]).encode())
    if path.startswith('object/boilermech-files/'):
        key = path[len('object/boilermech-files/'):]
        if 'boilermech-files' not in BUCKETS:
            raise urllib.error.HTTPError(url, 404, 'x', {}, io.BytesIO(b'{"message":"Bucket not found"}'))
        if m == 'POST':
            OBJ[key] = req.data
            return Resp(b'{"Key":"x"}')
        if m == 'GET':
            if key not in OBJ:
                raise urllib.error.HTTPError(url, 400, 'x', {}, io.BytesIO(b'{"error":"not_found","message":"Object not found"}'))
            return Resp(OBJ[key])
    if path == 'object/boilermech-files' and m == 'DELETE':
        for k in json.loads(req.data)['prefixes']:
            OBJ.pop(k, None)
        return Resp(b'[]')
    raise urllib.error.HTTPError(url, 400, 'x', {}, io.BytesIO(b'{"message":"unexpected"}'))


real_open = cs.urllib.request.urlopen
cs.urllib.request.urlopen = fake
try:
    blob = b'%PDF-1.4 synthetic invoice ' + os.urandom(2000)
    cs.put('blobs/abc', blob, 'application/pdf')
    check('first use makes the private bucket, then uploads', 'boilermech-files' in BUCKETS and OBJ['blobs/abc'] == blob)
    check('… with the secret key in both headers', any(c[0] == 'POST' and c[2].get('Apikey', '').startswith('sb_secret_') for c in CALLS))
    cs.put('blobs/abc', blob + b'x', 'application/pdf')
    check('saving again replaces (upsert)', OBJ['blobs/abc'] == blob + b'x' and any(c[2].get('X-upsert') == 'true' for c in CALLS))
    check('head: size of a stored object', cs.head('blobs/abc') == {'size': len(blob) + 1, 'sha256': ''})
    check('head / get of a missing object → nothing (not an error)', cs.head('blobs/nope') is None and cs.get('blobs/nope') is None)
    check('get returns the bytes', cs.get('blobs/abc') == blob + b'x')
    cs.delete('blobs/abc')
    check('delete', 'blobs/abc' not in OBJ)
    try:
        cs.put('files/big.pdf', b'0' * (50 * 1024 * 1024 + 1))
        check('over 50 MB is refused before sending (free plan limit)', False)
    except cs.StoreError as e:
        check('over 50 MB is refused before sending (free plan limit)', '50 MB' in str(e))

    # ── with a database: evidence goes to the bucket, old evidence moves out safely ──
    if os.environ.get('BM_V157A_DB_TESTS') == '1':
        import db_backend as dbb
        tmp = Path(tempfile.mkdtemp())
        (tmp / 'postgresql_connection').write_text('x')
        for d in ('invoice_pdf_storage', 'excel_source_library/versions', 'supplier_quote_sources'):
            (tmp / d).mkdir(parents=True)
        with dbb.connect(tmp / 'postgresql_connection') as c:
            c.execute('CREATE TABLE IF NOT EXISTS bm_private_evidence_blobs (sha256 TEXT PRIMARY KEY, data BYTEA NOT NULL, size_bytes BIGINT NOT NULL, created_at TEXT NOT NULL)')
            old = b'%PDF-1.4 old evidence in the database ' + os.urandom(3000)
            c.execute('INSERT INTO bm_private_evidence_blobs VALUES(?,?,?,?)', (hashlib.sha256(old).hexdigest(), old, len(old), 'then'))
            c.commit()
        new = b'%PDF-1.4 new evidence ' + os.urandom(4000)
        dn = hashlib.sha256(new).hexdigest()
        with dbb.connect(tmp / 'postgresql_connection') as c:
            where = cs.save_blob(c, dn, new)
            c.commit()
        with dbb.connect(tmp / 'postgresql_connection') as c:
            in_db = c.execute('SELECT COUNT(*) FROM bm_private_evidence_blobs WHERE sha256=?', (dn,)).fetchone()[0]
            back = cs.load_blob(c, dn)
        check('new evidence goes to the bucket, not into the database', where == 'bucket' and in_db == 0 and OBJ['blobs/' + dn] == new)
        check('… and is read back, hash checked', back == new)
        # bucket unreachable → the database keeps it (nothing lost)
        cs.urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError('offline'))
        cs._bucket_ready.clear()
        off = b'%PDF-1.4 saved while offline ' + os.urandom(100)
        with dbb.connect(tmp / 'postgresql_connection') as c:
            w2 = cs.save_blob(c, hashlib.sha256(off).hexdigest(), off)
            c.commit()
        check('bucket offline: kept in the database instead', w2 == 'database')
        cs.urllib.request.urlopen = fake
        # files: a saved invoice PDF and the Excel workbook go up; a new PC gets them back
        pdf = tmp / 'invoice_pdf_storage' / 'x.pdf'
        pdf.write_bytes(new)
        xl = tmp / 'excel_source_library' / 'Logistic Land to Land Analysis.xlsx'
        xl.write_bytes(b'PK synthetic workbook')
        (tmp / 'invoice_pdf_storage' / '_pending').mkdir()
        (tmp / 'invoice_pdf_storage' / '_pending' / 'tok.pdf').write_bytes(b'staging')
        out = cs.sync(tmp)
        check('sync sends every file once', out['uploaded'] == 2 and 'files/invoice_pdf_storage/x.pdf' in OBJ and 'files/excel_source_library/Logistic Land to Land Analysis.xlsx' in OBJ, out)
        check('… never the upload staging area', not any('_pending' in k for k in OBJ))
        check('… a second sync sends nothing', cs.sync(tmp)['uploaded'] == 0)
        pdf.unlink()
        xl.unlink()
        check('a new PC: ensure_local fetches a missing file on demand', cs.ensure_local(pdf, tmp) and pdf.read_bytes() == new)
        out = cs.sync(tmp)
        check('… and the start-up sync brings back the rest', out['downloaded'] == 1 and xl.read_bytes() == b'PK synthetic workbook', out)
        # move the old evidence out of the database
        cop = cs.copy_db_blobs(tmp)
        fr = cs.free_database_space(tmp)
        with dbb.connect(tmp / 'postgresql_connection') as c:
            left = c.execute('SELECT COUNT(*) FROM bm_private_evidence_blobs').fetchone()[0]
            got = cs.load_blob(c, hashlib.sha256(old).hexdigest())
        check('old evidence copied, checked, then removed from the database', cop['copied'] >= 1 and fr['removed'] == 2 and left == 0, (cop, fr, left))
        check('… and still opens from the bucket', got == old)
        st = cs.status(tmp)
        check('usage meter: files + evidence counted against the 1 GB free plan',
              st['enabled'] and st['freeQuotaBytes'] == 1024 ** 3 and st['usedBytes'] >= len(new) + len(old) and 0 < st['usedShare'] < 0.01 and not st['warn'], {k: st.get(k) for k in ('usedBytes', 'usedShare', 'cloudBytes', 'cloudFiles', 'blobBytes', 'error')})
        check('… nothing missing on this PC', st['missingHere'] == 0, st)
        # bucket copy damaged → database copy is NOT removed
        bad = b'%PDF-1.4 another ' + os.urandom(500)
        dbad = hashlib.sha256(bad).hexdigest()
        with dbb.connect(tmp / 'postgresql_connection') as c:
            c.execute('INSERT INTO bm_private_evidence_blobs VALUES(?,?,?,?)', (dbad, bad, len(bad), 'then'))
            c.commit()
        real_put = cs.put
        cs.put = lambda key, b, ct='': OBJ.__setitem__(key, b[:-1])   # stores a damaged copy
        fr2 = cs.free_database_space(tmp)
        cs.put = real_put
        with dbb.connect(tmp / 'postgresql_connection') as c:
            kept = c.execute('SELECT COUNT(*) FROM bm_private_evidence_blobs WHERE sha256=?', (dbad,)).fetchone()[0]
        check('a copy that does not match byte for byte → stays in the database', fr2['kept'] == 1 and kept == 1, fr2)
        # weekly copy of the database
        check('backup due when there is none yet', cs.backup_due(tmp))
        bk = cs.backup_database(tmp, today='2026-12-01')
        names = [k for k in OBJ if k.startswith('backups/2026-12-01/')]
        man = json.loads(OBJ['backups/2026-12-01/manifest.json'])
        check('weekly copy: one file per table + manifest', bk['tables'] >= 1 and 'backups/2026-12-01/bm_cloud_files.jsonl.gz' in names and man['tables'], (bk, names))
        check('… evidence PDFs are not copied again', 'backups/2026-12-01/bm_private_evidence_blobs.jsonl.gz' not in names)
        import gzip
        rows = gzip.decompress(OBJ['backups/2026-12-01/bm_cloud_files.jsonl.gz']).decode().splitlines()
        check('… rows readable (JSON lines, gzip)', rows and isinstance(json.loads(rows[0]), (dict, list)))
        check('… not due again for a week', not cs.backup_due(tmp, now=datetime.datetime(2026, 12, 5, tzinfo=datetime.timezone.utc))
              and cs.backup_due(tmp, now=datetime.datetime(2026, 12, 8, tzinfo=datetime.timezone.utc)))
        for d in range(2, 11):
            cs.backup_database(tmp, today=f'2026-12-{d + 1:02d}')
        kept = sorted({k.split('/')[1] for k in OBJ if k.startswith('backups/')})
        check('… only the newest 8 copies are kept', len(kept) == 8 and kept[0] == '2026-12-04', kept)
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print('SKIP database checks (set BM_V157A_DB_TESTS=1)')
finally:
    cs.urllib.request.urlopen = real_open
    supabase_admin._url = real_url
    os.environ.pop('SUPABASE_SECRET_KEY', None)

# ── wiring ──
src = lambda f: open(os.path.join(ROOT, f), encoding='utf-8').read()
srv = src('server.py')
check('server: start-up downloads missing files, then syncs every 10 minutes', 'cloud_store.hydrate_now(ROOT)' in srv and 'cloud_store.start_background(ROOT)' in srv)
check('no usage bar / move button any more (not wanted)', 'cloud-files' not in srv and 'cloudPanel' not in src('web/admin.html'))
check('Excel workbook fetched when this PC does not have it', srv.count('cloud_store.ensure_local(') >= 2)
check('quotation originals: sent when saved, fetched when missing', 'push_later(path, ROOT)' in src('backend/supplier_document_import.py') and 'ensure_local(p, ROOT)' in src('backend/supplier_document_import.py'))
check('Excel versions sent when kept', 'cloud_store.push_later(path,root)' in src('backend/land_analysis.py'))
check('invoice PDFs: no longer written into the database directly', 'INSERT INTO bm_private_evidence_blobs' not in src('backend/invoice_pdf_library.py') + src('backend/invoice_verification.py'))
# ── keys survive a new version: remembered in the user's home folder ──
import pg_launcher as pl   # noqa: E402
kd = Path(tempfile.mkdtemp())
os.environ['BM_KEYS_FILE'] = str(kd / 'home' / 'keys.env')
app = kd / 'app.env'
app.write_text('BOILERMECH_DATABASE_URL=postgresql://x\nBM_STORAGE_ENDPOINT=https://acct.r2.cloudflarestorage.com\nBM_STORAGE_BUCKET=boilermech-files\n'
               'BM_STORAGE_KEY_ID=kid\nBM_STORAGE_SECRET=ksecret\nBM_STORAGE_REGION=auto\n', encoding='utf-8')
for k in pl.KEY_NAMES:
    os.environ.pop(k, None)
pl.load_keys([app])
home = (kd / 'home' / 'keys.env').read_text(encoding='utf-8')
check('keys from the app folder are remembered outside it', 'BM_STORAGE_SECRET=ksecret' in home and 'BOILERMECH_DATABASE_URL' not in home)
for k in pl.KEY_NAMES:
    os.environ.pop(k, None)
fresh = kd / 'new.env'
fresh.write_text('BOILERMECH_DATABASE_URL=postgresql://x\n', encoding='utf-8')
src_ = pl.load_keys([fresh])
check('a new version without the lines still gets them', os.environ.get('BM_STORAGE_KEY_ID') == 'kid' and src_.get('BM_STORAGE_SECRET') == 'remembered copy')
check('… and goes to Cloudflare R2', cs.enabled() and cs.provider() == 'Cloudflare R2')
for k in pl.KEY_NAMES:
    os.environ.pop(k, None)
os.environ.pop('BM_KEYS_FILE', None)
check('weekly database copy skips the evidence PDFs table', 'bm_private_evidence_blobs' in cs.BACKUP_SKIP)
print(f'V1C23 CLOUD FILES TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
