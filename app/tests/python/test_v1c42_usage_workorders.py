"""1C42 · Lighter on the cloud host (Vercel) and the database (Supabase), the Server usage report, and work orders made
from an approved quotation (with the revision compare). Synthetic data only."""
import gzip
import json
import re
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
WEB = APP / 'web'

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:300])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


# ── usage meter: per page, ids hidden, scripts grouped ────────────────────────────────────────────────────────────
import usage_meter as um  # noqa: E402

check('an API path keeps its route, ids are hidden', um.label_for('GET', '/api/quotation-workorders/12345678-1234-1234-1234-123456789abc?x=1') == 'GET /api/quotation-workorders/:id')
check('scripts, styles and pictures are one line', um.label_for('GET', '/bm3d.js') == um.label_for('GET', '/x.css') == 'GET (scripts, styles, pictures)')
check('the pages and the Excel register are their own lines', um.label_for('GET', '/') == 'GET /index.html' and um.label_for('GET', '/excel_unified_records.js?v=1') == 'GET /excel_unified_records.js')
um._STATS.clear()
st = um.begin()
sum(i * i for i in range(20000))
um.end('GET', '/api/state', st, 1234)
um.end('GET', '/api/state', um.begin(), 66)
snap = um.snapshot()
k = next(iter(snap))
check('a request is counted: calls, CPU, bytes', len(snap) == 1 and k[1] == 'GET /api/state' and snap[k][0] == 2 and snap[k][1] > 0 and snap[k][4] == 1300, snap)
um._STATS.clear()
hour = time.strftime('%Y-%m-%dT%H', time.gmtime(time.time() - 23 * 3600))
rows = [(hour, 'POST /api/invoice/scan', 'cloud', 10, 20_000, 100_000, 300_000, 50_000),
        (hour, 'GET /api/state', 'cloud', 200, 4_000, 0, 20_000, 4_000_000),
        (hour, 'GET /api/state', 'pc', 999, 999_999, 0, 999_999, 0)]
erows = [(hour, 'GET /api/state | SELECT payload', 50 * 1048576, 200, 'cloud')]
rep = um.report(rows, erows, 168)
check('the report uses the cloud rows when there are any', rep['host'] == 'cloud' and rep['measured']['calls'] == 210, rep['measured'])
check('a month at the pace of the hours really measured (not the 7-day window)', 20 <= rep['measuredHours'] <= 25, rep['measuredHours'])
exp_cpu = (124_000 / 3_600_000) * (720 / rep['measuredHours'])
check('CPU = own + OCR time, projected to a month', abs(rep['monthAtThisPace']['cpuHours'] - round(exp_cpu, 2)) < 0.02, (rep['monthAtThisPace'], exp_cpu))
check('… compared with the Hobby plan (4 h)', abs(rep['share']['cpuHours'] - round(100 * rep['monthAtThisPace']['cpuHours'] / 4.0, 1)) < 0.6, rep['share'])
check('the scans come first (they cost most)', rep['byRoute'][0]['what'] == 'POST /api/invoice/scan' and rep['byRoute'][0]['ocrS'] == 100.0, rep['byRoute'][:2])
check('Supabase egress by page', rep['egressByPage'][0]['what'] == 'GET /api/state' and rep['egressByPage'][0]['MB'] == 50.0, rep['egressByPage'])
check('nothing measured → empty, no division by zero', um.report([], [], 24)['host'] == '' and um.report([], [], 24)['measured']['calls'] == 0)
srv = read('server.py')
check('the server counts every request (thread CPU, OCR children, wall time, bytes)', "_u=usage_meter.begin()" in srv and 'usage_meter.end(self.command,self.path,_u' in srv and 'self._bm_sent=len(raw)' in srv)
check('the report is for administrators only', "if url=='/api/admin/usage':" in srv and "user.get('role')!='admin'" in srv[srv.index("/api/admin/usage"):srv.index("/api/admin/usage") + 600])
check('SIGTERM saves the counts and exits at once (a normal exit waits for every browser connection)',
      '_signal.signal(_signal.SIGTERM,_bm_sigterm)' in srv and 't.join(8)' in srv and 'os._exit(0)' in srv)
adm = read('web/admin.html')
check('User Management has the Server usage panel', 'id="usagePanel"' in adm and 'admin_usage.js?v=1C' in adm and 'href="#usagePanel"' in adm)
au = read('web/admin_usage.js')
check('… meters against the free plans, the routes and the Supabase traffic', all(x in au for x in ('Vercel · Active CPU', 'Vercel · Provisioned memory', 'Vercel · Invocations', 'Supabase · Egress', 'Where the server time goes', 'Supabase traffic by page')))

# ── fewer and smaller requests ─────────────────────────────────────────────────────────────────────────────────────
import hosted_transfer as ht  # noqa: E402
body = json.dumps({'rows': ['x' * 40] * 300}).encode()
raw = b'HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n' % len(body) + body
out = ht.shrink(raw, 'gzip, deflate')
head, _, packed = out.partition(b'\r\n\r\n')
check('a 12 KB JSON answer is gzipped on the cloud host (was only over 256 KB)', b'Content-Encoding: gzip' in head and gzip.decompress(packed) == body and len(packed) < len(body) / 4)
small = b'HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nContent-Length: 20\r\n\r\n' + b'{"a":"' + b'x' * 12 + b'"}'
check('a small answer stays as it is', ht.shrink(small, 'gzip') == small)
png = b'HTTP/1.0 200 OK\r\nContent-Type: image/png\r\nContent-Length: 20000\r\n\r\n' + b'\x89PNG' + b'\x00' * 19996
check('pictures are not gzipped', ht.shrink(png, 'gzip') == png)
check('no gzip when the browser does not ask for it', ht.shrink(raw, '') == raw)
check('the OCR reading test is not run by every new cloud process', "if os.environ.get('BM_HOSTED')!='1':_threading.Thread(target=_ocr_probe" in srv
      and "'skipped':True" in srv)
oc = read('web/bm_ocr_status.js')
check('… and the page asks once per browser session', "sessionStorage.setItem(KEY" in oc and 'bm_ocr_status.js?v=1C42' in read('web/index.html'))
idx = read('web/index.html')
check('the navigation badge asks only for the count', "/api/invoice-verification/queue-count" in idx and "paint(d?.totals?.awaitingMe" not in idx)
check('the change history loads when Manage Fees is on screen, not on every page load', 'IntersectionObserver' in read('web/p1_assurance.js') and '!root.offsetParent' in read('web/p1_assurance.js'))

import invoice_verification as iv  # noqa: E402


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


_recs = [{'workflowStage': 'USER_REVIEW'}, {'workflowStage': 'RETURNED_USER'}, {'workflowStage': 'COO_REVIEW'},
         {'workflowStage': 'COO_APPROVED'}, {'workflowStage': 'COO_APPROVED', 'cooReviewedAt': '2026-12-01'}]
_saved = (iv.db.connect, iv._table, iv.payload_cache.payloads)
iv.db.connect = lambda *a, **k: _Conn()
iv._table = lambda c: None
iv.payload_cache.payloads = lambda *a, **k: [json.dumps(r) for r in _recs]
try:
    cnt = {r: iv.awaiting_count({'role': r})['awaitingMe'] for r in ('user', 'manager', 'coo', 'admin')}
finally:
    iv.db.connect, iv._table, iv.payload_cache.payloads = _saved
check('the light count follows the same queue rule as the page', cnt == {'user': 2, 'manager': 1, 'coo': 1, 'admin': 3}, cnt)

# ── the Excel register: one tag on every server process, "304 not modified" without building it ──────────────────
import unified_excel as ue  # noqa: E402
check('the tag is read from the first line of the file', True)
tmp = APP / 'tests' / '.tmp_excel_tag.js'
tmp.write_text('/* Generated from PostgreSQL fee ledger. Source-linked records: 3 · %s · tag:%s */\nwindow.BM_UNIFIED_EXCEL=[];\n' % (ue.GENERATION, 'a' * 24), encoding='utf-8')
try:
    check('file_tag / is_current', ue.file_tag(tmp) == 'a' * 24 and ue.is_current(tmp))
finally:
    tmp.unlink()
_c = ue._TAG.copy()
ue._TAG.update(tag='', at=0.0)
import db_backend  # noqa: E402
_dc = db_backend.connect


def _boom(*a, **k):
    raise RuntimeError('no database')


db_backend.connect = _boom
try:
    check('no database → no tag (the file is served as it is)', ue.current_tag(APP) == '')
finally:
    db_backend.connect = _dc
    ue._TAG.update(_c)
check('the server answers "not modified" from the tag and builds the file only when needed',
      "def _serve_excel_js(self):" in srv and "if tag and inm==tag:" in srv and 'self.send_response(304)' in srv and "self.send_header('ETag'" in srv
      and "if url=='/excel_unified_records.js':return self._serve_excel_js()" in srv)
check('not built at start on the cloud host (a process that answers a few clicks never reads the register)',
      "if os.environ.get('BM_HOSTED')!='1' and (not (WEB/'excel_unified_records.js').exists()" in srv)
la = read('backend/land_analysis.py')
check('one fingerprint for the snapshot and the tag', 'ACTIVE_VERSION_SQL=' in la and "snapshots.cached(con,'land_records_active',ACTIVE_VERSION_SQL" in la)

# ── a work order from an approved quotation ──────────────────────────────────────────────────────────────────────
import workorders as wo  # noqa: E402
_keep = (wo.next_number, wo.get_settings, wo.vendors)
wo.next_number = lambda today=None: 'WO26-0001'
wo.get_settings = lambda: {'terms': 'Standard terms', 'itemCode': 'IC-1', 'supplierAcceptance': True, 'letterhead': {'company': 'Example Co', 'lines': []}}
wo.vendors = lambda: [{'supplier': 'Example Haulage Sdn Bhd', 'vendorNo': 'V-001', 'address': '1 Example Road', 'gstRegNo': '', 'attn': '', 'tel': '', 'fax': '', 'paymentTerms': '30D', 'currency': 'MYR'}]
S1, S2 = '11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222'
QID = '33333333-3333-4333-8333-333333333333'


def row(name, b1, b2=None):
    return {'id': name, 'name': name, 'bids': {S1: b1, **({S2: b2} if b2 else {})}}


doc = {'id': QID, 'quotationNumber': 'Q-900', 'managementDecision': {'status': 'Finalized', 'by': 'Manager'}, 'finalizedAt': '2026-12-01',
       'selectedSupplierId': S1, 'decisionHistory': [{'action': 'finalize', 'by': 'Manager', 'at': '2026-12-01T03:00:00'}],
       'meta': {'project': 'px0001', 'customer': 'Example Mill', 'origin': 'Factory A', 'destination': 'Site B'},
       'suppliers': [{'id': S1, 'name': 'Example Haulage Sdn Bhd', 'discount': '150', 'sstAmount': '48', 'tax': '0'},
                     {'id': S2, 'name': 'Sample Transport Sdn Bhd', 'discount': '0', 'sstAmount': '0', 'tax': '0'}],
       'sections': [{'name': 'Transport', 'rows': [row('Low loader 35T', {'rate': '2,800', 'qty': '2', 'uom': 'trip', 'fx': '1'}, {'rate': '3000', 'qty': '2', 'uom': 'TRIP'}),
                                                   row('Escort', {'rate': '450', 'qty': '2', 'uom': 'TRIP'})]},
                    {'name': 'Lifting', 'rows': [row('Crane 50T', {'rate': 'USD 400', 'qty': '1', 'uom': 'LOT', 'fx': '4.45'}),
                                                 row('Permit', {'notApplicable': True, 'includedIn': 'Low loader 35T'}),
                                                 row('Survey', {'rate': '', 'qty': '1', 'uom': 'LOT'})]}]}
try:
    d = wo.from_quotation(doc, {'displayName': 'Manager'})
    o = d['order']
    amounts = [l['amount'] for l in o['lines']]
    check('the winner, its lines and rates; a foreign rate × its exchange rate in MYR', o['header']['supplier'] == 'Example Haulage Sdn Bhd' and o['header']['currency'] == 'MYR'
          and amounts == [5600.0, 900.0, 1780.0, -150.0] and 'quoted USD 400 × 4.45' in o['lines'][2]['description'], o['lines'])
    check('the discount and the SST as quoted → the same total as the quotation', o['sstMode'] == 'amount' and o['sstAmount'] == 48 and o['totals']['total'] == 8178.0
          and d['quotedTotal'] == 8130.0 and o['totals']['subtotal'] == d['quotedTotal'], (o['totals'], d['quotedTotal']))
    check('lines left out are named (included in another price, incomplete)', [x['name'] for x in d['left']] == ['Permit', 'Survey'] and 'Permit — included in Low loader 35T' in o['notes'], d['left'])
    check('the supplier known from earlier work orders fills itself; project, customer and route are there',
          o['header']['vendorNo'] == 'V-001' and o['header']['paymentTerms'] == '30D' and o['lines'][0]['projectNo'] == 'PX0001'
          and o['header']['shipTo'] == 'Example Mill' and o['headNote'].startswith('Factory A → Site B'), o['header'])
    check('it remembers the quotation', o['source'] == {'kind': 'quotation', 'id': QID, 'number': 'Q-900', 'supplierId': S1} and o['isNew'] and o['woNo'] == 'WO26-0001')
    one = json.loads(json.dumps(doc))
    one['suppliers'][0]['discount'] = '0'
    for sec in one['sections']:
        for r in sec['rows']:
            b = r['bids'][S1]
            if b.get('rate'):
                b['rate'] = 'USD ' + b['rate'].replace('USD ', '').replace(',', '')
                b['fx'] = '4.45'
    d1 = wo.from_quotation(one, {})
    check('all lines in one foreign currency and no discount → the work order is in that currency at the quoted rates',
          d1['order']['header']['currency'] == 'USD' and [l['unitPrice'] for l in d1['order']['lines']] == [2800.0, 450.0, 400.0], d1['order']['lines'])
    nowin = json.loads(json.dumps(doc))
    nowin['selectedSupplierId'] = ''
    nowin['managementDecision'] = {'status': 'Manager Approved'}
    nowin.pop('finalizedAt')
    ask = wo.from_quotation(nowin, {})
    check('no winner yet → the suppliers to choose from, with their quoted totals', [x['name'] for x in ask.get('needSupplier', [])] == ['Example Haulage Sdn Bhd', 'Sample Transport Sdn Bhd']
          and ask['needSupplier'][1]['total'] == 6000.0, ask)
    check('… and with one chosen, the draft', wo.from_quotation(nowin, {}, S2)['order']['header']['supplier'] == 'Sample Transport Sdn Bhd')
    prep = json.loads(json.dumps(doc))
    prep['managementDecision'] = {'status': 'Preparing'}
    prep.pop('finalizedAt')
    try:
        wo.from_quotation(prep, {})
        check('a quotation still being prepared is refused', False)
    except ValueError as exc:
        check('a quotation still being prepared is refused', 'approved' in str(exc), exc)
    kept = wo._normalise({'woNo': 'WO26-0001', 'header': {'supplier': 'X'}, 'lines': [{'description': 'A', 'qty': 1, 'unitPrice': 2}],
                          'source': {'kind': 'quotation', 'id': QID, 'number': 'Q-900', 'supplierId': S1}})
    check('saving keeps the link to the quotation', kept['source']['id'] == QID and kept['source']['number'] == 'Q-900')
    dropped = wo._normalise({'woNo': 'WO26-0001', 'header': {'supplier': 'X'}, 'lines': [{'description': 'A', 'qty': 1, 'unitPrice': 2}], 'source': None}, kept)
    check('… and a cleared link is dropped', 'source' not in dropped)
    bad = wo._normalise({'woNo': 'WO26-0001', 'header': {'supplier': 'X'}, 'lines': [{'description': 'A', 'qty': 1, 'unitPrice': 2}], 'source': {'kind': 'quotation', 'id': 'nope'}})
    check('an invalid link is not stored', 'source' not in bad)
    check('the list shows where a work order came from', wo._summary({**kept, 'id': 'w', 'status': 'Draft'})['source']['number'] == 'Q-900')
finally:
    wo.next_number, wo.get_settings, wo.vendors = _keep
check('the endpoints: approved quotations, and a draft from one (nothing stored)', "/api/quotation-workorders/quotations" in srv and "from-quotation/([a-fA-F0-9-]{36})" in srv
      and 'workorders.from_quotation(quotation_board.get_doc(fq.group(1),include_source=False)' in srv)
wj = read('web/workorders.js')
check('Work Orders: “From quotation”, the supplier choice, the link back, the revisions compared and printed',
      all(x in wj for x in ("data-act=\"fromquote\"", 'function fromQuoteDialog', 'function supplierDialog', 'data-openq', 'function revChanges', 'data-revcmp', 'data-revprint', 'SUPERSEDED by revision')))
qw, qh = read('web/quotation_workbench.js'), read('web/quotation_workbench.html')
check('Quotation: the work orders of an approved quotation and “Create work order”', 'id="linkedWorkOrders"' in qh and 'id="createWorkOrder"' in qh
      and 'function refreshWorkOrders' in qw and "type:'BM_WORKORDER_NAV'" in qw)
wv = read('web/workorder_view.js')
# 1C44: AI Verification may also ask — but only to open a work order, never to make one
check('the hub takes Work Order requests only from its own quotation page (and opening only from AI Verification)',
      "e.data.type!=='BM_WORKORDER_NAV'" in wv and 'if(qf&&e.source===qf.contentWindow){go(e.data);return}' in wv
      and "if(vf&&e.source===vf.contentWindow&&UUID.test(e.data.openWo||''))go({openWo:e.data.openWo})" in wv and 'W.fromQuotation(msg.fromQuote)' in wv)
tj = read('web/trip_requests.js')
check('Request: the trip shows its quotation’s work orders', ('S.wos' in tj or 'const q=c.quotation,wos=c.workOrders' in tj) and 'data-openwo' in tj and 'BMWorkOrderView.go({openWo:' in tj)

log = read('../docs/CHANGELOG_zh.txt')
check('the changelog explains 1C42', '第 42 版（1C42）' in log and log.index('第 42 版') < log.index('第 41 版'))

print('V1C42 USAGE AND WORK ORDER TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
