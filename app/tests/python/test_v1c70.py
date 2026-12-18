"""1C70 · the Analysis page as plain as its first version (one chart at a time: Over time / By km; your own tick to click,
the other one's only once given), work orders that show where they have got to (job → work order → signed copy →
delivery → the supplier's invoice) and whether they still say what the manager approved, compact item rows, and
three slips of 1C67–1C69 put right. (The supplier's invoice stays off the work order, as asked in 1C66.) Synthetic data only; the database part runs only on a TEST database."""
import os, re, sys, json, uuid, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
os.chdir(ROOT)
read = lambda p: (ROOT / p).read_text(encoding='utf-8')
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:400]))
    passed += 1


ja, jacss = read('web/job_analysis.js'), read('web/job_analysis.css')
q, wo, wocss, srv = read('web/quotation_workbench.js'), read('web/workorders.js'), read('web/workorders.css'), read('server.py')

# ── the Analysis page: as the first version, with the ticks and by km kept but not crowding it ─────────────────────
check('one chart at a time: a switch Over time / By km (remembered), no second chart stacked under the first',
      'data-ja-view="time"' in ja and 'data-ja-view="km"' in ja and "localStorage.setItem('bm_ja_view'" in ja
      and '<section class="ja-km"' not in ja and 'ja-rcol' not in ja and 'ja-rcol' not in jacss)
check('by km only for lorry and transport fees (the same words as the per-km check); otherwise the switch is off',
      'function kmFits(rowId)' in ja and "'Every earlier trip of this fee by the km driven, on every route':'By distance is for lorry and transport fees'" in ja   # 1C72: Per km · By distance
      and "${kmOk?'':'disabled'}" in ja)
check('the over-time view as in the first version: legend and the table with the dates under the chart',
      'function legendHtml(list,km,noNow)' in ja and "legendHtml([],false,true)" in ja   # 1C76: the legend keeps to the marks (the suppliers are the chips) and '.ja-right .ja-stats td small{display:block' in jacss
      and '@media (max-width:1500px){.ja-rcol .ja-stats td small{display:none}}' not in jacss)
check('the chart fills the card\'s free room, with a floor and a ceiling (a big screen does not stretch it)',
      '.ja-plot[data-plot],.ja-right>.ja-plot.ja-wait{position:relative;flex:1 1 auto;height:auto;min-height:clamp(210px,33vh,390px);max-height:min(560px,60vh)}' in jacss)   # 1C71: a little lower floor (1366 × 768)
check('ticks: your own to click, the other one only once given — no column for a reader of an unticked job',
      ("const tickCols=()=>['manager','coo'].filter(as=>canTick(as)||rowsAll().some(({r})=>checksOf(r)[as]));" in ja or "const tickCols=()=>['manager','coo'];" in ja)
      and 'function tickMark(r,as)' in ja and "cols.map(as=>canTick(as)?tickBtn(r,as):tickMark(r,as))" in ja
      and 'ja-sumhost' not in ja and 'tickCountHtml(cols)' in ja)
check('the short subtitle of the first version (1C77: "click a fee to see it over time" is the heading\'s tooltip, it wrapped)', "'Click a fee to see it over time'}\">Supplier comparison <small>" in ja and '${tickCountHtml(cols)}' in ja and 'tick the fees that are right (you tick as' not in ja)
check('the top of the axis is above the highest point (it was cut off); zero is "0", not "0K"',
      'const t0=Math.floor(lo/step)*step,t1=Math.ceil(hi/step)*step' in ja and "const axisNum=(v,big)=>!v?'0':" in ja)
check('by km: the trips set the height, the dashed line drawn only over the distances there are trips for',
      'let yhi=Math.max(...ys)*1.1||1' in ja and 'M.fit.at(xhi):0' not in ja)
check('by km: "typical" — a straight line when the price rises with the km, else the trips at about this job\'s km, else RM / km',
      "return {kind:'near'" in ja and 'Math.abs(p.km-jobKm)<=jobKm*.3' in ja and 'function fitLine(pts,jobKm)' in ja and 'fitLine(base,job&&job.km)' in ja)   # 1C72: from every supplier's trips (the market)
check('by km: under the chart each supplier\'s RM / km against the typical one, and one line on how it was measured',
      'function kmStatsHtml(M,v,B)' in ja and 'Last quote · RM / km' in ja and 'Last invoice · RM / km' in ja and 'function kmCaption(M,v,B)' in ja and 'function kmTableView(M,B)' in ja)
check('a quantity typed in "Qty" does not redraw the chart under the next click', 'if(v>0&&v!==S.qty){S.qty=v;paintLeft();paintRight()}' in ja)

# ── three slips put right ───────────────────────────────────────────────────────────────────────────────────────
blank = q[q.index('async function qtCreateBlank(btn){'):][:1200]
check('a new blank job keeps its Term and Date (1C69 had left them behind a comment)',
      re.search(r"d\.meta\.origin=o;\}d\.meta\.term=\(\$\('#qtBTerm'\)", blank) and "// 1C69: Origin is asked tood.meta.term" not in q)
hc = read('web/bm_history_chart.js')
check('the price history chart keeps the supplier picked before a switch (1C67 had the line behind a comment)',
      'stays pickedif(prefer)' not in hc and re.search(r'stays picked\n\s*if\(prefer\)\{', hc))
import workorders
check('the work-order list snapshot moves on with its summary (1C69 added the route without moving it)',
      workorders.INDEX_KEY == 'work_orders_index_1c70')

# no comment anywhere in the pages swallows code after it (the slip above, searched for in every script)
bad = []
for p in sorted((ROOT / 'web').glob('*.js')):
    for i, line in enumerate(p.read_text(encoding='utf-8', errors='ignore').splitlines(), 1):
        for m in re.finditer(r'(?<![:\'"\\/])//(?!/)[^\n]*', line):
            rest = m.group(0)
            if re.search(r'[a-z](if|const|let|return)\s*\(|[a-z](const|let)\s+\w+\s*=|[a-z][\w$]*\.[\w$]+\s*=[^=]', rest) and re.search(r'[;{}]', rest):
                bad.append('%s:%d' % (p.name, i))
                break
# one old line in AI Verification (since 1C26) — its values are set again when the page draws (render()), nothing is lost
_old = next(i for i, l in enumerate((ROOT / 'web' / 'invoice_workbench.js').read_text(encoding='utf-8').splitlines(), 1) if l.startswith(' doc.shipment=doc.shipment||uniform('))
check('no other script line has code hidden behind a comment', bad == ['invoice_workbench.js:%d' % _old], bad)

# ── jobs: wording, the start dialog ──────────────────────────────────────────────────────────────────────────────
tr = read('web/trip_requests.js')
check('Request and Work Orders say "job" for our own document', 'Logistics answers it with a job; the approved job becomes a work' in tr
      and 'check the rates, then create the job' in tr and 'Made by itself when the job was approved' in wo)
src = read('backend/workorders.py')
check('the work order made from a job says so (notes, discount line, errors)', "'notes': 'Based on job %s%s.'" in src and "(number or 'the job')" in src
      and 'a work order is made from a job the manager has approved' in src)
check('start dialog: Project No. · Customer · Origin → Destination on one row', '.qt-grid.qs-grid.qs-project{grid-template-columns:repeat(4,minmax(0,1fr))!important}' in read('web/jobs_1c69.css'))
check('worksheet toolbar: the Ex Rate box takes its own width, the buttons the rest',
      '#quoteEditor #worksheetPanel:not(.worksheet-expanded)>.worksheet-toolbar{grid-template-columns:auto minmax(0,1fr)}' in read('web/jobs_1c69.css'))

# ── Journey: the search reads routes and dates (asked in 1C69 for every page, Journey included) ─────────────────────
idx = read('web/index.html')
check('Journey loads the route / date search before its own script',
      re.search(r'bm_smart_search\.js\?v=1C[78]', idx).start() < idx.index('const RECORDS=') and idx.index('bm_journey_search.js?v=1C7') < idx.index('const RECORDS='))   # 1C71: newer stamps
check('… the fee records, the Data table and Insights use it (the shared filter), the old search for the words left',
      'BMJourneySearch.test(r,S.search,bmDetailSearch)' in idx and 'BMJourneySearch.words(S.search)' in idx)
check('… Manage fees too', 'BMJourneySearch.test(r,q,mgText)' in idx)
check('… the Filters on bar shows Route · Dates · Search, each × takes out only that part',
      "part.kind === 'route' ? 'Route' : part.kind === 'period' ? 'Dates' : part.kind === 'ignored' ? 'Left out' : 'Search'" in read('web/bm_filters_1c51.js')   # 1C71: + Left out
      and 'window.BMJourneySearch.without(s.value, part)' in read('web/bm_filters_1c51.js') and bool(re.search(r'bm_filters_1c51\.js\?v=1C[7-9]\d', idx)))
ss = read('web/bm_smart_search.js')
check('an invoice / job number with a year in it stays a number (INV-2026-001, QT-2026-03)',
      "(?:^|[\\s,;(])(?:in\\s+)?(20[1-3]\\d)(?=$|[\\s,;)])" in ss and "(?:^|[\\s,;(])(20\\d{2})-(\\d{2})(?=$|[\\s,;)])" in ss)
check('"B/L fee to Sibu": the left side that names no place is words, the route is "to Sibu" (every list)',
      "if(r.bare&&opt.places&&opt.places.length&&f&&!opt.places.some(p=>placeMatch(p,f))){lead=[lead,f].filter(Boolean).join(' ');f=''}" in ss)

# ── work orders: where each one has got to ───────────────────────────────────────────────────────────────────────
today = datetime.date(2026, 12, 10)
orders = [
    {'id': 'a', 'woNo': 'WO26-0001', 'status': 'Draft', 'createdAt': '2026-12-08T01:00:00+00:00', 'subtotal': 1000, 'currency': 'MYR', 'source': {'kind': 'quotation', 'id': 'q1', 'number': 'Q-1', 'supplierId': 's1'}},
    {'id': 'b', 'woNo': 'WO26-0002', 'status': 'Issued', 'issuedAt': '2026-11-28T01:00:00+00:00', 'subtotal': 1200, 'currency': 'MYR', 'source': {'kind': 'quotation', 'id': 'q2', 'number': 'Q-2', 'supplierId': 's1'}},
    {'id': 'c', 'woNo': 'WO26-0003', 'status': 'Issued', 'signed': True, 'signedAt': '2026-12-09T01:00:00+00:00', 'subtotal': 900, 'currency': 'MYR', 'source': {'kind': 'quotation', 'id': 'q3', 'number': 'Q-3', 'supplierId': 's2'}},
    {'id': 'd', 'woNo': 'WO26-0004', 'status': 'Issued', 'signed': True, 'subtotal': 800, 'currency': 'MYR', 'source': {'kind': 'quotation', 'id': 'q4', 'number': 'Q-4', 'supplierId': 's2'}},
    {'id': 'e', 'woNo': 'WO26-0005', 'status': 'Issued', 'signed': False, 'subtotal': 700, 'currency': 'MYR', 'source': {'kind': 'quotation', 'id': 'q5', 'number': 'Q-5', 'supplierId': 's1'}},
    {'id': 'f', 'woNo': 'WO26-0006', 'status': 'Issued', 'signed': True, 'subtotal': 600, 'currency': 'MYR', 'source': {'kind': 'quotation', 'id': 'q6', 'number': 'Q-6', 'supplierId': 's1'}},
    {'id': 'g', 'woNo': 'WO26-0007', 'status': 'Cancelled', 'subtotal': 500, 'currency': 'MYR'},
    {'id': 'h', 'woNo': 'WO26-0008', 'status': 'Issued', 'subtotal': 300, 'currency': 'USD', 'source': {'kind': 'quotation', 'id': 'q8', 'number': 'Q-8', 'supplierId': 's1'}},
]
quotes = [{'id': 'q%d' % i, 'quotationNumber': 'Q-%d' % i, 'status': 'Finalized'} for i in range(1, 9)]
templates = [{'id': 'q1', 'totals': {'suppliers': [{'id': 's1', 'name': 'Example Haulage', 'net': 1000, 'complete': True}]}},
             {'id': 'q2', 'totals': {'suppliers': [{'id': 's1', 'name': 'Example Haulage', 'net': 1000, 'complete': True}]}},
             {'id': 'q8', 'totals': {'suppliers': [{'id': 's1', 'name': 'Example Haulage', 'net': 1200, 'complete': True}]}}]
dls = [{'id': 'D4', 'no': 'DL-4', 'woNo': 'WO26-0004', 'status': 'On the way', 'date': '2026-12-09'},
       {'id': 'D5', 'no': 'DL-5', 'woNo': 'wo26 0005', 'status': 'Delivered', 'date': '2026-11-25', 'pod': True},
       {'id': 'D6', 'no': 'DL-6', 'woNo': 'WO26-0006', 'status': 'Delivered', 'date': '2026-11-01'},
       {'id': 'DX', 'no': 'DL-X', 'woNo': 'WO26-0003', 'status': 'Cancelled', 'date': '2026-12-01'},
       {'id': 'D9a', 'no': 'DL-9A', 'woNo': 'WO26-0009', 'status': 'Delivered', 'date': '2026-12-02'},
       {'id': 'D9b', 'no': 'DL-9B', 'woNo': 'WO26-0009', 'status': 'Planned', 'date': '2026-12-06'}]
orders.append({'id': 'i', 'woNo': 'WO26-0009', 'status': 'Issued', 'signed': True, 'subtotal': 400, 'currency': 'MYR'})
P = workorders.progress(orders, quotes, templates, dls, today=today)
st = {k: v['stage'] for k, v in P.items()}
check('stages: Draft · To sign · To deliver · On the road · Delivered · Cancelled',
      st == {'a': 'Draft', 'b': 'To sign', 'c': 'To deliver', 'd': 'On the road', 'e': 'Delivered', 'f': 'Delivered', 'g': 'Cancelled', 'h': 'To sign', 'i': 'On the road'}, st)
check('two lorries, one delivered: still on the road, days from the one still out', P['i']['stage'] == 'On the road' and P['i']['days'] == 4 and len(P['i']['deliveries']) == 2, P['i'])
check('… and the page says "1 of 2 delivered" and ticks Delivered only when every lorry has',
      "nd===dls.length" in wo and '${nd} of ${dls.length} delivered' in wo and 'dls.every(d=>DELIVERED.includes(d.status))' in wo)
check('how long it has waited (days since made, issued, signed, the lorry)', P['a']['days'] == 2 and P['b']['days'] == 12 and P['c']['days'] == 1 and P['d']['days'] == 1 and P['e']['days'] is None, {k: v['days'] for k, v in P.items()})
check('the work order against its job: + / − before SST, MYR only (another currency: not told)',
      P['a']['job']['diff'] == 0 and P['b']['job']['diff'] == 200 and P['h']['job']['diff'] is None and P['c']['job']['diff'] is None and P['b']['job']['number'] == 'Q-2', P['b'])
check('a cancelled delivery is not a lorry; the WO number is matched with or without spaces / dashes', P['c']['deliveries'] == [] and P['e']['deliveries'][0]['no'] == 'DL-5' and P['e']['deliveries'][0]['pod'] is True)
check('on the road or delivered without a signed copy is told', P['e']['unsigned'] is True and P['b']['unsigned'] is False and P['c']['unsigned'] is False and P['f']['unsigned'] is False)
check("the supplier's invoice stays off the work order (taken off on request in 1C66)",
      'invoices' not in P['f'] and 'data-wo-inv' not in wo and 'data-wo-chk' not in wo and 'invoices_brief' not in srv[srv.index('def _wo_progress'):][:900])

# what the work order says against what was approved in its job (pure: no database)
doc = {'id': str(uuid.uuid4()), 'quotationNumber': 'Q-77', 'managementDecision': {'status': 'Finalized'}, 'selectedSupplierId': 's1',
       'suppliers': [{'id': 's1', 'name': 'Example Haulage', 'discount': '50'}, {'id': 's2', 'name': 'Sample Freight'}],
       'sections': [{'id': 'x', 'name': 'Charges', 'rows': [
           {'id': 'r1', 'name': "20' Open Truck", 'bids': {'s1': {'rate': '1000', 'qty': '2', 'uom': 'TRIP'}, 's2': {'rate': '900', 'qty': '2', 'uom': 'TRIP'}}},
           {'id': 'r2', 'name': 'Customs clearance', 'bids': {'s1': {'rate': '300', 'qty': '1', 'uom': 'TRIP'}}},
           {'id': 'r3', 'name': 'B/L fee', 'bids': {'s1': {'rate': '80', 'qty': '1', 'uom': 'SET'}}}]}]}
# the work order as from_quotation() writes it (its lines, then the discount line) — built here without the database
lines, _ = workorders.quote_supplier_lines(doc, 's1')
made = {'header': {'currency': 'MYR'}, 'source': {'kind': 'quotation', 'id': doc['id'], 'number': 'Q-77', 'supplierId': 's1'},
        'lines': [{'description': l['description'], 'qty': l['qty'], 'uom': l['uom'], 'unitPrice': l['rate'], 'amount': round(l['qty'] * l['rate'], 2)} for l in lines]
                 + [{'description': 'Less discount (as quoted in Q-77)', 'qty': 1, 'uom': 'LOT', 'unitPrice': -50, 'amount': -50}]}
jc = workorders.job_check(made, doc)
check('a work order just made from the job is the same as approved', jc['diff'] == 0 and jc['lines'] == [] and jc['approved'] == 2330 and len(jc['approvedLines']) == 4, jc)
w2 = json.loads(json.dumps(made))
w2['lines'][0]['unitPrice'] = 1100; w2['lines'][0]['amount'] = 2200          # a rate changed
w2['lines'] = [l for l in w2['lines'] if not l['description'].startswith('B/L')]   # a line taken out
w2['lines'].append({'description': 'Waiting time', 'qty': 2, 'uom': 'HOUR', 'unitPrice': 50, 'amount': 100})   # one added
jc = workorders.job_check(w2, doc)
what = sorted((x['what'], x['description']) for x in jc['lines'])
check('changed, missing and added lines are told, with the difference before SST',
      what == [('added', 'Waiting time'), ('changed', "20' Open Truck"), ('missing', 'B/L fee')] and jc['diff'] == round(2200 + 300 - 50 + 100 - 2330, 2), (what, jc['diff']))
check('the discount line counts as approved', not any(x['description'].lower().startswith('less discount') for x in jc['lines']))

# the page
check('the list: a small overview (where they stand · issued per month · by supplier), click a stage to show those',
      'function overviewHtml(c)' in wo and 'function suppliersHtml()' in wo and "data-wo-stage=" in wo and "localStorage.setItem('bm_wo_ov'" in wo
      and "if(W.stage)t=t.filter(" in wo and '.wo-ov-grid{display:grid' in wocss)
check('each row: issued · signed · delivered · invoice dots, the stage and how long it has waited; "≠ job" when it differs',
      'function stageLine(o)' in wo and 'function diffChip(o)' in wo and '${diffChip(o)}</span>${stageLine(o)}' in wo)
check('the work order: one strip — job · work order (signed copy) · delivery — instead of four banners',
      'function progressHtml(w)' in wo and '${progressHtml(w)}${reviewHtml(w)}' in wo and 'data-wo-dl=' in wo and 'class="wo-source' not in wo and 'class="wo-state' not in wo)
check('"What differs" against the job, live while typing; a draft can take the approved rates back',
      'function jobDiff(w,jc)' in wo and 'function diffDialog()' in wo and 'function useApproved()' in wo and 'data-fixrates' in wo
      and 'paintProgress();   // 1C70' in wo)
check('the lorries come from the delivery index the server keeps until a delivery changes (Supabase egress), with status, date and proof of delivery',
      "('deliveries',lambda:__import__('deliveries').ref_index())" in srv and "'status': d.get('status') or 'Planned', 'date': d.get('date') or ''," in read('backend/deliveries.py'))
check('server: /progress for the list, the work order with its progress and its job check',
      "url=='/api/quotation-workorders/progress'" in srv and "out['jobCheck']=workorders.job_check(order," in srv and 'def _wo_progress(self,orders):' in srv)
check('items: one row each with the Excel form\'s columns, the headings once', 'const ITEMS_HEAD=' in wo and '<div class="wo-items grid">${ITEMS_HEAD}' in wo
      and '.wo-items.grid>.wo-ihead,.wo-items.grid>.wo-item{display:grid!important' in wocss and '@container woitems (max-width:980px)' in wocss)
check('the export has where each one is and against the job', "'Where it is'" in wo and "'Against the job'" in wo)
check('stamps move on', bool(re.search(r"const V='1C[7-9]\d'", read('web/workorder_view.js'))))   # 1C71: or later

# ── the database part (TEST database only) ──────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1' and os.environ.get('BM_TEST_SQLITE') and 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', ''):
    os.environ['BM_SERVERLESS'] = '1'
    import quotation_board as qb
    mgr = {'id': 2, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'manager@boilermech.test'}
    usr = {'id': 3, 'displayName': 'User QA', 'role': 'user', 'username': 'user@boilermech.test'}
    d = json.loads(json.dumps(doc)); d.pop('id'); d.pop('quotationNumber'); d.pop('managementDecision'); d.pop('selectedSupplierId')
    d['version'] = 59
    d['meta'] = {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE'}
    saved = qb.save_doc(d, actor=usr)
    qb.decision_action(saved['id'], 'finalize', supplier_id='s1', actor=mgr)
    r = workorders.ensure_from_quotation(qb.get_doc(saved['id']), mgr)
    wid = r['made']['id']
    s = next(o for o in workorders.list_orders() if o['id'] == wid)
    check('the list summary says made by the approval (and is read again after 1C70)', s['auto'] is True and s['signedAt'] == '' and 'cancelReason' in s)
    import quotation_templates
    P = workorders.progress([s], qb.list_docs(), quotation_templates.template_index().get('templates') or [], [])
    check('a work order made by the approval: Draft, the same as approved in its job', P[wid]['stage'] == 'Draft' and P[wid]['job']['diff'] == 0 and P[wid]['job']['status'] == 'Finalized', P[wid])
    workorders.issue(wid, mgr)
    s = next(o for o in workorders.list_orders() if o['id'] == wid)
    P = workorders.progress([s], qb.list_docs(), quotation_templates.template_index().get('templates') or [], [])
    check('issued, no signed copy yet: To sign', P[wid]['stage'] == 'To sign')
    full = workorders.get(wid)
    jc = workorders.job_check(full, qb.get_doc(saved['id'], include_source=False))
    check('the stored work order checked against the stored job', jc['diff'] == 0 and jc['job']['number'] == saved['quotationNumber'] and jc['job']['chosen'] is True, jc)
else:
    print('database part skipped (set BM_V157A_DB_TESTS=1 with a TEST database)')

print('%d checks passed' % passed)
