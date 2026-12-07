"""1C26 — cloud host (Vercel) checks: big uploads go through the storage bucket, big answers are gzipped or parked
in the bucket, the company data files travel through the bucket, the container files are in place.
Synthetic data only; the bucket is an in-memory stand-in. Run: python RUN_ALL_TESTS.py"""
import gzip, http.client, json, os, pathlib, re, socket, sys, tempfile, threading
from http.server import ThreadingHTTPServer
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '←', info)


HERE = pathlib.Path(__file__).resolve().parent.parent.parent
TOP = HERE.parent
import cloud_store, hosted_transfer

# ── the in-memory bucket ──
bucket = {}
cloud_store.put = lambda key, blob, ctype='application/octet-stream': bucket.__setitem__(key, (bytes(blob), ctype)) or True
cloud_store.get = lambda key: bucket.get(key, (None, ''))[0]
cloud_store.delete = lambda key: bucket.pop(key, None)
cloud_store.config = lambda: {'mode': 's3', 'endpoint': 'https://acc.r2.cloudflarestorage.com', 'bucket': 'bm-files',
                              'key': 'KEYID', 'secret': 'SECRET', 'region': 'auto'}
cloud_store.enabled = lambda: True

os.environ.pop('BM_HOSTED', None)
check('PC: not active without BM_HOSTED', not hosted_transfer.active())
os.environ['BM_HOSTED'] = '1'
check('cloud: active with BM_HOSTED and a bucket', hosted_transfer.active())

# ── signed links ──
slot = hosted_transfer.upload_slot(6_000_000)
check('slot: 3 MB pieces (each under the 4.5 MB of Vercel)', slot['mode'] == 'chunks' and slot['chunk'] <= 3_500_000 and slot['parts'] == 2, slot)
check('signed bucket link still made for big answers (SigV4 query)', 'X-Amz-Signature=' in hosted_transfer._presign_s3('GET', 'outgoing/x'))
check('slot: reference is random and safe', re.match(r'^[A-Za-z0-9_-]{30,}$', slot['ref']), slot['ref'])
for bad in (0, -1, 60 * 1024 ** 2):
    try:
        hosted_transfer.upload_slot(bad); check(f'slot: refuses {bad}', False)
    except ValueError:
        check(f'slot: refuses {bad}', True)
for bad in ('../x', 'a b', '', 'short'):
    try:
        hosted_transfer.take(bad); check(f'take: refuses {bad!r}', False)
    except ValueError:
        check(f'take: refuses {bad!r}', True)

# ── shrink: small answers untouched, text gzipped, big files parked ──
def answer(body, ctype, extra=''):
    return (f'HTTP/1.1 200 OK\r\nContent-Type: {ctype}\r\n{extra}Content-Length: {len(body)}\r\n\r\n').encode() + body

small = answer(b'{"ok":true}', 'application/json')
check('shrink: small answer unchanged', hosted_transfer.shrink(small, 'gzip') == small)
big_json = json.dumps([{'fee': 'Haulage', 'amount': i} for i in range(260000)]).encode()
out = hosted_transfer.shrink(answer(big_json, 'application/json'), 'gzip, deflate')
head, _, body = out.partition(b'\r\n\r\n')
check('shrink: big JSON gzipped', b'Content-Encoding: gzip' in head and gzip.decompress(body) == big_json, head)
check('shrink: gzipped length header right', f'Content-Length: {len(body)}'.encode() in head)
check('shrink: gzipped under the limit', len(body) <= hosted_transfer.LIMIT, len(body))
noenc = hosted_transfer.shrink(answer(big_json[:500000], 'application/json'), '')
check('shrink: no gzip when the browser does not accept it (under limit)', noenc == answer(big_json[:500000], 'application/json'))
pdf = os.urandom(5_500_000)
out = hosted_transfer.shrink(answer(pdf, 'application/pdf', 'Content-Disposition: attachment; filename="INV 7MB.pdf"\r\nSet-Cookie: a=b\r\n'), 'gzip')
head = out.partition(b'\r\n\r\n')[0].decode()
check('shrink: big PDF → 302 to the bucket', head.startswith('HTTP/1.1 302') and 'Location: https://acc.r2.cloudflarestorage.com/bm-files/outgoing/' in head, head[:300])
check('shrink: cookie kept on the redirect', 'Set-Cookie: a=b' in head)
parked = [k for k in bucket if k.startswith('outgoing/')]
check('shrink: PDF parked in the bucket', len(parked) == 1 and bucket[parked[0]][0] == pdf and bucket[parked[0]][1] == 'application/pdf')
err = hosted_transfer.shrink(b'HTTP/1.1 500 Oops\r\nContent-Type: application/pdf\r\n\r\n' + pdf, 'gzip')
check('shrink: a big non-200 answer becomes a clear JSON error', err.startswith(b'HTTP/1.1 502') and b'4.5 MB' in err)

# ── the real server hooks (parse_request / handle_one_request) with a tiny endpoint ──
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
import server


class Echo(server.Handler):
    def do_POST(self):
        n = int(self.headers.get('Content-Length', '0') or 0)
        blob = self.rfile.read(n)
        if self.path.startswith('/api/upload/chunk'):   # same call as server.py's endpoint (without sign-in)
            from urllib.parse import parse_qs, urlsplit
            q = parse_qs(urlsplit(self.path).query)
            return self.respond(200, hosted_transfer.put_chunk(q['ref'][0], q['i'][0], q['n'][0], blob))
        return self.respond(200, {'size': len(blob), 'type': self.headers.get('Content-Type', ''), 'head': blob[:12].decode('latin-1')})

    def do_GET(self):
        return self.respond(200, {'rows': [{'fee': 'THC', 'n': i} for i in range(200000)]})

    def log_message(self, *a):
        pass


httpd = ThreadingHTTPServer(('127.0.0.1', 0), Echo)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]

payload = b'--BOUNDARY\r\n' + os.urandom(7_000_000)   # like a 7 MB invoice
s2 = hosted_transfer.upload_slot(len(payload))
for i in range(s2['parts']):   # the pieces, the way bm_big_upload.js sends them
    part = payload[i * s2['chunk']:(i + 1) * s2['chunk']]
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
    c.request('POST', f"/api/upload/chunk?ref={s2['ref']}&i={i}&n={s2['parts']}", body=part, headers={'Content-Type': 'application/octet-stream'})
    r = c.getresponse(); r.read(); c.close()
    if i == 0:
        check('piece under 4 MB', len(part) <= 3_000_000)
c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
c.request('POST', '/echo', body=b'', headers={'X-BM-Upload-Ref': s2['ref'], 'Content-Type': 'multipart/form-data; boundary=BOUNDARY'})
r = c.getresponse(); got = json.loads(r.read() or b'{}')
check('server: endpoint reads the whole file put together from the pieces', r.status == 200 and got.get('size') == len(payload), (r.status, got))
check('server: content type of the original request kept', 'boundary=BOUNDARY' in got.get('type', ''), got)
try:
    hosted_transfer.take(s2['ref']); check('server: the pieces are removed after use', False)
except ValueError:
    check('server: the pieces are removed after use', True)
hosted_transfer.put_chunk('B' * 32, 0, 2, b'x' * 10)
try:
    hosted_transfer.take('B' * 32); check('an incomplete upload is refused', False)
except ValueError as e:
    check('an incomplete upload is refused', 'incomplete' in str(e), e)
for bad in ((0, 0), (2, 2), (-1, 2)):
    try:
        hosted_transfer.put_chunk('C' * 32, bad[0], bad[1], b'x'); check(f'bad piece {bad} refused', False)
    except ValueError:
        check(f'bad piece {bad} refused', True)
c.close()
c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
c.request('POST', '/echo', body=b'', headers={'X-BM-Upload-Ref': 'A' * 32})
r = c.getresponse(); r.read()
check('server: unknown upload reference → 400', r.status == 400, r.status)
c.close()
c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
c.request('POST', '/echo', body=b'{"a":1}', headers={'Content-Type': 'application/json'})
r = c.getresponse(); got = json.loads(r.read())
check('server: normal small request unchanged', got.get('size') == 7, got)
c.close()
c = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
c.request('GET', '/rows', headers={'Accept-Encoding': 'gzip'})
r = c.getresponse(); raw = r.read()
check('server: big JSON answer comes gzipped', r.getheader('Content-Encoding') == 'gzip' and len(json.loads(gzip.decompress(raw))['rows']) == 200000,
      (r.status, r.getheader('Content-Encoding'), len(raw)))
check('server: gzipped answer under 4 MB', len(raw) <= hosted_transfer.LIMIT, len(raw))
c.close()
os.environ.pop('BM_HOSTED', None)
c = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
c.request('GET', '/rows', headers={'Accept-Encoding': 'gzip'})
r = c.getresponse(); raw = r.read()
check('PC: answers are sent as before (no gzip)', r.getheader('Content-Encoding') is None and len(json.loads(raw)['rows']) == 200000)
c.close()
httpd.shutdown()

# ── company data files through the bucket ──
importlib_root = pathlib.Path(tempfile.mkdtemp())
(importlib_root / 'data').mkdir()
check('data files: listed', 'data/Audited_Fee_Data.json' in cloud_store.DATA_FILES and cloud_store._ok_path('data/Audited_Fee_Data.json'))
check('data files: other root files never mirrored', not cloud_store._ok_path('server.py') and not cloud_store._ok_path('.env.postgres'))
(importlib_root / 'data/Audited_Fee_Data.json').write_text('[{"x":1}]')
(importlib_root / 'server.py').write_text('#')
check('PC: data file is sent', 'data/Audited_Fee_Data.json' in cloud_store._local_files(importlib_root))
os.environ['BM_HOSTED'] = '1'
check('cloud: placeholder data file is never sent', 'data/Audited_Fee_Data.json' not in cloud_store._local_files(importlib_root))
os.environ.pop('BM_HOSTED', None)

# ── container files ──
docker = (TOP / 'Dockerfile').read_text()
check('Dockerfile: Tesseract OCR installed', 'tesseract-ocr' in docker and 'tesseract-ocr-eng' in docker)
check('Dockerfile: cloud settings', all(k in docker for k in ('BM_HOSTED=1', 'BM_HOST=0.0.0.0', 'PORT=80', 'BM_TRUST_PROXY=1', 'BM_SECURE_COOKIES=1')))
check('Dockerfile: no secrets copied', '.env' not in docker.replace('Environment Variables', ''), docker)
ign = (TOP / '.dockerignore').read_text()
check('.dockerignore: .env files kept out', '**/.env*' in ign and 'app/tests' in ign)
vj = json.loads((TOP / 'vercel.json').read_text())
check('vercel.json: container, or (1C58) the Python runtime with index.py', vj.get('framework') == 'container' or (vj.get('framework') == 'flask' and 'index.py' in vj.get('functions', {})), vj)
js = (HERE / 'web/bm_big_upload.js').read_text()
check('bm_big_upload.js: asks for a slot, sends the pieces and the reference', '/api/upload/slot' in js and '/api/upload/chunk' in js and 'X-BM-Upload-Ref' in js)
srv_src = (HERE / 'server.py').read_text()
check('server: piece endpoint signed-in only and size-checked', "if url=='/api/upload/chunk':" in srv_src and 'hosted_transfer.CHUNK' in srv_src
      and srv_src.index("if self._auth_gate('POST',url):return") < srv_src.index("if url=='/api/upload/chunk':"))
for page in ('web/index.html', 'web/invoice_verification.html', 'web/quotation_workbench.html', 'web/admin.html', 'web/quotation_packing_list.html'):
    t = (HERE / page).read_text(encoding='utf-8')
    check(f'{page}: big-upload helper loaded first', 'bm_big_upload.js' in t and t.index('bm_big_upload.js') < t.index('<script', t.index('bm_big_upload.js') + 10))
launcher = (HERE / 'pg_launcher.py').read_text()
check('launcher: runs from environment variables (no .env files on Vercel)', "os.environ.get('BOILERMECH_DATABASE_URL'" in launcher)

# ── 1C26: the transaction pooler (6543) — the session pooler allows only 15 clients for PC + cloud together ──
import db_backend
P = 'postgresql://postgres.abcdefghijklmnopqrst:pw@aws-1-ap-northeast-1.pooler.supabase.com'
check('pooler: 5432 → 6543', db_backend.pooler_dsn(P + ':5432/postgres') == P + ':6543/postgres')
check('pooler: no port → 6543', db_backend.pooler_dsn(P + '/postgres') == P + ':6543/postgres')
check('pooler: 6543 kept', db_backend.pooler_dsn(P + ':6543/postgres') == P + ':6543/postgres')
check('pooler: options kept', db_backend.pooler_dsn(P + ':5432/postgres?sslmode=require').endswith(':6543/postgres?sslmode=require'))
check('direct database address unchanged', db_backend.pooler_dsn('postgresql://postgres:pw@db.abcdefghijklmnopqrst.supabase.co:5432/postgres').endswith(':5432/postgres'))
os.environ['BM_DB_SESSION_MODE'] = '1'
check('BM_DB_SESSION_MODE=1 keeps the session pooler', db_backend.pooler_dsn(P + ':5432/postgres').endswith(':5432/postgres'))
os.environ.pop('BM_DB_SESSION_MODE', None)
check('vercel.json: Tokyo, next to Supabase', vj.get('regions') == ['hnd1'], vj)

# ── Vercel "Root Directory" = app/ works too (own Dockerfile, .dockerignore, vercel.json) ──
d2 = (HERE / 'Dockerfile').read_text()
check('app/Dockerfile: same set-up, paths from app/', 'tesseract-ocr' in d2 and 'COPY requirements.txt' in d2 and 'COPY . ./' in d2 and 'BM_HOSTED=1' in d2 and 'app/' not in d2.split('nothing secret')[1])
check('app/.dockerignore: .env and tests kept out', '**/.env*' in (HERE / '.dockerignore').read_text() and '\ntests\n' in (HERE / '.dockerignore').read_text())
check('app/vercel.json (Root Directory = app/): container, Tokyo, same daily call', json.loads((HERE / 'vercel.json').read_text()).get('framework') == 'container' and json.loads((HERE / 'vercel.json').read_text()).get('crons') == vj.get('crons'))

print(f'{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
