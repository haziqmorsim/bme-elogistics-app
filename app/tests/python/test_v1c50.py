"""1C50 tests: OCR row consensus, Ollie's new look-ups (work orders, transport requests, records named in the question,
the quicker model for look-ups), the side menu, quotation row actions, module colours and the 3D polish.
Synthetic data only — no real invoices, quotations, suppliers or amounts."""
import json
import os
import re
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


# ── OCR: a row whose tax cells disagree with every single rule is settled by the cells that agree ───────────────────
import invoice_scanner as sc  # noqa: E402

check('digits apart: one misread digit', sc._digits_apart('06,83', 96.83) == 1)
check('digits apart: same amount', sc._digits_apart('120.00', 120.0) == 0)
check('digits apart: not an amount', sc._digits_apart('abc', 1.0) is None)

# synthetic row: 1 × 410.00, 6 % → 24.60 / 434.60, read as amount 410.00, tax 27.60, incl. 435.60; NET first read as 470.00
f = sc._row_consensus({'netRM': 470.0}, ['1.00', '410.00', '410.00', '6.00', '27.60', '435.60'], 2, 3, 6.0, 27.60, 435.60)
check('row consensus takes the NET the cells agree on', f.get('netRM') == 410.0 and f.get('sstRM') == 24.6 and f.get('grossRM') == 434.6, f)
check('row consensus says what it did', any('check the PDF' in w for w in f.get('warnings') or []), f)
# the 6 % read as 8 %: two cells exact at 6 %
f = sc._row_consensus({'netRM': 240.0}, ['2.00', '150.00', '240.00', '8.00', '18.00', '318.00'], 2, 3, 8.0, 18.00, 318.00)
check('row consensus: a 6 read as 8', f.get('netRM') == 300.0 and f.get('sstRM') == 18.0, f)
# nothing agrees: left as read
f = sc._row_consensus({'netRM': 410.0}, ['1.00', '987.00', '410.00', '6.00', '71.11', '555.55'], 2, 3, 6.0, 71.11, 555.55)
check('row consensus leaves a row nothing agrees on', f == {'netRM': 410.0}, f)
# what was read already fits: kept, no warning
f = sc._row_consensus({'netRM': 300.0}, ['2.00', '150.00', '300.00', '6.00', '18.00', '318.00'], 2, 3, 6.0, 18.00, 318.00)
check('row consensus keeps a NET that fits', f == {'netRM': 300.0}, f)
# a full row through tax_tail_fix (synthetic description and tax code)
f = sc.tax_tail_fix({'rawText': '3 Document fee 1.00 45.00 45.00 6.00 2.70 47.70 SST-SV', 'netRM': 45.0})
check('tax tail: a clean row stays', f.get('netRM') == 45.0 and f.get('sstRM') == 2.7, f)

scanner = (ROOT / 'backend' / 'invoice_scanner.py').read_text(encoding='utf-8')
check('300 dpi re-read runs before the rescue read', scanner.index('_adopt_reread_text(i,method,parsed,_hr)') < scanner.index('parsed=_rescue_read(page,i,method,parsed'))
check('the re-read is not run twice', 'not (_hr_done and _hr is None)' in scanner and 'if _hr is None:_hr=page_reread.read(page,normalized)' in scanner)
hf = (ROOT / 'backend' / 'header_fields.py').read_text(encoding='utf-8')
check('header crops stop when three reads agree', 'return first + first' in hf)
to = (ROOT / 'backend' / 'ocr_timeouts.py').read_text(encoding='utf-8')
check('no-invert stays opt-in', "_NO_INVERT = os.environ.get('BM_OCR_NO_INVERT') == '1'" in to and 'tessedit_do_invert=0' in to)

# ── AI: work orders and transport requests as look-ups ──────────────────────────────────────────────────────────────
import ai_tools  # noqa: E402
import ai_agent  # noqa: E402

WOS = [
    {'id': 'w1', 'woNo': 'WO26-0101', 'revision': 0, 'status': 'Issued', 'supplier': 'Example Haulage Sdn Bhd', 'vendorNo': 'V-01', 'poDate': '2026-11-02',
     'requestor': 'Tester', 'projects': ['XP1001T'], 'items': 2, 'subtotal': 1000.0, 'sst': 60.0, 'total': 1060.0, 'currency': 'MYR', 'firstLine': 'Low loader 40ft'},
    {'id': 'w2', 'woNo': 'WO26-0102', 'revision': 1, 'status': 'Draft', 'supplier': 'Example Crane Sdn Bhd', 'vendorNo': 'V-02', 'poDate': '2026-11-20',
     'requestor': 'Tester', 'projects': ['XP1002T'], 'items': 1, 'subtotal': 500.0, 'sst': 0.0, 'total': 500.0, 'currency': 'MYR', 'firstLine': 'Crane 50T'},
]
WO_DOCS = {'w1': {'header': {'attn': 'Example Person', 'paymentTerms': '30 days'}, 'sstMode': 'add', 'notes': 'Synthetic order',
                  'lines': [{'projectNo': 'XP1001T', 'description': 'Low loader 40ft', 'qty': 2, 'uom': 'TRIP', 'unitPrice': 500, 'amount': 1000}],
                  'revisions': [{'revision': 1, 'reason': 'Example change', 'at': '2026-11-03'}]}}
TRIPS = [{'id': 'r1', 'tripNo': 'T-0012', 'status': 'Open', 'customer': 'Example Customer A', 'origin': 'Example Town A', 'destination': 'Example Port B',
          'project': 'XP1001T', 'date': '2026-11-05', 'validUntil': '2026-11-12', 'distanceKm': 120, 'lorries': [{'qty': 2, 'type': '40ft'}], 'requestedBy': 'Tester'}]


class Ctx:
    def __init__(self, allowed=('workorder', 'quotedata', 'quotation')):
        self.allowed = set(allowed)

    def can(self, module):
        return module in self.allowed

    def work_orders(self):
        return json.loads(json.dumps(WOS))

    def work_order(self, wo_id):
        return json.loads(json.dumps(WO_DOCS.get(wo_id) or {}))

    def trips(self):
        return json.loads(json.dumps(TRIPS))

    def quotations(self):
        return []


ctx = Ctx()
run = lambda name, args, c=ctx: json.loads(ai_tools.run(c, name, args))
names = {t['name'] for t in ai_tools.TOOLS}
check('work order and request tools listed', {'search_work_orders', 'get_work_order', 'search_trip_requests', 'get_trip_request'} <= names, names)
r = run('search_work_orders', {'status': 'issued'})
check('issued work orders counted and summed', r['count'] == 1 and r['issuedCount'] == 1 and r['issuedTotalRM'] == 1060.0, r)
r = run('search_work_orders', {'query': 'crane'})
check('work orders searched by words', [o['woNo'] for o in r['workOrders']] == ['WO26-0102'], r)
r = run('get_work_order', {'id_or_number': 'wo26-0101'})
check('one work order with its lines', r.get('woNo') == 'WO26-0101' and r['lines'][0]['amount'] == 1000 and r['ref'] == 'wo:w1' and r['revisions'], r)
r = run('get_work_order', {'id_or_number': 'WO26-9999'})
check('unknown work order is an error', 'error' in r, r)
r = run('search_trip_requests', {'query': 'example port'})
check('transport requests searched', r['count'] == 1 and r['requests'][0]['ref'] == 'trip:r1', r)
r = run('get_trip_request', {'id_or_number': 'T-0012'})
check('one transport request', r.get('tripNo') == 'T-0012' and r.get('ref') == 'trip:r1', r)
r = run('search_work_orders', {}, Ctx(allowed=('quotation',)))
check('work orders follow the account access', 'error' in r, r)
r = run('search_trip_requests', {}, Ctx(allowed=('quotation',)))
check('requests follow the account access', 'error' in r, r)

# ── AI: the records a question names are read before the first model step ───────────────────────────────────────
steps, refs, told = [], {}, []
block = ai_agent.prefetch(ctx, 'Is WO26-0101 issued, and what about T-0012?', steps, refs, told.append)
check('prefetch reads the named records', block.startswith('LOOKUPS ALREADY DONE') and 'tool="get_work_order"' in block and 'tool="get_trip_request"' in block, block[:300])
check('prefetch records its steps', [s['tool'] for s in steps] == ['get_work_order', 'get_trip_request'], steps)
check('prefetch keeps the references for the answer', 'wo:w1' in refs and 'trip:r1' in refs and 'WO26-0101' in refs['wo:w1'], refs)
check('prefetch tells the progress', bool(told), told)
check('nothing named: no block', ai_agent.prefetch(ctx, 'How are we doing this month?', [], {}) == '')
check('a missing record is not passed on', ai_agent.prefetch(ctx, 'Open WO26-9999', [], {}) == '')
outs = ai_agent._run_tools(ctx, [('get_work_order', {'id_or_number': 'WO26-0101'}), ('get_trip_request', {'id_or_number': 'T-0012'})])
check('look-ups run side by side, answers in order', json.loads(outs[0]).get('woNo') == 'WO26-0101' and json.loads(outs[1]).get('tripNo') == 'T-0012', outs)

# ── AI: the quicker model for look-ups, with a fall-back to the main model ───────────────────────────────────────
os.environ['ANTHROPIC_API_KEY'] = 'test-key'
os.environ.pop('BM_AI_DISABLED', None)
os.environ.pop('BM_AI_PROVIDER', None)
os.environ.pop('BM_AI_FAST_MODEL', None)
if ai_agent.provider() == 'claude':
    ai_agent._FAST_OFF['off'] = False
    check('fast model by default', ai_agent.fast_model() == 'claude-haiku-5-5', ai_agent.fast_model())
    os.environ['BM_AI_FAST_MODEL'] = 'off'
    check('fast model can be switched off', ai_agent.fast_model() == '')
    os.environ.pop('BM_AI_FAST_MODEL', None)
    check('status reports the fast model', 'claudeFastModel' in ai_agent.status())
    calls = []

    def scripted(*answers):
        seq = list(answers)

        def post(body, timeout):
            calls.append(json.loads(json.dumps(body)))
            a = seq.pop(0)
            if isinstance(a, Exception):
                raise a
            return a
        return post
    final = {'stop_reason': 'end_turn', 'usage': {'input_tokens': 5, 'output_tokens': 5}, 'content': [{'type': 'text', 'text': 'WO26-0101 is issued [wo:w1]'}]}
    if ai_agent.depth('Is WO26-0101 issued?') == 'quick':
        ai_agent._post = scripted(ai_agent.AIUnavailable('model not found', 404), final)
        out = ai_agent.ask(ctx, 'Is WO26-0101 issued?', [], '', {'displayName': 'Tester', 'role': 'admin'})
        check('a refused fast model falls back to the main model', len(calls) == 2 and calls[0]['model'] == 'claude-haiku-5-5' and calls[1]['model'] == ai_agent.model(), [c.get('model') for c in calls])
        check('the refusal turns the fast model off for this process', ai_agent._FAST_OFF['off'] is True)
        check('the answer keeps the work order reference', 'wo:w1' in (out.get('refs') or {}), out.get('refs'))
        sent = json.dumps(calls[0])
        check('the named record went with the first request', 'LOOKUPS ALREADY DONE' in sent and 'WO26-0101' in sent)
        ai_agent._FAST_OFF['off'] = False
        calls.clear()
        ai_agent._post = scripted(ai_agent.AIUnavailable('The AI service rejected the request: messages: something else is wrong', 400))
        try:
            ai_agent.ask(ctx, 'Is WO26-0101 issued?', [], '', {'displayName': 'Tester', 'role': 'admin'})
            check('a bad request is not retried on another model', False)
        except ai_agent.AIUnavailable:
            check('a bad request is not retried on another model', len(calls) == 1, len(calls))
    else:
        check('look-up questions count as quick', False, ai_agent.depth('Is WO26-0101 issued?'))
agent_src = (ROOT / 'backend' / 'ai_agent.py').read_text(encoding='utf-8')
check('Ollie knows the new references', '[wo:<id>]' in agent_src and '[trip:<id>]' in agent_src)
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('the AI context reads work orders and requests', 'def work_orders(self)' in srv and 'def trips(self)' in srv and 'self._lock=threading.Lock()' in srv.replace(' ', ''))
buddy = read('bm_buddy.js')
check('Ollie opens work orders and requests', '(?:fee|quote|review|packing|wo|trip)' in buddy and "kind==='wo'" in buddy and "whenReady(()=>window.BMTripRequests,api=>api.open" in buddy)
check('requests can be opened from outside', 'open:id=>' in read('trip_requests.js'))

# ── side menu, module colours, quotation row actions ──────────────────────────────────────────────────────────────
nav = read('left_nav.js')
check('menu head with brand mark', 'bm-brand-mark' in nav and 'Logistics workspace' in nav)
check('1C54: no module numbers in the menu (decoration only)', 'NAV_NUM' not in nav and 'tab.dataset.num' not in nav)
css = read('bm_nav_1c50.css')
check('menu styles outrank the older skins (four IDs)', '#bmSideMenu#bmSideMenu#bmSideMenu#bmSideMenu' in css)
check('hidden and folded items stay hidden', ':is([hidden],.bm-access-denied,.bm-group-hidden)' in css)
check('module colours for every module', all(('body[data-bm-view="%s"]' % v) in css for v in
      ('journey', 'quotation', 'request', 'workorder', 'verification', 'supplier', 'packing', 'insights', 'table', 'invoice', 'land', 'manage', 'master')))
check('page chip and page head take the module colour', '.bm-x-page i{background:var(--bm-mod)' in css and '.workspace-heading::after' in css)
check('reduced motion respected', 'prefers-reduced-motion' in css)
idx = read('index.html')
check('menu stylesheet loaded after the phone styles', idx.index('bm_mobile.css?v=') < idx.index('bm_nav_1c50.css?v='))
for f in ('left_nav.js?v=1C5', 'bm_intro.js?v=1C50', 'bm3d_opening.js?v=1C90', 'bm3d_world.js?v=1C50', 'journey_flow3d.js?v=1C50'):   # 1C90: the opening film is bm3d_opening.js (the map it replaced is retired)
    check('fresh copy of ' + f.split('?')[0], f in idx or re.search(re.escape(f.split('?')[0]) + r'\?v=1C[5-9]\d', idx))   # 1C80: newer since   # 1C54: left_nav.js changed again (1C5x, 1C6x)
qw = read('quotation_workbench.js')
check('quotation row: icon buttons keep their words for screen readers', 'QA_ICON' in qw and 'class="qa-l">Duplicate</span>' in qw and 'class="qa-l">Delete</span>' in qw and 'title="Delete"' in qw)
check('quotation row: duplicating shows its words', "lab.textContent='Duplicating…'" in qw and "b.classList.add('busy')" in qw)
qcss = read('quotation_workbench.css')
check('quotation row: narrower actions column', '#quoteLibrary .quotation-actions{min-width:186px}' in qcss and '.qa-icon.busy .qa-l' in qcss)
check('quotation row: words back on phones', re.search(r'@media \(max-width:760px\)\{\s*/\* phone cards', qcss) is not None)
qhtml = read('quotation_workbench.html')
check('fresh quotation files', re.search(r'quotation_workbench\.js\?v=1C[5-9]\d', qhtml) and re.search(r'quotation_workbench\.css\?v=1C[5-9]\d', qhtml))   # 1C52 and later

# ── 3D: Journey islands, intro shots ──────────────────────────────────────────────────────────────────────────────
jf = read('journey_flow3d.js')
check('Journey: a ring of light around each island', 'a ring of light in the stage' in jf and 'routeObjs.push(r1,r2)' in jf)
check('Journey: the first view leaves room for the labels', '(span/2)/(Math.tan(fov/2)*aspect)*1.06+DEPTH*1.6' in jf)   # 1C80: the route winds, the camera stands closer
wd = read('bm3d_world.js')
check('Journey: clearer dusk and day light', "grade:{exposure:1.36,contrast:1.13" in wd and "grade:{exposure:1.17,contrast:1.15" in wd)
# 1C90: the opening was made new (bm3d_opening.js) — one continuous shot; the camera is part of the film's time, so it
# never lags behind the moving truck or ship (the glide these checks were about is gone with the old map)
op = read('bm3d_opening.js')
check('Intro: one continuous shot — load, road, route, sea, twin, site, handover', "{id:'load',t0:0" in op and "{id:'twin',t0:" in op and "{id:'site',t0:" in op and "{id:'handover',t0:" in op and 'function camAt(T,aspect)' in op)
check('Intro: the haulage is followed from the side, then from above', 'pitch=lerp(pitch,90,io(seg(T,12,14.9)))' in op)
check('Intro: exact brand colours (knee curve), the background melts into the page', 'knee:true' in op and 'preGrade(P.bg' in op)
intro = read('bm_intro.js')
check('Intro: the camera follows the film time (no lag behind a moving truck or ship)', 's.world.update(s.T,performance.now()/1000,a)' in intro)

print(f'1C50: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
