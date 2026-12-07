"""1C58 tests: the app on Vercel's Python runtime (index.py hands each request to the same server; paused between
requests instead of a container kept alive 5 minutes per request), and the compressed copies of big lists kept in the
file bucket (R2, free to read) instead of Supabase. Synthetic data only; the test database is the local stand-in."""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
TOP = HERE.parent
sys.path[:0] = [str(HERE / 'backend'), str(HERE)]
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


vj = json.loads((TOP / 'docs' / 'vercel.python.json').read_text())
check('the Python-runtime set-up (docs/vercel.python.json → vercel.json to switch): Flask preset, index.py, up to 300 s, Tokyo, same daily call',
      vj.get('framework') == 'flask' and vj['functions']['index.py']['maxDuration'] == 300 and vj.get('regions') == ['hnd1']
      and vj.get('crons') == json.loads((TOP / 'vercel.json').read_text()).get('crons'))
pp = (TOP / 'pyproject.toml').read_text()
check('pyproject: entry index:app and the same libraries as the PC version', 'entrypoint = "index:app"' in pp and all(x in pp for x in ('PyMuPDF', 'psycopg[binary]', 'openpyxl', 'Flask')))
src = (TOP / 'index.py').read_text()
check('index.py: no secrets, settings only from the environment', 'sk-ant' not in src and 'postgresql://' not in src)
srv = (HERE / 'server.py').read_text()
check('server: one start-up for the PC and the serverless host', 'def bm_startup(serverless=False' in srv and 'bm_startup(False,_t0)' in srv and 'if not serverless:cloud_store.start_background(ROOT)' in srv)

sys.path.insert(0, str(TOP))
run = tempfile.mkdtemp()
os.environ['BM_RUN_DIR'] = os.path.join(run, 'app')
import index  # noqa: E402

env = {'REQUEST_METHOD': 'POST', 'PATH_INFO': '/api/x', 'QUERY_STRING': 'a=1', 'CONTENT_LENGTH': '3', 'CONTENT_TYPE': 'application/json',
       'HTTP_COOKIE': 'bm_session=abc', 'HTTP_X_BM_CSRF': 'tok', 'wsgi.input': io.BytesIO(b'{} ')}
raw = index._request_bytes(env)
check('request: method, path with query, headers and body as the server reads them',
      raw.startswith(b'POST /api/x?a=1 HTTP/1.1\r\n') and b'Cookie: bm_session=abc' in raw and b'X-Bm-Csrf: tok' in raw and raw.endswith(b'\r\n\r\n{} ') and b'Content-Length: 3' in raw, raw)
st, hd, body = index._split_response(b'HTTP/1.0 201 Created\r\nServer: x\r\nSet-Cookie: a=1\r\nSet-Cookie: b=2\r\nContent-Type: text/plain\r\n\r\nhello')
check('answer: status, every Set-Cookie kept, hop headers dropped', st == '201 Created' and [v for k, v in hd if k == 'Set-Cookie'] == ['a=1', 'b=2'] and not any(k == 'Server' for k, _ in hd) and body == b'hello', (st, hd))


def call(path, method='GET', body=b'', headers=None):
    e = {'REQUEST_METHOD': method, 'PATH_INFO': path, 'QUERY_STRING': '', 'CONTENT_LENGTH': str(len(body)),
         'wsgi.input': io.BytesIO(body), 'REMOTE_ADDR': '203.0.113.7'}
    for k, v in (headers or {}).items():
        e['HTTP_' + k.upper().replace('-', '_')] = v
    out = {}
    def start(status, hdrs):
        out['status'], out['headers'] = status, hdrs
    data = b''.join(index.app(e, start))
    return out['status'], dict(out['headers']), data


if os.environ.get('BM_V157A_DB_TESTS') == '1':
    st, hd, data = call('/api/health')
    check('a request through the adapter is answered by the real server (start-up once)', st.startswith('200') and os.path.isfile(os.path.join(run, 'app', 'server.py')), (st, data[:200]))
    check('the program runs from a writable copy, without tests or .env files', not os.path.exists(os.path.join(run, 'app', 'tests')) and not any(n.startswith('.env') and not n.endswith('.example') for n in os.listdir(os.path.join(run, 'app'))))
    st, hd, data = call('/login.html')
    check('pages: the login page', st.startswith('200') and b'<html' in data.lower()[:2000], st)
    st, hd, data = call('/index.html')
    check('pages: signed-out visitors are sent to the login page', st.startswith(('302', '401', '303')), st)
    check('the page-reading workers find the same modules', os.environ.get('PYTHONPATH', '').split(os.pathsep)[0].startswith(run))

# ------------------------------------------------------------------ compressed copies in the bucket (R2)
import snapshots  # noqa: E402
store = {}


class FakeBucket:
    @staticmethod
    def enabled():
        return True
    @staticmethod
    def get(key):
        return store.get(key)
    @staticmethod
    def put(key, blob, ctype=''):
        store[key] = blob
        return True


real = sys.modules.get('cloud_store')
sys.modules['cloud_store'] = FakeBucket
os.environ['BM_SERVERLESS'] = '1'
try:
    check('a copy is written to the bucket (at once on a serverless host)', snapshots._store('ledger-x', 'v1', [1, 2, 3]) is None and len(store) == 1 and list(store)[0].startswith('cache/snapshots/'))
    check('… and read back with its version', snapshots._bucket_get('ledger-x') == ('v1', [1, 2, 3]))
    check('an unknown key is not in the bucket', snapshots._bucket_get('nothing') is None)

    class Conn:
        """Fingerprint query → 'v1'; any other query would be a Supabase read."""
        def __init__(self):
            self.reads = []
        def execute(self, sql, params=()):
            self.reads.append(sql)
            class R:
                def fetchone(_s):
                    return ('v1',) if sql.startswith('SELECT md5') else None
            return R()
    snapshots._MEM.clear()
    orig = snapshots.enabled
    snapshots.enabled = lambda: True
    c = Conn()
    built = []
    got = snapshots.cached(c, 'ledger-x', 'SELECT md5(x)', (), lambda cc: built.append(1) or ['rebuilt'])
    check('a new server takes the copy from the bucket: only the fingerprint is read from Supabase', got == [1, 2, 3] and not built and c.reads == ['SELECT md5(x)'], c.reads)
    snapshots._MEM.clear()
    c2 = Conn()
    got = snapshots.cached(c2, 'ledger-y', 'SELECT md5(y)', (), lambda cc: ['fresh'])
    check('no copy yet: the data is read once and its copy goes to the bucket', got == ['fresh'] and snapshots._bucket_get('ledger-y') == ('v1', ['fresh']))
    snapshots.save_loose('payloads:quotation_documents', {'1': ['t', 3, 'abc']})
    check('loose copies (the quotation / review payloads) live in the bucket too', snapshots.load_loose(Conn(), 'payloads:quotation_documents') == {'1': ['t', 3, 'abc']})
    snapshots.enabled = orig
finally:
    if real is not None:
        sys.modules['cloud_store'] = real
    else:
        sys.modules.pop('cloud_store', None)
    os.environ.pop('BM_SERVERLESS', None)

# ------------------------------------------------------------------ fee name mapping
import fee_map, fee_names, service_classifier  # noqa: E402
for name, want in (('Billing of landing', 'BILL_OF_LADING'), ('Bill of Landing fee', 'BILL_OF_LADING'), ('BL fee', 'BILL_OF_LADING'),
                   ('B-L FEE', 'BILL_OF_LADING'), ('Delivery oder fee', 'DELIVERY_ORDER'), ('D-O charges', 'DELIVERY_ORDER'),
                   ('Documantation fee', 'DOCUMENTATION'), ('custom clearance', 'CUSTOMS_CLEARANCE'), ('Fumigaton', 'FUMIGATION'),
                   ('haulliage charges', 'TRANSPORT'), ('storge', 'STORAGE'), ('Port to Port', 'OCEAN_FREIGHT'),
                   ('Land to Land (EXAMPLE TOWN)', 'TRANSPORT'), ('Factory to Port / Jetty', 'TRANSPORT'), ('ALL IN (lump sum)', 'ALL_IN'),
                   ('FOB PORT KLANG', 'FOB_PACKAGE'), ('Additional cost for outskit', 'REMOTE_AREA'), ('FCZ FEE', 'FREE_ZONE'),
                   ('BREAKBULK FEE', 'BREAKBULK'), ('Other charges', 'OTHER'), ('Telex release', 'TELEX'), ('THC', 'THC')):
    check('mapping: %s → %s' % (name, want), fee_map.classify(name).primary == want, fee_map.classify(name).types)
check('every standard fee has a name; the new ones have Service Codes', all(fee_map.LABEL[k] for k in fee_map.LABEL)
      and all(k in service_classifier.TYPE_CODE for k in ('REMOTE_AREA', 'TOLL', 'AIRPORT', 'FREE_ZONE', 'BREAKBULK', 'FOB_PACKAGE')))
check('service code: "Billing of landing" is an export document fee', service_classifier.classify('Billing of landing')[0] == '04A')
fee_map.set_custom([('EXAMPLE SPECIAL LEVY', 'PORT_CHARGES')])
check('a name a person mapped wins over the rules', fee_map.classify('Example special levy 20GP').primary == 'PORT_CHARGES')
check('… and only as whole words', fee_map.classify('EXAMPLE SPECIAL LEVYING').primary != 'PORT_CHARGES')
fee_map.set_custom([])
check('a mapping removed is forgotten at once', fee_map.classify('Example special levy').primary != 'PORT_CHARGES')
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import fee_aliases
    fee_aliases.save('Example special levy', 'PORT_CHARGES', 'Tester')
    m = fee_aliases.mapping(['Example special levy', 'Billing of landing', 'Something unheard of'])
    check('stored mapping: how each name is known', m['Example special levy']['how'] == 'custom' and m['Billing of landing']['how'] == 'rule'
          and m['Something unheard of']['how'] == 'other' and m['Something unheard of']['type'] == 'OTHER' and m['Example special levy']['label'].startswith('Port charges'), m)
    check('stored mapping listed', any(a['alias'] == 'EXAMPLE SPECIAL LEVY' and a['by'] == 'Tester' for a in fee_aliases.listing()))
    try:
        fee_aliases.save('X', 'PORT_CHARGES'); bad = False
    except ValueError:
        bad = True
    check('a one-letter name or an unknown fee is refused', bad)
    fee_aliases.delete('Example special levy')
    check('removed', not any(a['alias'] == 'EXAMPLE SPECIAL LEVY' for a in fee_aliases.listing()))
    # names nothing recognises are sorted automatically by Claude, once, and remembered (a stand-in for the AI service)
    import http.server, threading
    asked = []
    class _H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['content-length'])))
            asked.append(body['model'])
            text = json.dumps({'Example qwerty levy': 'PORT_CHARGES', 'Example zxcv thing': 'NOT_A_TYPE'})
            out = json.dumps({'content': [{'type': 'text', 'text': 'Here: ' + text}]}).encode()
            self.send_response(200); self.send_header('content-length', str(len(out))); self.end_headers(); self.wfile.write(out)
    srv_ = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _H)
    threading.Thread(target=srv_.serve_forever, daemon=True).start()
    saved = {k: os.environ.get(k) for k in ('BM_AI_API_URL', 'ANTHROPIC_API_KEY', 'BM_AI_PROVIDER', 'BM_AI_OCR_MODEL')}
    os.environ.update({'BM_AI_API_URL': 'http://127.0.0.1:%d/v1/messages' % srv_.server_address[1], 'ANTHROPIC_API_KEY': 'test-only',
                       'BM_AI_PROVIDER': 'claude', 'BM_AI_OCR_MODEL': 'claude-haiku-5-5'})
    try:
        n = fee_aliases.auto_classify(['Example qwerty levy', 'Example zxcv thing', 'Billing of landing'])
        m = fee_aliases.mapping(['Example qwerty levy', 'Example zxcv thing'])
        check('automatic: an unknown name is sorted by the AI and remembered (only valid fee types kept)',
              n == 2 and m['Example qwerty levy']['type'] == 'PORT_CHARGES' and m['Example qwerty levy']['how'] == 'ai'
              and m['Example zxcv thing']['type'] == 'OTHER' and m['Example zxcv thing']['how'] == 'ai', (n, m))
        check('automatic: the quick model is asked, only for the names the rules do not know', asked == ['claude-haiku-5-5'], asked)
        asked.clear()
        check('automatic: asked once — the next visit uses what was remembered', fee_aliases.auto_classify(['Example qwerty levy', 'Example zxcv thing']) == 0 and asked == [], asked)
    finally:
        srv_.shutdown()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        fee_aliases.delete('Example qwerty levy');fee_aliases.delete('Example zxcv thing')
srv = (HERE / 'server.py').read_text()
check('API: Master List reads and (with edit) changes the mapping', "if url=='/api/fee-mapping':" in srv and "elif url.startswith('/api/fee-mapping'):module='master' if method!='GET' else 'journey'" in srv)
ml = (HERE / 'web' / 'master_list.js').read_text()
check('Master List: Standard Fees and Fee Name Mapping categories', "['standard','Standard Fees','standard']" in ml and "['feemap','Fee Name Mapping','feemap']" in ml and "fetch('/api/fee-mapping'" in ml)

# ------------------------------------------------------------------ the fee ledger never disappears from the pages
sw = (HERE / 'web' / 'sw.js').read_text()
check('service worker: company data is never kept in the browser (and old copies are dropped)', 'bm_company_data' in sw.split('const NEVER')[1].split('\n')[0] and 'NEVER.test(new URL(r.url).pathname)' in sw)
check('server: a placeholder company-data file is replaced by the ledger from the database', '_cs.placeholder(path)' in srv and "'window.BM_RECORDS='+json.dumps(recs" in srv)

# ------------------------------------------------------------------ fee_data_list follows every change (inside the database)
import fee_list_sql  # noqa: E402
sqltext = fee_list_sql.NUM + fee_list_sql.FUNCTION
check('fee_data_list: rebuilt by a function inside PostgreSQL (no placeholders that the driver would rewrite)', '?' not in sqltext and '%' not in sqltext
      and 'CREATE OR REPLACE FUNCTION public.bm_refresh_fee_data_list()' in sqltext and '_copy_of' in sqltext and 'DISTINCT ON (trip)' in sqltext)
fl = (HERE / 'backend' / 'fee_list_live_refresh.py').read_text()
check('every fee change calls it: saves, invoice imports, posting from AI Verification, restores, Excel imports',
      'fee_list_sql.refresh()' in fl.split('def notify_change')[1].split('def ')[0]
      and 'notify_change()' in (HERE / 'backend' / 'invoice_api.py').read_text()
      and 'notify_change()' in (HERE / 'backend' / 'invoice_verification.py').read_text().split('def post_to_journey')[1].split('\ndef ')[0]
      and srv.count('fee_list_live_refresh.notify_change()') >= 3)
check('on the PC test database (no PostgreSQL) nothing happens and nothing fails', fee_list_sql.refresh() is None)

# ------------------------------------------------------------------ OCR on the Python runtime
import subprocess  # noqa: E402
ocr = TOP / 'vercel_ocr'
check('Tesseract comes with the program (own libraries and loader, English + orientation data)',
      all((ocr / x).is_file() for x in ('tesseract', 'bin/tesseract', 'lib/ld-linux-x86-64.so.2', 'lib/libc.so.6', 'lib/libtesseract.so.5', 'tessdata/eng.traineddata', 'tessdata/osd.traineddata')))
if sys.platform.startswith('linux'):
    out = subprocess.run(['/bin/sh', str(ocr / 'tesseract'), '--list-langs'], capture_output=True, text=True, env={}, timeout=60)
    check('… and runs with nothing from the host but /bin/sh', 'eng' in (out.stdout + out.stderr) and 'osd' in (out.stdout + out.stderr), out.stderr[-300:])
saved_cmd = os.environ.pop('TESSERACT_CMD', None)
index._ocr()
check('the serverless entry points TESSERACT_CMD at it', os.environ.get('TESSERACT_CMD', '').endswith('tesseract') and 'bm_ocr' in os.environ['TESSERACT_CMD'] or os.environ.get('TESSERACT_CMD') == str(ocr / 'tesseract'), os.environ.get('TESSERACT_CMD'))
if saved_cmd is None:
    os.environ.pop('TESSERACT_CMD', None)
else:
    os.environ['TESSERACT_CMD'] = saved_cmd
check('the Docker image leaves it out', 'vercel_ocr' in (TOP / '.dockerignore').read_text())

print(f'test_v1c58: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
