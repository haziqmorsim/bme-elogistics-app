"""1C57 tests: Claude reads every scanned invoice page once (Haiku; Sonnet once for a page Haiku was not sure of;
Tesseract only when Claude is not used or gave no reading; a monthly page limit), scans sent in groups to one server copy, older quotations get
their map places, and no "km · sea" in the quotation list. Synthetic data only; nothing here calls Claude or writes to
a real database."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
WEB = ROOT / 'web'

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


import ai_page_reader as A  # noqa: E402

# ------------------------------------------------------------------ the check against Tesseract
TESS = 'TAX INVOICE  No: PB1234/26  Date 03/09/2026\nHAULAGE EXAMPLE TOWN   1   1,250.00\nDOCUMENTATION   1   85.00\nTOTAL 1,335.00'
doc = {'invoiceRef': 'PB1234/26', 'fees': [{'netRM': 1250.0}, {'netRM': 85.0}]}
check('confirm: invoice number and amounts in both readings → nothing marked', A.confirm(doc, TESS) == 0 and not doc['fees'][0].get('warnings'), doc)
doc = {'invoiceRef': 'PB1234/26', 'fees': [{'netRM': 1520.0}, {'netRM': 85.0}]}
n = A.confirm(doc, TESS)
check('confirm: an amount Tesseract did not see is marked', n == 1 and 'Tesseract' in ' '.join(doc['fees'][0].get('warnings') or []), doc)
doc = {'invoiceRef': 'XQ9999/26', 'fees': [], 'ocrWarnings': None}
check('confirm: an invoice number Tesseract did not see is marked (even with ocrWarnings None)', A.confirm(doc, TESS) == 1 and doc['ocrWarnings'], doc)
check('confirm: no Tesseract reading → every figure unconfirmed', A.confirm({'invoiceRef': 'PB1234/26', 'fees': [{'netRM': 85.0}]}, '') == 2)

# ------------------------------------------------------------------ off switches and the monthly limit
os.environ['BM_AI_PAGE_READ'] = '0'
check('BM_AI_PAGE_READ=0 turns Claude reading off', A.enabled() is False)
os.environ['BM_AI_PAGE_READ'] = '1'
os.environ['BM_AI_OCR_PAGES_MONTH'] = '0'
check('a monthly limit of 0 turns it off', A.enabled() is False)
os.environ['BM_AI_OCR_PAGES_MONTH'] = '2'
check('the limit is read', A._limit() == 2)
check('no picture for Claude when it is off / not set up', A.prepare(object()) is None)
src = (ROOT / 'backend' / 'ai_page_reader.py').read_text(encoding='utf-8')
check('the month\'s pages are counted in the database (shared by every server)', "ON CONFLICT(month) DO UPDATE SET pages=bm_ai_ocr_usage.pages+1 RETURNING pages" in src.replace('\n', ' ').replace("'\n                            '", '').replace("' '", '') or 'RETURNING pages' in src)
check('no counter → no Claude reading (never an unlimited bill)', "except Exception:  # noqa: BLE001 — no counter, no Claude reading" in src)
check('Claude is asked for a faithful transcription, not a summary', 'Transcribe this scanned page exactly as printed' in src and 'never correct, round' in src)
check('the quick model reads the pages unless set otherwise', "_setting('BM_AI_OCR_MODEL') or ai_agent.fast_model() or ai_agent.model()" in src)
check('a page Haiku was not sure of: Sonnet reads it', "_setting('BM_AI_OCR_MODEL2', 'claude-sonnet-5-5')" in src and '_apr.transcribe(png,2)' in (ROOT / 'backend' / 'invoice_scanner.py').read_text(encoding='utf-8'))
os.environ['BM_AI_OCR_MODEL'] = 'claude-haiku-5-5'
os.environ['BM_AI_OCR_MODEL2'] = 'off'
check('BM_AI_OCR_MODEL2=off: no second reading', A.model(2) == '')
os.environ['BM_AI_OCR_MODEL2'] = 'claude-sonnet-5-5'
check('second model', A.model(2) == 'claude-sonnet-5-5' and A.model(1) == 'claude-haiku-5-5')
for k in ('BM_AI_OCR_MODEL', 'BM_AI_OCR_MODEL2'):
    os.environ.pop(k, None)
ROWS = 'HAULAGE EXAMPLE TOWN   1   1,250.00\nDOCUMENTATION FEE   1   85.00'
d = {'fees': [{'description': 'Haulage Example Town', 'netRM': 1250.0}, {'description': 'Documentation fee', 'netRM': 85.0}]}
check('rows: each amount on its own description\'s row', A.rows_confirm(d, ROWS) == 0, d)
d = {'fees': [{'description': 'Haulage Example Town', 'netRM': 85.0}, {'description': 'Documentation fee', 'netRM': 1250.0}]}
check('rows: a description wrapped over two lines still counts', A.rows_confirm({'fees': [{'description': 'Haulage Example Town Second Line', 'netRM': 1250.0}]}, 'HAULAGE EXAMPLE TOWN\nSECOND LINE   1   1,250.00') == 0)
check('rows: amounts swapped between rows are caught', A.rows_confirm(d, ROWS) == 2 and 'same printed row' in d['fees'][0]['warnings'][0], d)
os.environ.pop('BM_AI_OCR_PAGES_MONTH', None)

# ------------------------------------------------------------------ the scanner (1C57c: one reading per page)
sc = (ROOT / 'backend' / 'invoice_scanner.py').read_text(encoding='utf-8')
core = sc.split('def _scan_pdf_core(')[1]
check('scanner: Claude reads first; Tesseract only when Claude gave no reading', core.index('_apr.transcribe(_ai_png,1)') < core.index('import pytesseract') and 'if _ai_text is None:\n     try:\n      import pytesseract' in core)
check('scanner: no Tesseract reading next to a Claude reading any more', '_quick_text' not in sc and '_TPE(max_workers=1).submit' not in sc)
wrap = sc.split('def scan_pdf(')[1].split('def _scan_pdf_core(')[0]
check('wrapper: the pages are never read again afterwards (no second or third pass)', wrap.count('_scan_pdf_core(') == 1 and '_AI_READ.on=False' not in wrap and '_AI_READ.tier=2' not in wrap)
import invoice_scanner as S  # noqa: E402


class FakeAPR:
    """Synthetic stand-in for ai_page_reader inside _ai_settle (no network)."""
    LAST = type('L', (), {'why': ''})()
    def __init__(self, second='claude-sonnet-5-5', text2='SECOND'):
        self.calls = []; self.second = second; self.text2 = text2
    def model(self, tier=1):
        return 'claude-haiku-5-5' if tier == 1 else self.second
    def transcribe(self, png, tier=1):
        self.calls.append(tier); return self.text2
    sure = staticmethod(A.sure)
    rank = staticmethod(A.rank)
    _TOTAL_LINE = A._TOTAL_LINE   # 1C90: _ai_settle reads it too (since 1C85) — the stand-in was missing it


GOODTXT = 'TAX INVOICE No: PB1234/26 Date 03/09/2026\nHAULAGE   1,250.00\nTOTAL 1,250.00'
good = {'invoiceRef': 'PB1234/26', 'invoiceDate': '2026-09-03', 'fees': [{'netRM': 1250.0, 'description': 'Haulage'}]}
real_parse, real_tc = S.parse_page, S.table_check
try:
    S.table_check = lambda p, t, img=None, n=1, more=None: p.__setitem__('tableCheck', {'validated': 'TOTAL 1,250.00' in t and all(f.get('netRM') == 1250.0 for f in p.get('fees') or [])})
    apr = FakeAPR()
    out, text, tier, why = S._ai_settle(None, 1, dict(good), GOODTXT, 'png', apr)
    check('settle: Haiku\'s sure reading is used as it is — no Sonnet, no Tesseract', apr.calls == [] and tier == 1 and why == [] and out['aiModel'] == 'claude-haiku-5-5' and 'Read by Claude (claude-haiku-5-5)' in out['ocrWarnings'][-1], (apr.calls, why, out.get('ocrWarnings')))
    S.parse_page = lambda n, t, m='': dict(good)
    apr = FakeAPR(text2=GOODTXT)
    weak = dict(good, fees=[{'netRM': None, 'description': 'Haulage'}])
    out, text, tier, why = S._ai_settle(None, 1, weak, 'TAX INVOICE No: PB1234/26\nHAULAGE 1,2?0.00\nTOTAL 1,250.00', 'png', apr)
    check('settle: an unsure Haiku page is read once by Sonnet; the better reading is kept', apr.calls == [2] and tier == 2 and why == [] and out['aiModel'] == 'claude-sonnet-5-5', (apr.calls, why))
    S.parse_page = lambda n, t, m='': dict(weak)
    apr = FakeAPR(text2='TAX INVOICE No: PB1234/26\nHAULAGE ?\nTOTAL 1,250.00')
    out, text, tier, why = S._ai_settle(None, 1, dict(weak), 'TAX INVOICE No: PB1234/26\nHAULAGE 1,2?0.00\nTOTAL 1,250.00', 'png', apr)
    check('settle: still unsure after Sonnet → kept and marked for checking on the PDF (never a third reading)', apr.calls == [2] and why and 'check on the PDF' in out['ocrWarnings'][-1] and out['aiUnsure'] == why, (apr.calls, why, out.get('ocrWarnings')))
    apr = FakeAPR(second='')
    out, text, tier, why = S._ai_settle(None, 1, dict(weak), 'TAX INVOICE No: PB1234/26\nHAULAGE 1,2?0.00', 'png', apr)
    check('settle: BM_AI_OCR_MODEL2=off — no second reading', apr.calls == [] and why, apr.calls)
    apr = FakeAPR()
    out, text, tier, why = S._ai_settle(None, 3, {'fees': []}, 'DELIVERY ORDER\nReceived in good condition', 'png', apr)
    check('settle: a supporting page (delivery order) is sure as it is', apr.calls == [] and why == [], why)
finally:
    S.parse_page, S.table_check = real_parse, real_tc
check('sure: unreadable figures, no number, no date, rows not adding up are reasons',
      A.sure({'invoiceRef': '', 'fees': [{'netRM': 5.0}], 'tableCheck': {'validated': False}}, 'TAX INVOICE\nFEE 5.0?\nTOTAL 9.00') == ['unreadable figures', 'invoice number', 'invoice date', 'rows do not add up to the printed total'])
check('sure: a page without a printed total (it is on the next page) is not unsure for that', A.sure(dict(good, tableCheck={'validated': False}), 'TAX INVOICE No: PB1234/26\nHAULAGE 1,250.00') == [])
calls = []
real = S._scan_pdf_core
try:
    def fake(blob, spec='', ocr=True, keep_other=False):   # 1C90: keep_other since 1C86
        calls.append(1); return {'invoices': [dict(good)], 'pageErrors': []}
    S._scan_pdf_core = fake
    out = S.scan_pdf(b'%PDF', '1')
    check('wrapper: one reading, kept as it is', calls == [1] and not out.get('aiNeedsFull'), calls)
    calls.clear()
    def fake_fail(blob, spec='', ocr=True, keep_other=False):
        calls.append(1); S._AI_READ.failed = True
        raise ValueError('All selected PDF pages failed OCR. page 1: AI_NEEDS_FULL: busy')
    S._scan_pdf_core = fake_fail
    out = S.scan_pdf(b'%PDF', '1')
    check('wrapper: Claude gave no reading in a page batch → left to Tesseract afterwards (no error shown)', calls == [1] and out.get('aiNeedsFull') and out['pageErrors'] == [], out)
finally:
    S._scan_pdf_core = real

# ------------------------------------------------------------------ the call itself: one request per page, kept readings, a busy service
import http.server, threading, tempfile as _tf  # noqa: E401,E402
HITS = []
class _H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['content-length'])))
        HITS.append(body['model'])
        if MODE.get('busy', 0) > 0:
            MODE['busy'] -= 1
            self.send_response(429); self.send_header('retry-after', '1'); self.end_headers(); self.wfile.write(b'{}'); return
        out = json.dumps({'content': [{'type': 'text', 'text': MODE.get('text', GOODTXT)}]}).encode()
        self.send_response(200); self.send_header('content-length', str(len(out))); self.end_headers(); self.wfile.write(out)
MODE = {}
srv_ = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _H)
threading.Thread(target=srv_.serve_forever, daemon=True).start()
cache_dir = _tf.mkdtemp()
saved = {k: os.environ.get(k) for k in ('BM_AI_API_URL', 'ANTHROPIC_API_KEY', 'BM_AI_OCR_CACHE', 'BM_AI_OCR_MODEL')}
os.environ.update({'BM_AI_API_URL': 'http://127.0.0.1:%d/v1/messages' % srv_.server_address[1], 'ANTHROPIC_API_KEY': 'test-only',
                   'BM_AI_OCR_CACHE': cache_dir, 'BM_AI_OCR_MODEL': 'claude-haiku-5-5'})
real_take = A.take_page
try:
    A.take_page = lambda: True
    A._pause_file = (lambda f: (lambda: f))(os.path.join(cache_dir, 'pause'))
    t1 = A.transcribe('cGFnZTE=', 1)
    t2 = A.transcribe('cGFnZTE=', 1)
    check('transcribe: one request; the same page again comes from the kept reading (no tokens)', t1 == GOODTXT and t2 == GOODTXT and HITS == ['claude-haiku-5-5'], HITS)
    MODE['busy'] = 2; HITS.clear()
    t3 = A.transcribe('cGFnZTI=', 1)
    check('transcribe: a busy service (429) is waited for as it asks, then the page is read (refused requests cost nothing)', t3 == GOODTXT and len(HITS) == 3, HITS)
    MODE['text'] = ' '; HITS.clear()
    check('transcribe: a blank page gives "" and is not asked again', A.transcribe('cGFnZTM=', 1) == '' and A.transcribe('cGFnZTM=', 1) == '' and len(HITS) == 1, HITS)
    A.take_page = lambda: False; HITS.clear()
    check('transcribe: the month\'s pages used → no request, Tesseract reads it (the reason is given)', A.transcribe('cGFnZTQ=', 1) is None and HITS == [] and 'used' in A.LAST.why)
finally:
    A.take_page = real_take
    srv_.shutdown()
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

# ------------------------------------------------------------------ batches: one server copy
v46 = (ROOT / 'backend' / 'v46_batch_ocr.py').read_text(encoding='utf-8')
check('batch: Claude pages side by side; only pages Claude gave no reading for go to Tesseract afterwards', "again=[p for p in ordered_pages if (page_map.get(p) or {}).get('aiNeedsFull')]" in v46 and 'workers=max(workers,min(4,len(ordered_pages)))' in v46 and 'page_seconds = max(page_seconds, 240)' in v46)
check('batch: a worker without Claude never calls it', "{'BM_AI_PAGE_READ':'0'}" in v46)
import scan_parts  # noqa: E402
check('cloud: groups of 2 pages with Tesseract alone', scan_parts.batch_size() == 2)
up = read('bm_big_upload.js')
check('cloud: the browser sends the pages in groups, one request after the other', "base + 'pages'" in up and 'm.batchPages || 0' in up)
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('cloud: the server reads a group of pages', "scan_parts.pages(req.get('ref'),pages)" in srv and "'batchPages':scan_parts.batch_size() if hosted else 0" in srv)
oc = (ROOT / 'backend' / 'ai_ocr_check.py').read_text(encoding='utf-8')
check('AI double-check only where Tesseract\'s rows do not add up (not every invoice, not a page Claude read)', "not d.get('aiRead')" in oc and "not (d.get('tableCheck') or {}).get('validated')" in oc)
ex = (ROOT / '.env.ai.example').read_text(encoding='utf-8')
check('settings explained in .env.ai.example', 'BM_AI_PAGE_READ=1' in ex and 'BM_AI_OCR_PAGES_MONTH=1000' in ex and 'BM_AI_OCR_MODEL2=claude-sonnet-5-5' in ex)

# ------------------------------------------------------------------ quotations: places and no km
qw = read('quotation_workbench.js')
check('list: no "km · sea" under the destination', "' · sea'" not in qw and "esc(x.destination||'No destination yet')" in qw)   # 1C90: the row's markup changed (site · destination, 1C84); the point stays
check('older quotations keep the places their names show (when they can still be edited)', 'doc.meta.originGeo={...box._a};doc.meta.destinationGeo={...box._b}' in qw and 'const editable=io&&id_&&!io.disabled' in qw)
js = '''global.window={};global.document={currentScript:null,head:{append(){}},addEventListener(){},createElement(){return {}}};global.addEventListener=()=>{};
window.BM_PLACES_DATA={states:['Sarawak','Sabah','Selangor'],local:16,pc:{},p:[['Sibu',2.3,111.8,'t2',0],['Tawau',4.2,117.9,'t2',1],
 ['BoilerMech, Subang',3.1,101.5,'o',2,['Boilermech Subang']],['Subang Jaya',3.04,101.58,'t2',2],['Kuching Port (Senari)',1.6,110.4,'p1',0,['Kuching Port']]]};
require(process.argv[1]);
(async()=>{const r=[];for(const t of ['EXAMPLE POM SIBU','EXAMPLE OIL MILL, KM65, TAWAU ROAD','BOILERMECH','Kuching Port','Example Engineering']){const x=await window.BMPlaces.resolve(t);r.push(x?x.matched:null)}console.log(JSON.stringify(r))})();'''
out = subprocess.run(['node', '-e', js, str(WEB / 'bm_places.js')], capture_output=True, text=True)
try:
    r = json.loads(out.stdout.strip().splitlines()[-1])
except (ValueError, IndexError):
    r = None
check('places: a town named inside a mill / estate name, the company name, a port', r == ['Sibu', 'Tawau', 'BoilerMech, Subang', 'Kuching Port (Senari)', None], (r, out.stderr[-300:]))

cs = (ROOT / 'backend' / 'cloud_store.py').read_text(encoding='utf-8')
h = cs.split('def hydrate_now(')[1]
check('start-up on a PC: only the data files first, not every PDF (a new folder no longer waits minutes)', "return sync(root, only=lambda rel: rel in DATA_FILES or rel == 'excel_source_library/versions/manifest.json')" in h and 'return sync(root)\n' not in h)
check('start-up: the tables are checked only when the program or the ledger changed', 'bm_schema_stamp' in srv and "print('[Startup] Tables checked at an earlier start of this version — skipped.'" in srv)
check('a supporting page (delivery order, letter) is not read again; an invoice page is', A.invoice_like('TAX INVOICE No: PB1/26') and not A.invoice_like('DELIVERY ORDER\nReceived in good condition'))
import tempfile, time
# 1C57c: a data-file placeholder (code-only copy) is never sent to the bucket over the real file
import cloud_store as CS  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    (Path(d) / 'data').mkdir()
    for n, body in (('Audited_Fee_Data.json', '[]'), ('invoice_number_mapping.json', '{"PB1234": "MP0123"}')):
        (Path(d) / 'data' / n).write_text(body, encoding='utf-8')
    got = CS._local_files(Path(d))
    check('placeholder data files are not sent from a PC; real ones are', 'data/Audited_Fee_Data.json' not in got and 'data/invoice_number_mapping.json' in got, sorted(got))
    check('the public placeholder text counts as a placeholder', CS.placeholder(Path(d) / 'data' / 'Audited_Fee_Data.json') and not CS.placeholder(Path(d) / 'data' / 'invoice_number_mapping.json'))

# 1C57c: settings files follow the user to a new version folder; a filled-in example file is used as the real file
import tempfile, time
import pg_launcher as PL
with tempfile.TemporaryDirectory() as d:
    app, home, app2 = Path(d) / 'app', Path(d) / 'home', Path(d) / 'app2'
    app.mkdir(); app2.mkdir()
    url = 'BOILERMECH_DATABASE_URL=postgresql://postgres.example:pw@example.pooler.supabase.com:5432/postgres\n'
    (app / '.env.postgres.example').write_text(url, encoding='utf-8')
    (app / '.env.ai.example').write_text('ANTHROPIC_API_KEY=sk-ant-test-0000\nBM_AI_PAGE_READ=1\n', encoding='utf-8')
    (app / '.env.supabase.postgres').write_text('BOILERMECH_DATABASE_URL=postgresql://CHANGE_ME\n', encoding='utf-8')
    done = PL.settle_env_files(app, home)
    check('a filled-in example file becomes the real settings file (database, AI key)',
          (app / '.env.postgres').read_text() == url and (app / '.env.supabase.postgres').read_text() == url
          and 'sk-ant-test-0000' in (app / '.env.ai').read_text(), done)
    (app2 / '.env.ai.example').write_text('ANTHROPIC_API_KEY=\n', encoding='utf-8')
    done2 = PL.settle_env_files(app2, home)
    check('a new version folder gets the remembered settings (nothing to copy by hand)',
          (app2 / '.env.postgres').read_text() == url and 'sk-ant-test-0000' in (app2 / '.env.ai').read_text(), done2)
    check('an empty example does not overwrite filled settings', 'sk-ant-test-0000' in (app2 / '.env.ai').read_text())
    os.environ['BM_HOSTED'] = '1'
    check('nothing is written on a cloud host', PL.settle_env_files(app2, home) == [])
    del os.environ['BM_HOSTED']
check('placeholders are not settings', not PL.env_filled('BOILERMECH_DATABASE_URL=postgresql://USER:YOUR_PASSWORD@host/postgres\nANTHROPIC_API_KEY=\n'))
check('the launcher settles the files before it reads them', "for line in settle_env_files():print('[Startup] Settings:'" in (ROOT / 'pg_launcher.py').read_text(encoding='utf-8'))
print(f'test_v1c57: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
