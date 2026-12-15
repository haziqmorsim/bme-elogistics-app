"""1C67: fewer things linked to each other and fewer knobs, and the bugs found on the way. Synthetic data only; the
database part runs only on the test database."""
import os
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


# 1C79: the "Price change vs earlier invoices & quotations" table was taken off the job page (asked) — these checks now
# make sure it stays gone; the earlier prices are still read for the supplier dashboard
RETIRED_1C79 = ['price change with nothing to compare: one line', 'Price change and History Graph: Same route / Any route', 'price change: the verdict words filter the table', 'price change: its last invoice and its last quotation both shown']


def _pc_gone():
    q = (APP / 'web' / 'quotation_workbench.js').read_text(encoding='utf-8')
    return 'PRICE CHANGE VS EARLIER' not in q and 'function pcDrawer(' not in q and "'/api/quotation-history/batch'" in q


def check(name, ok, info=''):
    global P, F
    if any(name.startswith(r) for r in RETIRED_1C79):
        ok = _pc_gone()
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


q = read('web/quotation_workbench.js')
qc = read('web/quotation_workbench.css')
tr = read('web/trip_requests.js')
dash = read('web/quote_dashboard.js')

# simpler
check('Request: no 5-step legend above the list (each request has its own chain)', 'class="tr-flow"' not in tr)
check('Request: no second "This trip already has …" banner with its own buttons — only a changed route is said', 'This trip already has' not in tr and 'The route was changed in' in tr)
check('Request: one short line under the title', 'Someone asks for a lorry. Answer it with a job' in tr)   # 1C69: our quotation is called a job
check('fee-by-fee chart: no options row (Compare / Bars / Order)', "st.group='fee';st.scale='own';st.sort='sheet';void bar;" in dash and 'host.append(bar)' not in dash)
check('price change with nothing to compare: one line, the explanation and the basis only when there is a comparison',
      "PC.collapsed||(fresh&&!rows.length)?''" in q and "(rows.length?`<p class=\"qx-pc-basis\">" in q and "No earlier price of these suppliers ${PC.any?'for these fees':'on this route'} yet" in q)
check('container plans: one line until needed; hidden on a locked quotation with none', 'const EQ_OPEN=new Set();' in q and '.supplier-equipment-panel.eq-shut #supplierEquipmentPlans' in qc)
check('jobs box: hidden unless the job already has several jobs or drops', "jp.hidden=m.jobs.length<2&&!m.stops.length" in q)   # 1C69: not wanted any more
check('locked quotation: editing tools hidden, not greyed', '#quoteEditor.management-locked :is([data-add-fee],#addSupplier' in qc)
check('final quotation: Approve, Send back and the reason box hidden', '#quoteEditor.qx-final #finalizeQuotation' in qc and "panel.classList.toggle('qx-final',stage==='Finalized')" in q)

# bugs
check('locked quotation: "Create work order", the price-change and fee-by-fee buttons and "From request" stay usable',
      "if(el.id==='createWorkOrder'||el.id==='exportExcel'||el.id==='qdJump'||" in q and "el.classList.contains('from-trip-link')" in q)   # 1C79: + Analysis (reads only)
check('admin: "Send Back for Revision" not offered on a finalized quotation (the server refuses it)',
      "(id==='returnPrepare'||id==='cooSendBack')?(!stage.includes('Finalized')&&" in q)
check('a button that cannot be pressed looks it', 'html:not(#v1c):not(#q67) body #approvalPanel button:disabled{opacity:.42!important' in qc)
check('no "chosen for you" text on an approved quotation', "why.textContent=locked&&!waiting?'':rec?" in q and "why.textContent=locked?'':rec?" in q)
check('old unsaved edits are not offered on an approved quotation', "if(!k||!k.doc||lockedNow||svContent(k.doc)===svContent(d))" in q)
check('the quotation price column does not break the list when no supplier has priced every fee', "const most=done.length?Math.max(...done.map(t=>t.priced||0)):0,thin=!!done.length&&done[0].priced<most;" in q)
wo = read('web/workorders.js')
check('work orders: made after the quotation — "From approved quotation" is the main button, a blank one says it was not quoted',
      'wo-btn primary lg" data-act="fromquote"' in wo and '<span>Blank work order</span>' in wo and 'Not made from a job' in wo)
check('fresh files', re.search(r"const V='1C(6[7-9]|[7-9]\d)'", read('web/request_view.js')) and re.search(r'quotation_workbench\.js\?v=1C(6[7-9]|[7-9]\d)', read('web/quotation_workbench.html')))   # 1C70: newer stamps

# mapping (1C67, from the user's quotation): POD / POL are the quotation's own places; the route first, the fee after it
import fee_map as fm
f = fm.classify('Ocean Freight From Pklg to POD')
check('"Ocean Freight From Pklg to POD": ocean freight from Port Klang, the destination left to the quotation', f[0] == ('OCEAN_FREIGHT',) and f[5] == 'PORT KLANG' and f[6] == '', f)
f = fm.classify('Port Klang to Bintulu ocean freight')
check('"Port Klang to Bintulu ocean freight": the fee at the end of the route is read', f[0] == ('OCEAN_FREIGHT',) and f[5] == 'PORT KLANG' and f[6] == 'BINTULU', f)
check('… but a company or place name ending in a fee word stays a place', fm.classify('Penang to Soon Hoe Packing')[0] == () and fm.classify('Subang to Klang Warehouse')[6] == 'KLANG WAREHOUSE')
check('"Freight surcharge" is a surcharge, not the freight; "OCR" is operation cost recovery',
      fm.classify('Freight surcharge')[0] == ('FREIGHT_RATE_SURCHARGE',) and fm.classify('OCR')[0] == ('COST_RECOVERY',))
check('the fees of the user\'s quotation are all read', all(fm.classify(n)[0] for n in ('LSF', 'Rate restoration (RR)', 'THC', 'Container Maintenance Cost', 'Bill of Lading/SMK/Telex',
      'Transportation to Tetangga Akrab', 'Fumigation', 'Insurance', 'Freight rate surcharge', 'Operation Cost Recovery Surchargers', 'LCL Handling Chargers', 'GRI', 'ECRS', 'Bunker surcharge')))

# same route or any route
import quotation_price_history as qh
rows = [{'id': '1', 'basis': 'ACTUAL', 'invoiceRef': 'INV-EX-1', 'invoiceDate': '2026-10-01', 'netRM': 240.0, 'quantity': 1, 'uom': 'CBM', 'supplier': 'Sample Freight',
         'description': 'Ocean freight', 'origin': 'Port Klang', 'dest': 'Kuching', 'verificationId': 'v1', 'auditStatus': 'FEE_LEVEL_VERIFIED', 'currency': 'MYR'},
        {'id': '2', 'basis': 'ACTUAL', 'invoiceRef': 'INV-EX-2', 'invoiceDate': '2026-11-01', 'netRM': 250.0, 'quantity': 1, 'uom': 'CBM', 'supplier': 'Sample Freight',
         'description': 'O/F', 'origin': 'Port Klang', 'dest': 'Example Port', 'verificationId': 'v2', 'auditStatus': 'FEE_LEVEL_VERIFIED', 'currency': 'MYR'},
        {'id': '3', 'basis': 'ACTUAL', 'invoiceRef': 'INV-EX-3', 'invoiceDate': '2026-11-02', 'netRM': 199.0, 'quantity': 1, 'uom': 'CBM', 'supplier': 'Example Shipping',
         'description': 'Ocean freight', 'origin': 'Port Klang', 'dest': 'Kuching', 'verificationId': 'v3', 'auditStatus': 'FEE_LEVEL_VERIFIED', 'currency': 'MYR'}]
ln = [{'key': 'k', 'fee': 'Ocean Freight From Pklg to POD', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'CBM'}]}]
same = qh.batch(rows, origin='Example Town', destination='Bintulu', lines=ln)['lines']['k']['suppliers']['s']
anyr = qh.batch(rows, origin='Example Town', destination='Bintulu', lines=ln, any_route=True)['lines']['k']['suppliers']['s']
check('same route: nothing on this route', not same['own'] and 'on this route' in same['why'], same)
check('any route: the same supplier\'s same fee on every route, newest first, each marked as another route; never another supplier',
      [x['invoice'] for x in anyr['own']] == ['INV-EX-2', 'INV-EX-1'] and all(x['sameRoute'] is False for x in anyr['own']), anyr['own'])
pod = qh.batch(rows, origin='Port Klang', destination='Example Port', lines=ln)['lines']['k']['suppliers']['s']
check('"… to POD" is compared on the quotation\'s own route (found nothing before)', [x['invoice'] for x in pod['own']] == ['INV-EX-2'], pod['own'])
srv = read('server.py')
check('the switch reaches the server (price change and history graph)', "any_route=req.get('anyRoute') is True" in srv and "any_route=g('anyRoute')=='1'" in srv)
check('Price change and History Graph: Same route / Any route', 'data-pc="route" data-v="any"' in q and "localStorage.setItem('bm-qx-pc-anyroute'" in q
      and "onRoute:(any,sup)=>{HG.any=any;HG.sup=sup||'';renderHistoryGraph()}" in q and 'data-route="any"' in read('web/bm_history_chart.js'))

check('quotation list: no Price column (not wanted); the phone cards follow the columns', 'libPrice(x)}</td>' not in q and 'quotation-price-heading' not in read('web/quotation_workbench.html')
      and 'tr.quotation-list-row>td:nth-child(5){grid-column:2;grid-row:1' in read('web/bm_mobile_frame.css'))
check('price change: the verdict words filter the table (higher / lower / same / to check)', 'function pcDir(v)' in q and 'data-pc="show"' in q and "PC.show===k" in q)
check('price change: its last invoice and its last quotation both shown', 'function pcAlt(v)' in q and 'qx-pc-alt' in q)
check('one-line check: invoices and quotations, same route or any route', "quotation_price_history.quote_rows(cost_history_entries(),val('docId')[:80])" in srv
      and 'id="historyRoute"' in read('web/quotation_workbench.html') and "history-kind ${r.kind==='quote'?'q':'i'}" in q)

# ── database (test database only): the delivery references are read again only when a delivery changes
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    import deliveries as dls
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    d = dls.save({'date': '2026-12-10', 'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'links': {'doNo': 'DO-EX-31415', 'woNo': 'WO26-0900'},
                  'vehicle': {'plate': 'JKL 2718'}}, mgr)
    idx = dls.ref_index()
    me = [r for r in idx if r['id'] == d['id']]
    check('reference index: number, DO, plate, work order', me and me[0]['doNos'] == ['DO-EX-31415'] and me[0]['plate'] == 'JKL 2718' and me[0]['woNo'] == 'WO26-0900', me)
    calls = []
    real = dls._conn

    class Spy:
        def __init__(self):
            self.c = real()

        def __enter__(self):
            self.cx = self.c.__enter__()
            outer = self

            class W:
                def execute(self, sql, *a):
                    calls.append(sql)
                    return outer.cx.execute(sql, *a)
            return W()

        def __exit__(self, *a):
            return self.c.__exit__(*a)
    dls._conn = Spy
    try:
        dls.ref_index()
        again = [c for c in calls if 'SELECT payload' in c]
        check('nothing changed: the deliveries are not read again (one small stamp query)', not again, calls)
        calls.clear()
    finally:
        dls._conn = real
    dls.save(dict(dls.get(d['id']), links={'doNo': 'DO-EX-27182', 'woNo': 'WO26-0900'}), mgr)
    me2 = [r for r in dls.ref_index() if r['id'] == d['id']]
    check('a delivery changed: read again', me2 and me2[0]['doNos'] == ['DO-EX-27182'], me2)
    found = dls.find_for_refs('TRANSPORT DO-EX-27182 EXAMPLE SITE')
    check('find_for_refs still finds the delivery by its DO, with its photos list', [x['id'] for x in found] == [d['id']] and 'podPhotos' in found[0], found)

print('V1C67 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
