"""1C26 — big files on a cloud host (Vercel).

Vercel lets one request or one answer carry at most 4.5 MB. A scanned invoice or an Excel export can be bigger, so on
a cloud host (BM_HOSTED=1, with the storage bucket set up):

* uploads: the page (bm_big_upload.js) asks for a one-time upload reference, sends the file in 3 MB pieces (kept in
  the database), then sends the normal request with an empty body and the header X-BM-Upload-Ref; the server puts
  the pieces together and the endpoint reads the file as if it had come in the request.
* answers: an answer over the limit is gzipped when it is text; if it is still too big (a PDF, an Excel file) it is
  parked in the bucket for a few minutes and the browser is sent there (302 to a signed link).

On a PC (no BM_HOSTED) nothing here runs: requests and answers go exactly as before.
"""
import datetime
import collections
import gzip
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.parse

import cloud_store

LIMIT = 4_000_000            # a little under Vercel's 4.5 MB, headers included
MAX_UPLOAD = 50 * 1024 ** 2  # the per-file limit of the Supabase free plan
TEXT = ('json', 'text/', 'javascript', 'xml', 'svg')
_REF = re.compile(r'^[A-Za-z0-9_-]{20,64}$')
_parked = []
_parked_lock = threading.Lock()
_last_sweep = [0.0]


def active():
    return os.environ.get('BM_HOSTED') == '1' and cloud_store.enabled()


# ── signed links ──
def _presign_s3(method, key, expires=600):
    c = cloud_store.config()
    parts = urllib.parse.urlsplit(c['endpoint'])
    path = parts.path.rstrip('/') + '/' + urllib.parse.quote(c['bucket'], safe='') + '/' + urllib.parse.quote(key, safe='/-_.~')
    now = datetime.datetime.now(datetime.timezone.utc)
    amz = now.strftime('%Y%m%dT%H%M%SZ')
    scope = f'{amz[:8]}/{c["region"]}/s3/aws4_request'
    q = {'X-Amz-Algorithm': 'AWS4-HMAC-SHA256', 'X-Amz-Credential': f'{c["key"]}/{scope}', 'X-Amz-Date': amz,
         'X-Amz-Expires': str(expires), 'X-Amz-SignedHeaders': 'host'}
    query = '&'.join(f'{urllib.parse.quote(k, safe="-_.~")}={urllib.parse.quote(v, safe="-_.~")}' for k, v in sorted(q.items()))
    canonical = '\n'.join([method, path, query, f'host:{parts.netloc}\n', 'host', 'UNSIGNED-PAYLOAD'])
    to_sign = '\n'.join(['AWS4-HMAC-SHA256', amz, scope, cloud_store._h(canonical.encode())])
    k = cloud_store._hmac(cloud_store._hmac(cloud_store._hmac(cloud_store._hmac(('AWS4' + c['secret']).encode(), amz[:8]),
                                                              c['region']), 's3'), 'aws4_request')
    import hmac
    import hashlib
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    return f'{parts.scheme}://{parts.netloc}{path}?{query}&X-Amz-Signature={sig}'


def _sb_obj(key):
    c = cloud_store.config()
    return urllib.parse.quote(c['bucket'], safe='') + '/' + urllib.parse.quote(key, safe='/-_.~')


def _sb_signed(kind, key, body):
    c = cloud_store.config()
    cloud_store._sb_bucket()
    st, _, out = cloud_store._sb('POST', f'object/{kind}/{_sb_obj(key)}', json.dumps(body).encode(),
                                 {'Content-Type': 'application/json'})
    if st >= 300:
        raise cloud_store.StoreError(f'Supabase Storage could not make a signed link ({st}): {out[:200].decode("utf-8", "replace")}')
    data = json.loads(out or b'{}')
    rel = data.get('url') or data.get('signedURL') or data.get('signedUrl') or ''
    if not rel:
        raise cloud_store.StoreError('Supabase Storage gave no signed link')
    return c['endpoint'] + '/storage/v1' + (rel if rel.startswith('/') else '/' + rel)


# ── uploads ──
CHUNK = 3_000_000            # each piece is its own request, well under Vercel's 4.5 MB
PARTS_TABLE = """CREATE TABLE IF NOT EXISTS bm_upload_parts (ref TEXT NOT NULL, idx INTEGER NOT NULL, total INTEGER NOT NULL,
    data BYTEA NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY (ref, idx))"""


def uploads_active():
    """1C26b: big uploads go in pieces on every cloud host — the pieces wait in the database, so no storage bucket
    and no browser-to-bucket (CORS) set-up is needed."""
    return os.environ.get('BM_HOSTED') == '1'


def _db():
    import db_backend
    return db_backend.connect(cloud_store.ROOT / 'postgresql_connection', timeout=20)


def upload_slot(size):
    size = int(size or 0)
    if not 0 < size <= MAX_UPLOAD:
        raise ValueError(f'File must be under {MAX_UPLOAD // 1048576} MB')
    return {'ref': secrets.token_urlsafe(24), 'mode': 'chunks', 'chunk': CHUNK, 'parts': -(-size // CHUNK)}


def put_chunk(ref, index, total, blob):
    if not _REF.match(str(ref or '')):
        raise ValueError('Bad upload reference')
    index, total = int(index), int(total)
    if not 0 < total <= -(-MAX_UPLOAD // CHUNK) or not 0 <= index < total or not 0 < len(blob) <= CHUNK:
        raise ValueError('Bad upload piece')
    now = datetime.datetime.now(datetime.timezone.utc)
    with _db() as c:
        c.execute(PARTS_TABLE)
        c.execute('INSERT INTO bm_upload_parts(ref,idx,total,data,created_at) VALUES(?,?,?,?,?) '
                  'ON CONFLICT(ref,idx) DO UPDATE SET total=excluded.total,data=excluded.data,created_at=excluded.created_at',
                  (ref, index, total, bytes(blob), now.isoformat()))
        if index == 0:                       # tidy: pieces of uploads that never finished (older than an hour)
            c.execute('DELETE FROM bm_upload_parts WHERE created_at<?', ((now - datetime.timedelta(hours=1)).isoformat(),))
    return {'ok': True, 'index': index, 'size': len(blob)}


def take(ref):
    """The file sent in pieces under that reference, put back together (the pieces are then removed)."""
    if not _REF.match(str(ref or '')):
        raise ValueError('Bad upload reference')
    with _db() as c:
        c.execute(PARTS_TABLE)
        rows = c.execute('SELECT idx,total,data FROM bm_upload_parts WHERE ref=? ORDER BY idx', (ref,)).fetchall()
        if not rows or len(rows) != int(rows[0][1]) or [int(r[0]) for r in rows] != list(range(len(rows))):
            raise ValueError('The uploaded file is incomplete — please try again')
        c.execute('DELETE FROM bm_upload_parts WHERE ref=?', (ref,))
    return b''.join(bytes(r[2]) for r in rows)


# ── answers ──
def _sweep():
    """Remove parked answers after 15 minutes."""
    now = time.time()
    with _parked_lock:
        old = [k for k, t in _parked if now - t > 900]
        _parked[:] = [(k, t) for k, t in _parked if now - t <= 900]
    for key in old:
        try:
            cloud_store.delete(key)
        except cloud_store.StoreError:
            pass
    if cloud_store.config()['mode'] == 'supabase' and now - _last_sweep[0] > 3600:   # what other instances left behind
        _last_sweep[0] = now
        try:
            st, _, out = cloud_store._sb('POST', 'object/list/' + urllib.parse.quote(cloud_store.config()['bucket'], safe=''),
                                         json.dumps({'prefix': 'outgoing', 'limit': 1000}).encode(), {'Content-Type': 'application/json'})
            if st == 200:
                cut = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
                for item in json.loads(out or b'[]'):
                    made = str(item.get('created_at') or '')
                    try:
                        when = datetime.datetime.fromisoformat(made.replace('Z', '+00:00'))
                    except ValueError:
                        continue
                    if when < cut and item.get('name'):
                        cloud_store.delete('outgoing/' + item['name'])
        except Exception:  # noqa: BLE001 — tidying never stops an answer
            pass


def park(blob, content_type, filename=''):
    """Put a big answer in the bucket; returns a signed link valid for 10 minutes."""
    key = 'outgoing/' + secrets.token_urlsafe(24)
    cloud_store.put(key, blob, content_type or 'application/octet-stream')
    with _parked_lock:
        _parked.append((key, time.time()))
    threading.Thread(target=_sweep, daemon=True, name='bm-parked-sweep').start()
    if cloud_store.config()['mode'] == 'supabase':
        url = _sb_signed('sign', key, {'expiresIn': 600})
        if filename:
            url += ('&' if '?' in url else '?') + 'download=' + urllib.parse.quote(filename)
        return url
    return _presign_s3('GET', key)


def _filename(disposition):
    m = re.search(r"filename\*=UTF-8''([^;]+)", disposition or '', re.I)
    if m:
        return urllib.parse.unquote(m.group(1))
    m = re.search(r'filename="?([^";]+)"?', disposition or '', re.I)
    return m.group(1) if m else ''


GZIP_FROM = 8192

# 1C53: the same scripts and styles are sent again and again (every new browser, every new build): their gzip is kept
# in memory, so a warm server packs a 2 MB script once instead of on every request (≈ 40 ms of billed CPU each time).
# Keyed by the body's hash (a changed file is a new key); at most MEMO_BYTES of packed bodies, oldest dropped first.
MEMO_FROM = 32 * 1024
MEMO_BYTES = 24 * 1024 * 1024
_MEMO = collections.OrderedDict()
_MEMO_LOCK = threading.Lock()


def _packed(body):
    if len(body) < MEMO_FROM:
        return gzip.compress(body, 6)
    key = hashlib.sha1(body).digest() + len(body).to_bytes(8, 'big')
    with _MEMO_LOCK:
        hit = _MEMO.get(key)
        if hit is not None:
            _MEMO.move_to_end(key)
            return hit
    packed = gzip.compress(body, 6)
    with _MEMO_LOCK:
        _MEMO[key] = packed
        total = sum(len(v) for v in _MEMO.values())
        while _MEMO and total > MEMO_BYTES:
            _, old = _MEMO.popitem(last=False)
            total -= len(old)
    return packed


def shrink(raw, accept_encoding=''):
    """One whole HTTP answer (status line, headers, body) → the same answer, small enough for the host."""
    head, sep, body = raw.partition(b'\r\n\r\n')
    # 1C42: every text answer over 8 KB is gzipped (was: only over 256 KB) — the data lists, scripts and styles the
    # pages load are 4–8 × smaller on the wire, so each request is in flight (billed memory time) for less
    if not sep or len(body) <= GZIP_FROM:
        return raw
    lines = head.decode('latin-1').split('\r\n')
    status, headers = lines[0], [ln for ln in lines[1:] if ln]
    low = {}
    for ln in headers:
        k, _, v = ln.partition(':')
        low[k.strip().lower()] = v.strip()
    ctype = low.get('content-type', '')
    keep = [ln for ln in headers if ln.split(':', 1)[0].strip().lower() not in ('content-length', 'content-encoding', 'vary')]
    if any(t in ctype.lower() for t in TEXT) and 'content-encoding' not in low and 'gzip' in (accept_encoding or '').lower():
        packed = _packed(body)
        if len(packed) <= LIMIT:
            out = [status] + keep + ['Content-Encoding: gzip', 'Vary: Accept-Encoding', f'Content-Length: {len(packed)}']
            return '\r\n'.join(out).encode('latin-1') + b'\r\n\r\n' + packed
    if len(body) <= LIMIT:
        return raw
    code = status.split(' ')[1] if len(status.split(' ')) > 1 else ''
    try:
        if code != '200':
            raise ValueError(f'answer {code} is too large')
        url = park(body, ctype, _filename(low.get('content-disposition', '')))
        keep = [ln for ln in keep if ln.split(':', 1)[0].strip().lower() in ('set-cookie', 'date', 'server')]
        out = [status.split(' ')[0] + ' 302 Found'] + keep + ['Location: ' + url, 'Cache-Control: no-store', 'Content-Length: 0']
        return '\r\n'.join(out).encode('latin-1') + b'\r\n\r\n'
    except Exception as exc:  # noqa: BLE001
        blob = json.dumps({'error': 'This answer is over the 4.5 MB the cloud host allows and could not be moved to '
                                    'the storage bucket: ' + str(exc)[:200]}).encode()
        out = [status.split(' ')[0] + ' 502 Bad Gateway', 'Content-Type: application/json', 'Cache-Control: no-store',
               f'Content-Length: {len(blob)}']
        return '\r\n'.join(out).encode('latin-1') + b'\r\n\r\n' + blob
