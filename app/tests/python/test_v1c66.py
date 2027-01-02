"""1C66: AI Verification finds the quotation through our work order / the delivery printed on the invoice, never picks a
supplier that lost a finalized quotation, stops the same invoice being checked twice; the supplier's invoice joins the
Request chain, the work order and the delivery. Synthetic data only; the database part runs only on the test database."""
import os
import sys
import json
import uuid
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


vx = read('web/invoice_verification.js')
srv = read('server.py')
wo_js = read('web/workorders.js')
dl_js = read('web/deliveries.js')
tr_js = read('web/trip_requests.js')
nt_js = read('web/bm_notify.js')

# ── static ──────────────────────────────────────────────────────────────────────────────────────────────
check('the quotation pick reads the printed references and the DO numbers', 'function vxPickBody(inv)' in vx and 'printedRefs:(inv.printedRefs||[])' in vx
      and "deliveryOrderRefs:f.deliveryOrderRefs||''" in vx)
check('likely jobs are listed with why, one click to take one (1D85: nothing is taken by itself)', 'PK.first(state.quotes,{likely,' in vx and 'data-vp-job=' in read('web/invoice_pick.js') and 'class="why"' in read('web/invoice_pick.js') and 'vxAutoPick' not in vx)
check('the same invoice already being checked: shown after the scan, must be ticked to go on, sent to the server',
      'function vxDupHtml()' in vx and "duplicateOk:!!E('flowDupOk')?.checked" in vx and "'/api/invoice-verification/duplicates?'" in vx)
check('"Check the supplier\'s invoice" opens AI Verification with the quotation and supplier chosen (#check=)',
      'async function vxCheckFor(h)' in vx and "f.src=base+'#check='+quoteId+':'+supplierId" in nt_js)
check('server: duplicates route', "url=='/api/invoice-verification/duplicates'" in srv)
# the user did not want these three (1C66 review): no invoice box on the work order, no invoice bar on the delivery,
# no "Approved · no work order" figure on the quotation list
check('work order: no supplier\'s invoice box', 'invHtml' not in wo_js and 'data-wo-inv' not in wo_js and "url=='/api/invoice-verification/for-quote'" not in srv)
check('delivery: no "check the haulier\'s invoice" bar', 'invoiceBanner' not in dl_js and 'data-inv-check' not in dl_js)
check('request chain: the supplier\'s invoice step', "'Invoice checked'" in tr_js and 'data-chkinv' in tr_js and 'data-openinv' in tr_js)

qwb = read('web/quotation_workbench.js')
check('delivery from a work order: the quotation\'s route, cargo, request and the delivery date; a new work order is read again',
      'async function fillFromWo(b,woNo)' in dl_js and 'await loadLinks(true)' in dl_js)
check('quotation list: rates ending or ended; no "Approved · no work order"', "status==='~ending'" in qwb and 'ending:ratesEnding(x)' in qwb and "['~ending','Validity ending ≤ 7 days',all.filter(r=>r.ending).length]" in read('web/job_dashboard.js')   # 1C69: the overview counts them
      and '~nowo' not in qwb and '~nowo' not in read('web/quotation_workbench.html'))
check('the suggestion index is rebuilt for the new fields (finalized, winner)', "'quotation_suggest_index_1d85'" in read('backend/invoice_verification.py'))

# ── unit: company names compared as company names ──────────────────────────────────────────────────────
import invoice_verification as ivu
pairs_same = [('FM GLOBAL LOGISTICS (M) SDN BHD', 'FM GLOBAL'), ('Q EXPRESS LIE', 'Q EXPRESS LINE'), ('COMPLETE LOGISTIC SPECIALISTS SDN BHD', 'CLS'),
              ('VANGUARD LOGISTICS SERVICES SDN BHD', 'VANGUARD'), ('UNIMAJU SDN BHD', 'UNIMAJU'), ('S4MPLE FRE1GHT', 'Sample Freight'),
              ('SAMPLE FREIGHT SDN. BHD.', 'Sample Freight'), ('TTS LOGISTIC', 'TTS LOGISTICS')]
pairs_diff = [('SAMPLE FREIGHT SDN BHD', 'CNC FREIGHT SERVICES'), ('ENSIGN LOGISTICS SDN BHD', 'TTS LOGISTICS'), ('FREIGHT SERVICES SDN BHD', 'Sample Freight'),
              ('EXAMPLE HAULAGE SDN BHD', 'Sample Freight'), ('LUX LOGISTICS', 'TTS LOGISTICS')]
bad = [x for x in pairs_same if not ivu.supplier_name_matches(*x)] + [x for x in pairs_diff if ivu.supplier_name_matches(*x)]
check('company names: same company under its legal / short / misread name; two companies sharing "Freight" or "Logistics" are not one', not bad, bad)

# ── unit: the chain stage from the invoices ─────────────────────────────────────────────────────────────
import trip_requests as trq_
q = {'id': 'q1', 'quotationNumber': 'Q-9', 'status': 'Finalized', 'tripId': 't1', 'selectedSupplierId': 's2'}
trips = [{'id': 't1', 'tripNo': 'T-1', 'quotationId': 'q1'}]
dl = [{'id': 'd1', 'no': 'DL2612-001', 'status': 'Delivered', 'tripId': 't1'}]
c0 = trq_.chains(trips, [q], [], [], dl)['t1']
check('no access to AI Verification: no invoices in the chain (None), stage still Delivered', c0['invoices'] is None and c0['checkable'] is None and c0['stage'] == 'Delivered', c0)
c1 = trq_.chains(trips, [q], [], [], dl, [])['t1']
check('allowed, nothing checked yet: an empty list and the approved supplier to check', c1['invoices'] == [] and c1['checkable'] == {'quoteId': 'q1', 'supplierId': 's2'}, c1)
inv = [{'id': 'v1', 'quoteId': 'q1', 'supplierId': 's2', 'invoiceRef': 'INV-EX-0001', 'workflowStage': 'MANAGER_REVIEW', 'supplier': 'Sample Freight'}]
c2 = trq_.chains(trips, [q], [], [], dl, inv)['t1']
check('an invoice with the manager: listed, stage stays Delivered', c2['stage'] == 'Delivered' and c2['invoices'][0]['invoiceRef'] == 'INV-EX-0001', c2)
inv[0]['workflowStage'] = 'COO_APPROVED'
c3 = trq_.chains(trips, [q], [], [], dl, inv)['t1']
check('every invoice approved: Invoice checked', c3['stage'] == 'Invoice checked', c3)
c4 = trq_.chains(trips, [q], [], [], dl, inv + [{'id': 'v9', 'quoteId': 'other', 'workflowStage': 'USER_REVIEW'}])['t1']
check('another quotation\'s invoice is not counted', len(c4['invoices']) == 1 and c4['stage'] == 'Invoice checked', c4)

# ── database (test database only) ───────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'     # snapshot caches written at once, not by a background thread racing the next write
    import quotation_board as qb
    import workorders as wos
    import deliveries as dls
    import invoice_verification as iv
    import db_backend as db
    import payload_cache  # noqa: F401
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}

    def quote(project):
        s1, s2 = 'sup-' + uuid.uuid4().hex[:8], 'sup-' + uuid.uuid4().hex[:8]
        d = {'version': 59, 'meta': {'project': project, 'projectNo': project, 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE'},
             'suppliers': [{'id': s1, 'name': 'Example Haulage'}, {'id': s2, 'name': 'Sample Freight'}],
             'sections': [{'id': 's', 'name': 'Transport', 'rows': [
                 {'id': 'r1', 'name': 'Transport 10T 24ft', 'bids': {s1: {'rate': '1000', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}, s2: {'rate': '1200', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}},
                 {'id': 'r2', 'name': 'Loading charges', 'bids': {s1: {'rate': '150', 'qty': '1', 'uom': 'JOB', 'fx': '1'}, s2: {'rate': '180', 'qty': '1', 'uom': 'JOB', 'fx': '1'}}}]}]}
        return qb.save_doc(d, actor=usr), s1, s2

    # two quotations for the same kind of job with the same two suppliers: by fees and names alone it is a toss-up
    qa, a1, a2 = quote('PB1234')
    qbb, b1, b2 = quote('PB1235')
    fees = [{'description': 'Transport 10T 24ft', 'netRM': 1200, 'quantity': 1, 'uom': 'TRIP'}, {'description': 'Loading charges', 'netRM': 180, 'quantity': 1, 'uom': 'JOB'}]
    plain = iv.suggest_quotations({'supplier': 'SAMPLE FREIGHT SDN BHD', 'fees': fees})
    check('without our references the two quotations tie: not confident', not plain['confident'], plain['candidates'][:3])

    wo = wos.save({'woNo': wos.next_number(), 'autoNumber': True, 'header': {'supplier': 'Sample Freight', 'poDate': '2026-12-09'},
                   'lines': [{'description': 'Transport 10T 24ft', 'qty': '1', 'unitPrice': '1200'}],
                   'source': {'kind': 'quotation', 'id': qbb['id'], 'number': qbb['quotationNumber'], 'supplierId': b2}}, mgr)
    wos.issue(wo['id'], mgr)
    wono = wo['woNo']
    by_wo = iv.suggest_quotations({'supplier': 'SAMPLE FREIGHT SDN BHD', 'fees': fees, 'printedRefs': ['YOUR REF / PO: ' + wono]})
    top = by_wo['candidates'][0] if by_wo['candidates'] else {}
    check('our work order number printed on the invoice → that quotation and supplier, confidently', by_wo['confident'] and top.get('quotationId') == qbb['id']
          and top.get('supplierId') == b2 and top.get('workLink') and 'Work order ' + wono in top['reasons'][0], by_wo['candidates'][:2])
    spaced = iv.suggest_quotations({'supplier': 'S4MPLE FRE1GHT', 'fees': fees, 'printedRefs': ['P.O. ' + wono.replace('-', ' - ')]})
    check('… even when the supplier name is misread and the number spaced out', spaced['confident'] and spaced['candidates'][0]['quotationId'] == qbb['id'], spaced['candidates'][:2])

    # a DO on a fee row of a delivery made for the work order
    qc, c1s, c2s = quote('PB1236')
    wo2 = wos.save({'woNo': wos.next_number(), 'autoNumber': True, 'header': {'supplier': 'Example Haulage', 'poDate': '2026-12-09'},
                    'lines': [{'description': 'Transport', 'qty': '1', 'unitPrice': '1000'}],
                    'source': {'kind': 'quotation', 'id': qc['id'], 'number': qc['quotationNumber'], 'supplierId': c1s}}, mgr)
    wos.issue(wo2['id'], mgr)
    d = dls.save({'date': '2026-12-09', 'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'links': {'woId': wo2['id'], 'woNo': wo2['woNo'], 'doNo': 'DO-EX-77881'},
                  'vehicle': {'plate': 'ABC 1234'}}, mgr)
    by_do = iv.suggest_quotations({'supplier': 'EXAMPLE HAULAGE', 'fees': [dict(fees[0], netRM=1000, deliveryOrderRefs='DO-EX-77881')]})
    t2 = by_do['candidates'][0] if by_do['candidates'] else {}
    check('a DO on a fee row that is a delivery of the work order → its quotation', t2.get('quotationId') == qc['id'] and t2.get('supplierId') == c1s
          and t2.get('workLink') and 'DO DO-EX-77881' in t2['reasons'][0], by_do['candidates'][:2])
    by_plate = iv.work_links({'fees': [{'description': 'TRANSPORTATION 10T LORRY ABC 1234 EXAMPLE TOWN TO EXAMPLE SITE'}]})
    check('the lorry plate on a fee row, spaced as printed → the work order\'s quotation', (qc['id'], c1s) in by_plate and 'lorry ABC 1234' in by_plate[(qc['id'], c1s)], by_plate)
    noisy = iv.work_links({'fees': [{'description': 'Transport 10T', 'deliveryOrderRefs': ''}], 'printedRefs': ['Thank you for your business']})
    check('no reference on the invoice: nothing linked', noisy == {}, noisy)

    # a finalized quotation: only its approved supplier is offered
    qd, d1, d2 = quote('PB1237')
    qb.decision_action(qd['id'], 'finalize', supplier_id=d1, actor=mgr)
    fin = iv.suggest_quotations({'supplier': 'SAMPLE FREIGHT', 'fees': fees, 'projectCandidates': ['PB1237']})
    check('a supplier that lost a finalized quotation is never offered (it could not be checked against it)',
          not any(c['quotationId'] == qd['id'] and c['supplierId'] == d2 for c in fin['candidates']), fin['candidates'][:4])
    win = iv.suggest_quotations({'supplier': 'EXAMPLE HAULAGE', 'fees': [dict(fees[0], netRM=1000), dict(fees[1], netRM=150)], 'projectCandidates': ['PB1237']})
    w0 = next((c for c in win['candidates'] if c['quotationId'] == qd['id']), {})
    check('… and its approved supplier says so', w0.get('approved') and 'This supplier was approved on this quotation' in w0.get('reasons', []), win['candidates'][:3])

    # the same invoice of the same supplier under another quotation
    def put(quote_id, supplier_id, supplier, ref, stage='USER_REVIEW'):
        rid = str(uuid.uuid4())
        rec = {'id': rid, 'quoteId': quote_id, 'quotationNumber': 'Q-EX', 'supplierId': supplier_id, 'supplier': supplier, 'invoiceRef': ref,
               'supplierOCRName': supplier.upper() + ' SDN BHD', 'lines': [{'id': 'l1', 'netRM': 1200, 'status': 'Pending'}], 'workflowStage': stage, 'workflowVersion': 4,
               'createdAt': '2026-12-09T01:00:00+00:00', 'createdBy': 'User QA'}
        with db.connect(iv.DB, timeout=15) as conn:
            iv._table(conn)
            conn.execute('INSERT INTO bm_invoice_verifications(id,quote_id,invoice_ref,supplier_id,payload,created_at,updated_at) VALUES(?,?,?,?,?,?,?)',
                         (rid, quote_id, ref, supplier_id, json.dumps(rec), rec['createdAt'], rec['createdAt']))
            conn.commit()
        return rid
    r1 = put(qa['id'], a2, 'Sample Freight', 'INV-EX-4401')
    dup = iv.duplicates('inv-ex 4401', 'SAMPLE FREIGHT SDN. BHD.')
    check('same number (spacing and case aside) and the same supplier under another quotation: found', len(dup) == 1 and dup[0]['id'] == r1 and dup[0]['stage'] == 'USER_REVIEW', dup)
    check('another supplier\'s invoice with the same number is not a duplicate', iv.duplicates('INV-EX-4401', 'Example Haulage') == [])
    check('the review itself is not its own duplicate', iv.duplicates('INV-EX-4401', 'Sample Freight', exclude=r1) == [])
    sug = iv.suggest_quotations({'supplier': 'SAMPLE FREIGHT SDN BHD', 'invoiceRef': 'INV-EX-4401', 'fees': fees})
    check('the quotation pick also says the invoice is already being checked', [x['id'] for x in sug.get('duplicates') or []] == [r1], sug.get('duplicates'))

    # the chain, the work order and the delivery see the invoice
    put(qbb['id'], b2, 'Sample Freight', 'INV-EX-5501', 'COO_APPROVED')
    brief = [x for x in iv.invoices_brief() if x['quoteId'] == qbb['id']]
    check('invoices in short: quotation, supplier, number, stage, NET', len(brief) == 1 and brief[0]['supplierId'] == b2 and brief[0]['workflowStage'] == 'COO_APPROVED'
          and brief[0]['net'] == 1200, brief)

print('V1C66 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
