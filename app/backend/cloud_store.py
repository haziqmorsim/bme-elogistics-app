"""1C23: files in the cloud, the PC (or server) keeps only a cache.

Any S3-compatible bucket works — the recommended one is Cloudflare R2 (10 GB free, no download fees);
Supabase Storage, Backblaze B2 or Amazon S3 work the same way. Settings (in .env.supabase.postgres or the host's
environment variables; nobody types them into the app):

    BM_STORAGE_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com
    BM_STORAGE_BUCKET=boilermech-files
    BM_STORAGE_KEY_ID=<access key id>
    BM_STORAGE_SECRET=<secret access key>
    BM_STORAGE_REGION=auto            (R2: auto; S3 / Supabase: the bucket's region)

Or, simplest: Supabase Storage with the project's secret key — the same SUPABASE_SECRET_KEY=sb_secret_… line that
keeps Supabase → Authentication → Users in step. Nothing else to set; the private bucket “boilermech-files” is made
the first time. (Free plan: 1 GB in all, 50 MB per file. The administrator page shows how much is used.)

What goes there
  · files/<folder>/<name> — every file in the folders below (invoice PDFs, the Land to Land Excel and its versions,
    quotation originals). Written the moment they are saved, and every 10 minutes anything missed is sent.
  · blobs/<sha256> — evidence documents (invoice PDFs, supporting documents) that used to be stored INSIDE the
    PostgreSQL database. The free database stops at 500 MB, so new ones go to the bucket instead; old ones are copied
    over and, only when an administrator presses “Free database space”, removed from the database after the copy in
    the bucket has been checked byte for byte.
A new PC or a cloud server starts with empty folders: the files are downloaded again when the app starts.
Without these settings everything works exactly as before (files on this PC, evidence in the database).
"""
import datetime
import hashlib
import hmac
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ('invoice_pdf_storage', 'excel_source_library', 'supplier_quote_sources', 'invoice_sources_pending_review',
           'quotation_source_evidence')
# 1C26: the company data files of the program folder travel through the bucket too, so a cloud server built from
# the code-only GitHub copy (Vercel) gets them: the PC sends them, the cloud server only downloads them.
DATA_FILES = tuple('data/' + n for n in (
    'Audited_Fee_Data.json', 'V39A_18NOV_FEE_STAGING.csv', 'V39A_18NOV_INVOICE_HEADERS.csv',
    'V42A_18NOV_PAGE_INVOICE_REFS.json', 'V42A_18NOV_USER_PROJECT_MAPPING.json',
    'V45A_18NOV_INVOICE_HEADER_EVIDENCE.json', 'quotation_source_payloads.json', 'quotation_lcl2026_payloads.json',
    'project_number_mapping.json', 'invoice_number_mapping.json', 'bm_company_data.js'))
# 1C42: big data files a cloud server only needs for a one-time import — fetched when used, not at every start
LAZY_DATA = ('data/quotation_lcl2026_payloads.json', 'data/quotation_source_payloads.json',
             # 1C46: the page records (≈ 0.5 MB, asked for once per browser and build) and the audited fee ledger
             # (≈ 0.5 MB, read at start only when the bucket holds a version not imported yet) — see ensure_data()
             'data/bm_company_data.js', 'data/Audited_Fee_Data.json')
SKIP_PARTS = ('_pending', '.land_import_staging', '__pycache__')
SKIP_SUFFIX = ('.upload', '.restore', '.tmp', '.part', '_incoming.xlsx')
TABLE = '''CREATE TABLE IF NOT EXISTS bm_cloud_files (
    path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, size_bytes BIGINT NOT NULL, uploaded_at TEXT NOT NULL, deleted_at TEXT)'''
SYNC_MINUTES = 10
_lock = threading.RLock()
_state = {'lastSync': None, 'lastError': '', 'uploaded': 0, 'downloaded': 0, 'running': False}


class StoreError(Exception):
    pass


FREE_QUOTA = {'Supabase Storage': 1024 ** 3, 'Cloudflare R2': 10 * 1024 ** 3}
MAX_FILE = {'Supabase Storage': 50 * 1024 ** 2}
DEFAULT_BUCKET = 'boilermech-files'


def config():
    get = lambda k: str(os.environ.get(k) or '').strip()
    if get('BM_STORAGE_DIR'):            # 1D15: the company's own server — the same files in a folder of that server
        return {'mode': 'folder', 'endpoint': get('BM_STORAGE_DIR'), 'bucket': 'folder', 'key': 'folder', 'secret': 'folder', 'region': ''}
    endpoint = get('BM_STORAGE_ENDPOINT').rstrip('/')
    if endpoint:
        return {'mode': 's3', 'endpoint': endpoint, 'bucket': get('BM_STORAGE_BUCKET'), 'key': get('BM_STORAGE_KEY_ID'),
                'secret': get('BM_STORAGE_SECRET'), 'region': get('BM_STORAGE_REGION') or 'auto'}
    # V1C23: Supabase Storage through the project's secret key (no separate S3 keys needed)
    try:
        import supabase_admin
        url, key = supabase_admin._url(), supabase_admin._key()
    except Exception:  # noqa: BLE001
        url, key = '', ''
    return {'mode': 'supabase', 'endpoint': url, 'bucket': get('BM_STORAGE_BUCKET') or DEFAULT_BUCKET, 'key': 'secret-key',
            'secret': key, 'region': ''}


def enabled():
    c = config()
    if c['mode'] == 'folder':
        return True
    return bool(c['endpoint'].startswith('https://') and c['bucket'] and c['key'] and c['secret'])


def provider():
    if config()['mode'] == 'folder':
        return 'Folder on this server'
    if config()['mode'] == 'supabase':
        return 'Supabase Storage'
    host = urllib.parse.urlsplit(config()['endpoint']).hostname or ''
    return ('Cloudflare R2' if host.endswith('r2.cloudflarestorage.com') else 'Supabase Storage' if 'supabase' in host
            else 'Backblaze B2' if 'backblaze' in host else 'Amazon S3' if host.endswith('amazonaws.com') else host or '—')


# ── AWS Signature Version 4 (what every S3-compatible store accepts) ──
def _h(data):
    return hashlib.sha256(data).hexdigest()


# 1C57c · the public code copy (and a code zip) holds small placeholders of the data files. A PC folder made from one
# must never send them to the bucket over the company's real files: a placeholder counts as "missing here" (downloaded
# from the bucket, never uploaded).
_PLACEHOLDER_SHA = frozenset(('2c4e1923abc50b9a', '44136fa355b3678a', '4f53cda18c2baa0c', '5dd8f7eece7bec96',
                              '86157c9ae547e937', 'b4442dd5b978491c', 'c5e5559819f4956d', 'f463a8733fe85a18',
                              'f6a459f9b572ffae', 'feffa452de2e0205'))


def _is_placeholder_blob(blob):
    if len(blob) > 4096:
        return False
    return _h(blob)[:16] in _PLACEHOLDER_SHA or blob.strip().lstrip(b'\xef\xbb\xbf') in (b'', b'[]', b'{}') or b'Placeholder:' in blob


def placeholder(path):
    """A data file that is only the public placeholder (or empty)."""
    try:
        blob = Path(path).read_bytes()
    except OSError:
        return True
    return _is_placeholder_blob(blob)


def _hmac(key, msg):
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def sign(method, host, path, headers, payload_hash, key_id, secret, region, when, query=''):
    """Return the Authorization header for one request (headers: lower-case names, must include host)."""
    amz = when.strftime('%Y%m%dT%H%M%SZ')
    day = amz[:8]
    hd = {k.lower(): ' '.join(str(v).split()) for k, v in headers.items()}
    hd['host'] = host
    hd['x-amz-date'] = amz
    hd['x-amz-content-sha256'] = payload_hash
    names = sorted(hd)
    canonical = '\n'.join([method, path, query, ''.join(f'{n}:{hd[n]}\n' for n in names), ';'.join(names), payload_hash])
    scope = f'{day}/{region}/s3/aws4_request'
    to_sign = '\n'.join(['AWS4-HMAC-SHA256', amz, scope, _h(canonical.encode())])
    k = _hmac(_hmac(_hmac(_hmac(('AWS4' + secret).encode(), day), region), 's3'), 'aws4_request')
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    return hd, f'AWS4-HMAC-SHA256 Credential={key_id}/{scope}, SignedHeaders={";".join(names)}, Signature={sig}'


_bucket_ready = set()


def _sb(method, path, body=None, headers=None, timeout=60):
    """One call to the Supabase Storage REST API with the secret key."""
    c = config()
    hd = {'apikey': c['secret'], 'Authorization': 'Bearer ' + c['secret']}
    hd.update(headers or {})
    req = urllib.request.Request(c['endpoint'] + '/storage/v1/' + path, data=body, method=method, headers=hd)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode('utf-8', 'replace')
        return e.code, {}, detail.encode()
    except (urllib.error.URLError, OSError) as e:
        raise StoreError(f'Cannot reach Supabase Storage: {getattr(e, "reason", e)}')


def _sb_bucket():
    c = config()
    if c['bucket'] in _bucket_ready:
        return
    st, _, body = _sb('POST', 'bucket', json.dumps({'id': c['bucket'], 'name': c['bucket'], 'public': False}).encode(),
                      {'Content-Type': 'application/json'})
    text = body.decode('utf-8', 'replace').lower()
    if st in (200, 201) or 'exist' in text or 'duplicate' in text or st == 409:
        _bucket_ready.add(c['bucket'])
        return
    if st in (401, 403):
        raise StoreError('Supabase refused the secret key — copy SUPABASE_SECRET_KEY again from Project Settings → API Keys.')
    raise StoreError(f'Could not make the storage bucket ({st}): {text[:200]}')


def _sb_request(method, key, body=b'', extra=None, timeout=60):
    c = config()
    _sb_bucket()
    obj = urllib.parse.quote(c['bucket'], safe='') + '/' + urllib.parse.quote(key, safe='/-_.~')
    if method == 'PUT':
        lim = MAX_FILE['Supabase Storage']
        if len(body) > lim:
            raise StoreError(f'{key}: {len(body) // 1048576} MB is over the 50 MB per-file limit of the Supabase free plan')
        st, hd, out = _sb('POST', 'object/' + obj, body, {'Content-Type': (extra or {}).get('content-type', 'application/octet-stream'),
                                                           'x-upsert': 'true'}, timeout)
    elif method == 'HEAD':
        folder, _, name = key.rpartition('/')
        st, hd, out = _sb('POST', 'object/list/' + urllib.parse.quote(c['bucket'], safe=''),
                          json.dumps({'prefix': folder, 'search': name, 'limit': 100}).encode(), {'Content-Type': 'application/json'})
        if st == 200:
            for item in json.loads(out or b'[]'):
                if item.get('name') == name:
                    return 200, {'content-length': str((item.get('metadata') or {}).get('size') or 0)}, b''
            return 404, {}, b''
    elif method == 'DELETE':
        st, hd, out = _sb('DELETE', 'object/' + urllib.parse.quote(c['bucket'], safe=''), json.dumps({'prefixes': [key]}).encode(),
                          {'Content-Type': 'application/json'})
    else:
        st, hd, out = _sb('GET', 'object/' + obj, None, None, timeout)
    if st in (400, 404) and method in ('GET', 'HEAD') and (st == 404 or b'not found' in out.lower()):
        return 404, {}, b''
    if st in (401, 403):
        raise StoreError('Supabase refused the secret key — copy SUPABASE_SECRET_KEY again from Project Settings → API Keys.')
    if st >= 300:
        raise StoreError(f'Supabase Storage error {st}: {out[:200].decode("utf-8", "replace")}')
    return st, hd, out


def _folder_request(method, key, body=b''):
    """1D15: BM_STORAGE_DIR — one file per key, written beside its place and then moved there, so a file is never half."""
    base = Path(config()['endpoint'])
    parts = [p for p in str(key).split('/') if p]
    if not parts or any(p in ('.', '..') or re.search(r'[\\:*?"<>|\x00-\x1f]', p) for p in parts):
        raise StoreError('Not a file name for the storage folder: ' + str(key)[:120])
    if parts[0] == 'blobs' and len(parts) == 2:      # thousands of documents: by the first two letters of the fingerprint
        parts = ['blobs', parts[1][:2], parts[1]]
    p = base.joinpath(*parts)
    try:
        if method == 'PUT':
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name('%s.%d.%d.part' % (p.name, os.getpid(), threading.get_ident()))
            tmp.write_bytes(bytes(body))
            os.replace(tmp, p)
            return 200, {}, b''
        if method == 'DELETE':
            if p.is_file():
                p.unlink()
            return 200, {}, b''
        if not p.is_file():
            return 404, {}, b''
        if method == 'HEAD':
            return 200, {'content-length': str(p.stat().st_size)}, b''
        return 200, {}, p.read_bytes()
    except OSError as e:
        raise StoreError('The storage folder on the server cannot be used: ' + (e.strerror or type(e).__name__))


def _request(method, key, body=b'', extra=None, timeout=60):
    c = config()
    if not enabled():
        raise StoreError('Cloud storage is not set up')
    if c['mode'] == 'folder':
        return _folder_request(method, key, body)
    if c['mode'] == 'supabase':
        return _sb_request(method, key, body, extra, timeout)
    parts = urllib.parse.urlsplit(c['endpoint'])
    path = (parts.path.rstrip('/') + '/' + urllib.parse.quote(c['bucket'], safe='') + '/'
            + urllib.parse.quote(key, safe='/-_.~'))
    payload = _h(body or b'')
    hd, auth = sign(method, parts.netloc, path, dict(extra or {}), payload, c['key'], c['secret'], c['region'],
                    datetime.datetime.now(datetime.timezone.utc))
    hd['authorization'] = auth
    hd.pop('host', None)
    req = urllib.request.Request(f'{parts.scheme}://{parts.netloc}{path}', data=body if method == 'PUT' else None,
                                 method=method, headers=hd)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), (r.read() if method == 'GET' else b'')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return 404, {}, b''
        detail = e.read()[:300].decode('utf-8', 'replace')
        if e.code in (401, 403):
            raise StoreError(f'The storage bucket refused the keys ({e.code}). Check BM_STORAGE_KEY_ID / BM_STORAGE_SECRET '
                             f'and that the key may read and write “{c["bucket"]}”. {detail}')
        raise StoreError(f'Storage error {e.code}: {detail}')
    except (urllib.error.URLError, OSError) as e:
        raise StoreError(f'Cannot reach the storage bucket: {getattr(e, "reason", e)}')


def put(key, blob, content_type='application/octet-stream'):
    st, _, _ = _request('PUT', key, blob, {'content-type': content_type, 'x-amz-meta-sha256': _h(blob)}, timeout=300)
    if st not in (200, 201):
        raise StoreError(f'Upload refused ({st})')
    return True


def head(key):
    st, hd, _ = _request('HEAD', key)
    if st == 404:
        return None
    low = {k.lower(): v for k, v in hd.items()}
    return {'size': int(low.get('content-length') or 0), 'sha256': low.get('x-amz-meta-sha256', '')}


def get(key):
    st, _, body = _request('GET', key, timeout=300)
    return None if st == 404 else body


def delete(key):
    _request('DELETE', key)


def _ctype(name):
    n = name.lower()
    return ('application/pdf' if n.endswith('.pdf') else
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' if n.endswith('.xlsx') else
            'application/json' if n.endswith('.json') else 'application/octet-stream')


def _note_blob(conn, digest, size):
    """Count an evidence document kept in the bucket (for the usage meter); never stops the save."""
    try:
        conn.execute(TABLE)
        conn.execute('INSERT INTO bm_cloud_files(path,sha256,size_bytes,uploaded_at,deleted_at) VALUES(?,?,?,?,NULL) '
                     'ON CONFLICT(path) DO NOTHING', ('blobs/' + digest, digest, size, datetime.datetime.now(datetime.timezone.utc).isoformat()))
    except Exception:  # noqa: BLE001
        pass


# ── evidence blobs (used to live inside PostgreSQL) ──
def save_blob(conn, digest, blob, now=None, kind='', name=''):
    """Keep one evidence document. With a bucket: in the bucket (the database stays small); if the bucket cannot be
    reached, or there is no bucket: in the database, as before. Never loses the document."""
    now = now or datetime.datetime.now(datetime.timezone.utc).isoformat()
    if kind == 'Invoice' and _onedrive_put(conn, digest, blob, name):   # 1C97: an invoice goes to the company's OneDrive
        return 'onedrive'
    if enabled():
        try:
            have = head('blobs/' + digest)
            if not have or have['size'] != len(blob):
                put('blobs/' + digest, blob)
            _note_blob(conn, digest, len(blob))
            return 'bucket'
        except StoreError as exc:
            _state['lastError'] = str(exc)
    conn.execute('INSERT INTO bm_private_evidence_blobs(sha256,data,size_bytes,created_at) VALUES(?,?,?,?) '
                 'ON CONFLICT(sha256) DO NOTHING', (digest, blob, len(blob), now))
    return 'database'


def load_blob(conn, digest):
    """The evidence document with this SHA-256 — from the database if it is still there, otherwise from the bucket.
    Checked against the hash either way; None if it is nowhere."""
    row = conn.execute('SELECT data FROM bm_private_evidence_blobs WHERE sha256=?', (digest,)).fetchone()
    if row:
        blob = bytes(row[0])
        if _h(blob) == digest:
            return blob
    there = _onedrive_find(conn, digest)               # 1C97
    if there and there['only']:
        blob = _onedrive_get(there, digest)
        if blob is not None:
            return blob
    if enabled():
        try:
            blob = get('blobs/' + digest)
        except StoreError as exc:
            _state['lastError'] = str(exc)
            blob = None
        if blob is not None and _h(blob) == digest:
            return blob
    return _onedrive_get(there, digest) if there and not there['only'] else None


# ── 1C97: invoices in OneDrive (onedrive_store.py). Not set up → every one of these says "no" and nothing changes ──
def _onedrive_put(conn, digest, blob, name=''):
    import onedrive_store as od
    return od.put(conn, digest, bytes(blob), name)


def _onedrive_find(conn, digest):
    import onedrive_store as od
    return od.find(conn, digest) if digest and od.enabled() else None


def _onedrive_get(there, digest):
    import onedrive_store as od
    blob = od.get(there, digest)
    if blob is None:
        _state['lastError'] = od._state['lastError']
    return blob


def _onedrive_shas(root):
    """{sha: True when OneDrive holds the only copy}"""
    import onedrive_store as od
    if not od.enabled():
        return {}
    with _db(root) as c:
        rows = c.execute("SELECT sha256,only_copy FROM bm_onedrive_files WHERE kind='pdf'").fetchall()
    return {r[0]: bool(r[1]) for r in rows}


def _pdf_to_onedrive(rel, blob, sha, root, name=''):
    """A mirrored invoice PDF: in OneDrive, with its line in bm_cloud_files (name → content)."""
    import onedrive_store as od
    if not rel.lower().endswith('.pdf') or rel.split('/')[0] not in od.INVOICE_FOLDERS or not od.enabled():
        return False
    with _db(root) as c:
        ok = od.put(c, sha, blob, name or rel.rsplit('/', 1)[-1])
        if ok:
            c.execute(TABLE)
            c.execute('INSERT INTO bm_cloud_files(path,sha256,size_bytes,uploaded_at,deleted_at) VALUES(?,?,?,?,NULL) '
                      'ON CONFLICT(path) DO UPDATE SET sha256=excluded.sha256,size_bytes=excluded.size_bytes,'
                      'uploaded_at=excluded.uploaded_at,deleted_at=NULL',
                      (rel, sha, len(blob), datetime.datetime.now(datetime.timezone.utc).isoformat()))
        c.commit()
    return ok


def _excel_to_onedrive(rel, blob, sha, root, name=''):
    """A copy of the Land to Land workbook for people; the bucket's copy stays the one BoilerMech reads."""
    import onedrive_store as od
    if not rel.startswith(od.EXCEL_FOLDER + '/') or not rel.endswith('.xlsx') or not od.enabled():
        return
    with _db(root) as c:
        od.put_excel(c, sha, blob, name or rel.rsplit('/', 1)[-1])
        c.commit()


def _mirrored(rel, root):
    """One mirrored file: a PDF from OneDrive when it is only there, everything else from the bucket."""
    there = sha = None
    if rel.lower().endswith('.pdf'):
        sha = bucket_sha(rel, root)
        if sha:
            with _db(root) as c:
                there = _onedrive_find(c, sha)
    if there and there['only']:
        blob = _onedrive_get(there, sha)
        if blob is not None:
            return blob
    blob = get('files/' + rel) if enabled() else None
    return blob if blob is not None or not there or there['only'] else _onedrive_get(there, sha)


def _any_store():
    import onedrive_store as od
    return enabled() or od.enabled()


# ── mirrored folders ──
def hosted():
    return os.environ.get('BM_HOSTED') == '1'


def _ok_path(rel):
    parts = rel.split('/')
    if rel in DATA_FILES:
        return True
    return (parts[0] in FOLDERS and not any(p in SKIP_PARTS or p.startswith('.') for p in parts[1:])
            and not rel.endswith(SKIP_SUFFIX))


def _rel(path, root=ROOT):
    return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()


def _db(root):
    import db_backend
    return db_backend.connect(Path(root) / 'postgresql_connection', timeout=20)


def ensure_table(root=ROOT):
    with _db(root) as c:
        c.execute(TABLE)
        c.commit()


def push(path, root=ROOT, name=''):
    """Send one saved file to the bucket now (called right after the app writes it). Quietly does nothing without
    a bucket; a failure is retried by the 10-minute sync. name: what the file was called when it was uploaded."""
    if not _any_store():
        return False
    try:
        rel = _rel(path, root)
        if not _ok_path(rel) or not Path(path).is_file():
            return False
        if rel in DATA_FILES and placeholder(path):   # 1C58: a placeholder never replaces the company's data file
            return False
        blob = Path(path).read_bytes()
        sha = _h(blob)
        if _pdf_to_onedrive(rel, blob, sha, root, name):   # 1C97
            _state['uploaded'] += 1
            return True
        if not enabled():
            return False
        with _lock:
            put('files/' + rel, blob, _ctype(rel))
            with _db(root) as c:
                c.execute(TABLE)
                c.execute('INSERT INTO bm_cloud_files(path,sha256,size_bytes,uploaded_at,deleted_at) VALUES(?,?,?,?,NULL) '
                          'ON CONFLICT(path) DO UPDATE SET sha256=excluded.sha256,size_bytes=excluded.size_bytes,'
                          'uploaded_at=excluded.uploaded_at,deleted_at=NULL',
                          (rel, sha, len(blob), datetime.datetime.now(datetime.timezone.utc).isoformat()))
                c.commit()
        _state['uploaded'] += 1
        _excel_to_onedrive(rel, blob, sha, root, name)     # 1C97
        return True
    except (StoreError, OSError, ValueError) as exc:
        _state['lastError'] = str(exc)
        _state['pushFailed'] = True              # the next background pass sends it again
        return False


def ensure_local(path, root=ROOT):
    """The app is about to read a file: if this PC does not have it (new PC / cloud server), fetch it now."""
    p = Path(path)
    if p.is_file() or not _any_store():
        return p.is_file()
    try:
        rel = _rel(p, root)
        if not _ok_path(rel):
            return False
        blob = _mirrored(rel, root)
        if blob is None:
            return False
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + '.part')
        tmp.write_bytes(blob)
        tmp.replace(p)
        _state['downloaded'] += 1
        return True
    except (StoreError, OSError, ValueError) as exc:
        _state['lastError'] = str(exc)
        return False


_FRESH = set()


def bucket_sha(rel, root=ROOT):
    """The fingerprint of the bucket's copy of a mirrored file ('' when unknown) — one small database read."""
    if not _any_store():
        return ''
    try:
        with _db(root) as c:
            c.execute(TABLE)
            row = c.execute('SELECT sha256 FROM bm_cloud_files WHERE path=? AND deleted_at IS NULL', (rel,)).fetchone()
            c.commit()
        return str(row[0]) if row else ''
    except Exception:  # noqa: BLE001
        return ''


def ensure_data(path, root=ROOT):
    """1C46 · A data file the cloud server does not download at start (LAZY_DATA). The public repository holds only a
    small placeholder of each data file, so "the file is there" is not enough on a cloud server: the bucket's copy is
    fetched when this instance's copy is not the bucket's (checked once per instance). On a PC the file is the
    original and is used as it is."""
    p = Path(path)
    if not enabled():
        return p.is_file()
    try:
        rel = _rel(p, root)
    except ValueError:
        return p.is_file()
    if rel not in DATA_FILES:
        return ensure_local(p, root)
    if rel in _FRESH or (p.is_file() and not hosted() and not placeholder(p)):
        return p.is_file()
    want = bucket_sha(rel, root)
    if not want:
        return p.is_file()
    try:
        if p.is_file() and _h(p.read_bytes()) == want:
            _FRESH.add(rel)
            return True
        blob = get('files/' + rel)
        if blob is None or _h(blob) != want:
            _state['lastError'] = rel + ': missing or damaged in the bucket'
            return p.is_file()
        if len(blob) <= 4096 and p.is_file() and not placeholder(p) and _is_placeholder_blob(blob):
            _state['lastError'] = rel + ': the bucket holds only a placeholder — the copy here is kept'
            return True
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + '.part')
        tmp.write_bytes(blob)
        tmp.replace(p)
        _state['downloaded'] += 1
        _FRESH.add(rel)
        return True
    except (StoreError, OSError, ValueError) as exc:
        _state['lastError'] = str(exc)
        return p.is_file()


def push_later(path, root=ROOT, name=''):
    if _any_store() and os.environ.get('BM_HOSTED') == '1':
        return push(path, root, name)   # Vercel / cloud: the server may stop right after the answer, so send the file first
    if _any_store():
        threading.Thread(target=push, args=(path, root, name), daemon=True, name='bm-cloud-push').start()


def remove(path, root=ROOT):
    """The app deleted a file on purpose: delete it in the bucket too, so it is not downloaded again."""
    if not enabled():
        return
    try:
        rel = _rel(path, root)
        if not _ok_path(rel):
            return
        delete('files/' + rel)
        with _db(root) as c:
            c.execute(TABLE)
            c.execute('UPDATE bm_cloud_files SET deleted_at=? WHERE path=?',
                      (datetime.datetime.now(datetime.timezone.utc).isoformat(), rel))
            c.commit()
    except (StoreError, OSError, ValueError) as exc:
        _state['lastError'] = str(exc)


def _local_files(root):
    out = {}
    for folder in FOLDERS:
        base = Path(root) / folder
        if not base.is_dir():
            continue
        for p in base.rglob('*'):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                if _ok_path(rel):
                    out[rel] = p
    if not hosted():                       # the cloud server has only empty placeholders: it never sends them
        for name in DATA_FILES:
            p = Path(root) / name
            if p.is_file() and not placeholder(p):   # 1C57c: nor does a PC folder made from a code-only copy
                out[name] = p
    return out


def sync(root=ROOT, only=None):
    """Download what this PC is missing, then send what the bucket is missing. Safe to run any time.
    only: a test on the relative path — just those files (the quick first pass of a cloud server)."""
    if not enabled():
        return {'enabled': False}
    with _lock:
        _state['running'] = True
        up = down = 0
        failed = []
        try:
            local = _local_files(root)
            # 1C36: on the cloud server the regular pass only sends what this instance saved (no download of the
            # whole bucket into every new instance, and only the rows of its own files are read from the database)
            upload_only = hosted() and only is None
            with _db(root) as c:
                c.execute(TABLE)
                if upload_only:
                    names = sorted(local)
                    rows = {}
                    for i in range(0, len(names), 500):
                        part = names[i:i + 500]
                        rows.update({r[0]: (r[1], int(r[2])) for r in c.execute(
                            'SELECT path,sha256,size_bytes FROM bm_cloud_files WHERE deleted_at IS NULL AND path IN (%s)' % ','.join('?' * len(part)),
                            tuple(part)).fetchall()})
                else:
                    rows = {r[0]: (r[1], int(r[2])) for r in c.execute(
                        'SELECT path,sha256,size_bytes FROM bm_cloud_files WHERE deleted_at IS NULL').fetchall()}
                c.commit()
            drive = {} if only else _onedrive_shas(root)   # 1C97
            for rel, (sha, size) in rows.items():          # 1) the cache: bring back what is missing here
                if drive.get(sha) and rel.lower().endswith('.pdf'):
                    continue                               # 1C97: only in OneDrive — fetched when it is opened
                if upload_only or rel in local or not _ok_path(rel) or (only and not only(rel)):
                    continue
                if rel in DATA_FILES and (Path(root) / rel).is_file():   # cloud server: placeholder or already fresh?
                    try:
                        if _h((Path(root) / rel).read_bytes()) == sha:
                            continue
                    except OSError:
                        pass
                try:
                    blob = get('files/' + rel)
                except StoreError as exc:
                    failed.append(f'{rel}: {exc}')
                    continue
                if blob is None or _h(blob) != sha:
                    failed.append(f'{rel}: missing or damaged in the bucket')
                    continue
                dest = Path(root) / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp = dest.with_name(dest.name + '.part')
                tmp.write_bytes(blob)
                tmp.replace(dest)
                down += 1
            for rel, p in local.items():                    # 2) the bucket: send what it does not have
                if only and not only(rel):
                    continue
                try:
                    size = p.stat().st_size
                    known = rows.get(rel)
                    if known and known[1] == size:
                        continue
                    blob = p.read_bytes()
                    sha = _h(blob)
                    if known and known[0] == sha:
                        continue
                    if _pdf_to_onedrive(rel, blob, sha, root):   # 1C97
                        up += 1
                        continue
                    put('files/' + rel, blob, _ctype(rel))
                    with _db(root) as c:
                        c.execute('INSERT INTO bm_cloud_files(path,sha256,size_bytes,uploaded_at,deleted_at) VALUES(?,?,?,?,NULL) '
                                  'ON CONFLICT(path) DO UPDATE SET sha256=excluded.sha256,size_bytes=excluded.size_bytes,'
                                  'uploaded_at=excluded.uploaded_at,deleted_at=NULL',
                                  (rel, sha, len(blob), datetime.datetime.now(datetime.timezone.utc).isoformat()))
                        c.commit()
                    up += 1
                except (StoreError, OSError) as exc:
                    failed.append(f'{rel}: {exc}')
            _state['uploaded'] += up
            _state['downloaded'] += down
            _state['lastSync'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            _state['lastError'] = failed[0] if failed else ''
            return {'enabled': True, 'uploaded': up, 'downloaded': down, 'failed': failed[:20]}
        finally:
            _state['running'] = False


def copy_db_blobs(root=ROOT, limit=None):
    """Copy every evidence document still inside the database to the bucket (database rows are kept)."""
    if not enabled():
        raise StoreError('Cloud storage is not set up')
    copied = already = 0
    failed = []
    with _db(root) as c:
        shas = [r[0] for r in c.execute('SELECT sha256 FROM bm_private_evidence_blobs ORDER BY sha256').fetchall()]
    for sha in shas[:limit] if limit else shas:
        with _db(root) as c:
            row = c.execute('SELECT data FROM bm_private_evidence_blobs WHERE sha256=?', (sha,)).fetchone()
        if not row:
            continue
        blob = bytes(row[0])
        try:
            have = head('blobs/' + sha)
            if have and have['size'] == len(blob):
                already += 1
            else:
                put('blobs/' + sha, blob)
                copied += 1
            with _db(root) as c:
                _note_blob(c, sha, len(blob))
                c.commit()
        except StoreError as exc:
            failed.append(f'{sha[:12]}: {exc}')
    return {'copied': copied, 'already': already, 'failed': failed}


def free_database_space(root=ROOT):
    """Remove evidence documents from the database ONLY after the bucket's copy was downloaded and its SHA-256
    matched. Anything not proven safe stays in the database."""
    if not enabled():
        raise StoreError('Cloud storage is not set up')
    removed = kept = 0
    freed = 0
    with _db(root) as c:
        shas = [(r[0], int(r[1])) for r in c.execute('SELECT sha256,size_bytes FROM bm_private_evidence_blobs').fetchall()]
    for sha, size in shas:
        try:
            blob = get('blobs/' + sha)
            if blob is None or _h(blob) != sha:
                with _db(root) as c:
                    row = c.execute('SELECT data FROM bm_private_evidence_blobs WHERE sha256=?', (sha,)).fetchone()
                if not row:
                    continue
                put('blobs/' + sha, bytes(row[0]))
                blob = get('blobs/' + sha)
            if blob is None or _h(blob) != sha:
                kept += 1
                continue
        except StoreError:
            kept += 1
            continue
        with _db(root) as c:
            _note_blob(c, sha, size)
            c.execute('DELETE FROM bm_private_evidence_blobs WHERE sha256=?', (sha,))
            c.commit()
        removed += 1
        freed += size
    return {'removed': removed, 'kept': kept, 'freedBytes': freed}


def status(root=ROOT):
    c = config()
    prov = provider() if c['endpoint'] else ''
    out = {'enabled': enabled(), 'provider': prov, 'bucket': c['bucket'], 'freeQuotaBytes': FREE_QUOTA.get(prov),
           'maxFileBytes': MAX_FILE.get(prov),
           'lastSync': _state['lastSync'], 'lastError': _state['lastError'], 'running': _state['running'],
           'folders': list(FOLDERS)}
    local = _local_files(root)
    out['localFiles'] = len(local)
    out['localBytes'] = sum(p.stat().st_size for p in local.values())
    try:
        with _db(root) as cx:
            cx.execute(TABLE)
            r = cx.execute('SELECT COUNT(*),COALESCE(SUM(size_bytes),0) FROM bm_cloud_files WHERE deleted_at IS NULL').fetchone()
            out['cloudFiles'], out['cloudBytes'] = int(r[0]), int(r[1])
            r = cx.execute('SELECT COUNT(*),COALESCE(SUM(size_bytes),0) FROM bm_private_evidence_blobs').fetchone()
            out['dbBlobs'], out['dbBlobBytes'] = int(r[0]), int(r[1])
            try:
                out['databaseBytes'] = int(cx.execute('SELECT pg_database_size(current_database())').fetchone()[0])
            except Exception:
                out['databaseBytes'] = None
            cx.commit()
    except Exception as exc:  # noqa: BLE001 — a status page must not fail
        out['error'] = str(exc)[:200]
    try:
        with _db(root) as cx:
            cx.execute(TABLE)
            # what the bucket holds: mirrored files + evidence documents moved out of the database
            out['blobBytes'] = int(cx.execute('SELECT COALESCE(SUM(size_bytes),0) FROM bm_cloud_files WHERE path LIKE ? AND deleted_at IS NULL',
                                              ('blobs/%',)).fetchone()[0])
    except Exception:  # noqa: BLE001
        pass
    used = out.get('cloudBytes') or 0
    out['usedBytes'] = used
    q = out.get('freeQuotaBytes')
    out['usedShare'] = round(used / q, 6) if q else None
    out['warn'] = bool(q and used >= 0.8 * q)
    out['missingHere'] = 0
    if out['enabled']:
        try:
            with _db(root) as cx:
                out['missingHere'] = sum(1 for (rel,) in cx.execute('SELECT path FROM bm_cloud_files WHERE deleted_at IS NULL').fetchall()
                                         if _ok_path(rel) and rel not in local)
        except Exception:  # noqa: BLE001
            pass
    return out


# ── V1C23: weekly copy of the whole database in the bucket (the free Supabase plan has no backups) ──
BACKUP_DAYS = 7
BACKUP_KEEP = 8
BACKUP_SKIP = ('bm_private_evidence_blobs',)
# 1C56: the weekly copy read every table whole (Supabase egress, about the size of the database each time): files
# (scanned PDFs and their pages — kept in the bucket or made again), caches, logs and the old app_state copies are left
# out; a table with a file column (BYTEA) is never copied either
BACKUP_SKIP_MORE = ('state_backups', 'bm_scan_sources', 'bm_scan_source_pages', 'bm_scan_page_results', 'bm_upload_parts',
                    'bm_snapshots', 'bm_ocr_cache', 'bm_place_cache', 'bm_quote_template_summaries', 'bm_sessions',
                    'bm_egress_stats', 'bm_heartbeat', 'bm_password_resets', 'bm_backup_claims')


def _tables(c):
    try:
        rows = c.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public' ORDER BY tablename").fetchall()
    except Exception:  # noqa: BLE001 — the test database
        c.rollback() if hasattr(c, 'rollback') else None
        rows = c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    # evidence PDFs are kept as files in the bucket already — a weekly copy of them would only fill it up
    files = set()
    try:
        files = {r[0] for r in c.execute("SELECT DISTINCT table_name FROM information_schema.columns "
                                         "WHERE table_schema='public' AND data_type='bytea'").fetchall()}
    except Exception:  # noqa: BLE001 — the test database
        c.rollback() if hasattr(c, 'rollback') else None
    return [r[0] for r in rows if str(r[0]).replace('_', '').isalnum() and r[0] not in BACKUP_SKIP
            and r[0] not in BACKUP_SKIP_MORE and r[0] not in files]


def claim_backup(root=ROOT, day=None):
    """1C56 · One attempt per day, by one server only: several cloud instances (and a copy that never finished) each
    started the whole weekly copy again."""
    day = day or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
    with _db(root) as c:
        c.execute('CREATE TABLE IF NOT EXISTS bm_backup_claims (day TEXT PRIMARY KEY, at TEXT NOT NULL)')
        r = c.execute('INSERT INTO bm_backup_claims(day,at) VALUES(?,?) ON CONFLICT(day) DO NOTHING RETURNING day',
                      (day, datetime.datetime.now(datetime.timezone.utc).isoformat())).fetchone()
        c.commit()
    return bool(r)


def weekly_backup(root=ROOT):
    """The weekly copy when it is due and nobody tried today. On the cloud host only the daily scheduled call runs it."""
    if not enabled() or not backup_due(root) or not claim_backup(root):
        return None
    try:
        import db_backend
        db_backend.meter_set('BG weekly database copy')
    except Exception:  # noqa: BLE001
        pass
    return backup_database(root)


def _plain(v):
    if isinstance(v, (bytes, bytearray, memoryview)):
        import base64
        return {'$b64': base64.b64encode(bytes(v)).decode()}
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return str(v)


def backup_database(root=ROOT, today=None):
    """Every table as gzip JSON lines under backups/<date>/, plus a manifest; keeps the last BACKUP_KEEP copies."""
    import gzip
    if not enabled():
        return None
    day = today or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
    prefix = f'backups/{day}/'
    manifest = {'date': day, 'createdAt': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'tables': {}}
    with _db(root) as c:
        c.row_factory = object()
        for t in _tables(c):
            cur = c.execute(f'SELECT * FROM "{t}"')
            rows = cur.fetchall()
            lines = [json.dumps({k: _plain(r[i]) for i, k in enumerate(r.keys())}, ensure_ascii=False) if hasattr(r, 'keys')
                     else json.dumps([_plain(x) for x in r], ensure_ascii=False) for r in rows]
            blob = gzip.compress(('\n'.join(lines)).encode('utf-8'))
            put(prefix + t + '.jsonl.gz', blob, 'application/gzip')
            manifest['tables'][t] = {'rows': len(rows), 'bytes': len(blob), 'sha256': _h(blob)}
    body = json.dumps(manifest, indent=1).encode()
    put(prefix + 'manifest.json', body, 'application/json')
    total = sum(x['bytes'] for x in manifest['tables'].values()) + len(body)
    with _db(root) as c:
        c.execute(TABLE)
        c.execute('INSERT INTO bm_cloud_files(path,sha256,size_bytes,uploaded_at,deleted_at) VALUES(?,?,?,?,NULL) '
                  'ON CONFLICT(path) DO UPDATE SET sha256=excluded.sha256,size_bytes=excluded.size_bytes,uploaded_at=excluded.uploaded_at,deleted_at=NULL',
                  (prefix + 'manifest.json', json.dumps(sorted(manifest['tables'])), total, manifest['createdAt']))
        c.commit()
        old = [r[0] for r in c.execute("SELECT path FROM bm_cloud_files WHERE path LIKE 'backups/%/manifest.json' AND deleted_at IS NULL "
                                       "ORDER BY path DESC").fetchall()][BACKUP_KEEP:]
    for path in old:                                   # keep the newest copies only
        with _db(root) as c:
            names = json.loads(c.execute('SELECT sha256 FROM bm_cloud_files WHERE path=?', (path,)).fetchone()[0] or '[]')
        base = path[:-len('manifest.json')]
        try:
            for t in names:
                delete(base + t + '.jsonl.gz')
            delete(path)
        except StoreError as exc:
            _state['lastError'] = str(exc)
            continue
        with _db(root) as c:
            c.execute('UPDATE bm_cloud_files SET deleted_at=? WHERE path=?', (datetime.datetime.now(datetime.timezone.utc).isoformat(), path))
            c.commit()
    _state['lastBackup'] = day
    return {'date': day, 'tables': len(manifest['tables']), 'bytes': total, 'removedOld': len(old)}


def backup_due(root=ROOT, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    with _db(root) as c:
        c.execute(TABLE)
        r = c.execute("SELECT MAX(path) FROM bm_cloud_files WHERE path LIKE 'backups/%/manifest.json' AND deleted_at IS NULL").fetchone()
        c.commit()
    if not r or not r[0]:
        return True
    last = datetime.datetime.strptime(r[0].split('/')[1], '%Y-%m-%d').replace(tzinfo=datetime.timezone.utc)
    return (now - last).days >= BACKUP_DAYS


def start_background(root=ROOT):
    """At start: bring the cache back and send new files; then every 10 minutes."""
    if not enabled():
        return False

    def loop():
        time.sleep(5 if hosted() else 60)
        first = True
        while True:
            # 1C36: on the cloud server every file is sent the moment it is saved; the regular pass only runs again
            # when a send failed (an idle instance does no work — Vercel bills its CPU and keeps it alive)
            if not hosted() or first or _state.get('pushFailed'):
                try:
                    _state['pushFailed'] = False
                    sync(root)
                except Exception as exc:  # noqa: BLE001 — keep the loop alive
                    _state['lastError'] = str(exc)[:300]
            first = False
            try:
                if not hosted():          # 1C56: on the cloud host the daily scheduled call does it (/api/keepalive)
                    weekly_backup(root)
            except Exception as exc:  # noqa: BLE001
                _state['lastError'] = 'Weekly database copy: ' + str(exc)[:300]
            time.sleep(SYNC_MINUTES * 60 * (6 if hosted() else 1))
    threading.Thread(target=loop, daemon=True, name='bm-cloud-sync').start()
    return True


def hydrate_now(root=ROOT):
    """Before the server answers: download missing files so the first page already has them (new PC / server)."""
    if not enabled():
        return None
    try:
        if hosted():
            # 1C36 cloud server (Vercel starts new instances all the time and pays for every second a request waits):
            # only the data files and the current Excel workbooks now — old workbook versions, PDFs and quotation
            # originals are fetched the moment they are opened (ensure_local), never all at once
            # 1C42: and not the big ones either — the Land to Land workbook (about 10 MB) and the two quotation import
            # payloads (about 3 MB) were downloaded by every new instance (storage egress, and a slower first answer);
            # they are fetched when used (ensure_local)
            return sync(root, only=lambda rel: (rel in DATA_FILES and rel not in LAZY_DATA) or rel == 'excel_source_library/versions/manifest.json')
        # 1C57: a PC too — a new folder (a new version unzipped) waited for every PDF and workbook in the bucket before
        # the server answered (minutes, "stuck after Database ready"). Now only the data files first; the rest comes
        # in the background a minute later (start_background), and any file opened before that is fetched at once.
        return sync(root, only=lambda rel: rel in DATA_FILES or rel == 'excel_source_library/versions/manifest.json')
    except Exception as exc:  # noqa: BLE001
        _state['lastError'] = str(exc)[:300]
        return None


if __name__ == '__main__':
    print(json.dumps(status(), indent=2, default=str))
