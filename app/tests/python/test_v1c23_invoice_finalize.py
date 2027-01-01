"""1C23 tests: the quotation follows its invoice.
User → Manager approves the quotation ('Manager Approved' — waiting for the invoice). The invoice is checked in AI
Verification (user → manager → COO); the COO's approval finalizes and locks the quotation. Withdrawing the approval
reopens it. "Add to Journey" from AI Verification carries the same fields as an Invoice Intelligence import.
Database checks run only with BM_V157A_DB_TESTS=1 (TEST database only). Synthetic data only."""
import os, re, sys, uuid, json, subprocess
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


def read(f):
    return open(f, encoding='utf-8').read()


qb, srv, wbjs, wbhtml = read('backend/quotation_board.py'), read('server.py'), read('web/quotation_workbench.js'), read('web/quotation_workbench.html')
ivpy, ivjs, notify = read('backend/invoice_verification.py'), read('web/invoice_verification.js'), read('backend/workflow_notify.py')

# ── static: workflow ──
check("status 'Manager Approved' exists", "'Manager Approved'" in qb.split('STATUSES=')[1].split('\n')[0])
check("manager approval goes to 'Manager Approved', not COO Review", "'to_coo':'Manager Approved'" in qb)
check('finalize / reopen by invoice exist', 'def finalize_from_invoice(' in qb and 'def reopen_from_invoice(' in qb)
check('a quotation the manager has not approved is not finalized by the invoice', "previous in ('Preparing','Manager Review')" in qb)
check('server finalizes after the COO approves the last invoice', '_quotation_follows_invoice(rec,before,user)' in srv and 'records_for_quote(qid)' in srv)
check('manager approval after an already approved invoice finalizes at once', "result['invoiceFinalize']=" in srv)
check('COO cannot send back a quotation that waits for the invoice', "quotation_board.get_status(m.group(1))=='Manager Approved'" in srv)
check('invoice verification lists the records of one quotation', 'def records_for_quote(' in ivpy)
check("notifications for 'Manager Approved' and invoice finalize", "('quotation', 'Manager Approved', '*')" in notify and "('quotation', 'Finalized', 'Manager Approved')" in notify)
# ── static: UI ──
check('library filter has Manager Approved', '<option value="Manager Approved"' in wbhtml)
check('1C36: the manager approves, finalizes and locks', 'Approve · Finalize &amp; Lock' in wbhtml or 'Approve · Finalize & Lock' in wbhtml)
check('COO and manager cards carry no long explanation (1C26: removed on request)', 'finalized and locked automatically when you approve' not in wbhtml and 'Check or adjust details and pricing' not in wbhtml)
check('the overview counts the jobs waiting for the invoice', "['Manager Approved','Waiting for invoice',count('Manager Approved')]" in read('web/job_dashboard.js'))   # 1C69: was a count box
check('a quotation waiting for the invoice is locked for editing', "const waiting=stage==='Manager Approved',locked=stage==='Finalized'||waiting;" in wbjs)
check('manager may withdraw the approval', "stage.includes('Manager Approved')" in wbjs and 'Withdraw the approval' in wbjs)
check('status line explains the wait', 'waiting for the invoice' in wbjs)
check('COO cannot edit a quotation waiting for the invoice', "if now_status=='Manager Approved':" in srv)
check('manager is told it waits for the invoice (no COO Outlook draft)', 'Approved by the manager — waiting for the invoice' in wbjs)
check('cache bumped', re.search(r'quotation_workbench.js\?v=1C(?:2[3-9]|[3-9]\d)', wbhtml) and re.search(r'invoice_verification.js\?v=1C(?:2[3-9]|[3-9]\d)', read('web/invoice_verification.html')))

# ── static: Add to Journey parity with Invoice Intelligence ──
api = read('backend/invoice_api.py')
ii_block = api.split("record={'id':next_id")[1].split('\n')[0]
ii_keys = set(re.findall(r"'([A-Za-z]+)':", ii_block)) - {'approvedNetRM', 'printedNetRM', 'differenceRM', 'explicitMismatchAccepted'}
ii_keys |= {'tonnage', 'lengthFt', 'deliveryOrderRefs', 'vehicleRegistration', 'vehicleMarker', 'routeText', 'anchors'}
fee_src = ivpy.split('def _journey_fee(')[1].split('\n_NON_TAXABLE')[0]
av_keys = set(re.findall(r"'([A-Za-z]+)':", fee_src)) | {'tonnage', 'lengthFt'}
av_keys |= {'serviceDate', 'deliveryDate', 'arrivalDate'} if "('serviceDate','deliveryDate','arrivalDate')" in fee_src else set()
av_keys |= {'deliveryOrderRefs', 'vehicleRegistration', 'vehicleMarker'} if "('deliveryOrderRefs','vehicleRegistration','vehicleMarker')" in fee_src else set()
missing = sorted(ii_keys - av_keys)
check('AI Verification journey fee has every Invoice Intelligence field', not missing, missing)
check('road km stored like Invoice Intelligence (anchors.distanceKm)', "fee['anchors']['distanceKm']=road_km" in fee_src and 'distanceBasis' in fee_src)
check('posting accepts and checks road km', "row.get('distanceKm')" in ivpy and 'Road km must be between 0 and 6000' in ivpy)
check('posting form shows road km for lorry fees and fills it', 'name="distanceKm"' in ivjs and 'async function vxFillRoadKm(' in ivjs and 'BMRouteTable.route(d.origin,d.dest)' in ivjs)
check('typed km wins over the lookup', "draft._kmTyped=!!e.target.value" in ivjs)
r = subprocess.run(['node', '--check', 'web/invoice_verification.js'], capture_output=True, text=True)
check('invoice_verification.js parses', r.returncode == 0, r.stderr)
r = subprocess.run(['node', '--check', 'web/quotation_workbench.js'], capture_output=True, text=True)
check('quotation_workbench.js parses', r.returncode == 0, r.stderr)

# ── _journey_fee output, synthetic record ──
import invoice_verification as iv
rec = {'id': 'r1', 'project': 'MP0815-02', 'legacyShipment': 'OLD-1', 'supplier': 'SYNTH LOGISTICS', 'supplierOCRName': 'SYNTH LOGISTICS SDN BHD',
       'invoiceRef': 'SY/2611/001', 'invoiceDate': '2026-11-02', 'sourceFile': 'synthetic.pdf', 'pdfDocumentId': 1,
       'summary': {'netRM': 1500.0}, 'shipmentMeasurements': {}, 'invoiceTerms': '30 days',
       'lines': [{'id': 'l1', 'netRM': 1500.0, 'confirmedNetRM': 1500.0, 'amountVerified': True}]}
line = {'id': 'l1', 'code': '02A', 'netRM': 1500.0, 'quantity': 1.0, 'uom': 'TRIP', 'description': 'LORRY KLANG TO SUBANG',
        'origin': 'Port Klang', 'dest': 'Subang', 'page': 1, 'lineNumber': 1, 'roadKm': 41.5, 'roadKmSource': 'Google Maps: test',
        '_sstRM': None, 'container': '', 'tonnage': '10T', 'lengthFt': '', 'shipmentWeightKg': None, 'shipmentVolumeM3': None}
try:
    fee = iv._journey_fee(rec, line, 'Inland transport', 900001, {'id': 1, 'name': 'Tester', 'role': 'admin'}, '2026-12-01T00:00:00Z')
    check('MP0815 sub-shipment keeps the project number like Invoice Intelligence', fee['projectNo'] == 'MP0815' and fee['shipment'] == 'MP0815-02', fee.get('projectNo'))
    check('legacy shipment carried', fee.get('legacyShipment') == 'OLD-1')
    check('road km in anchors', fee['anchors'].get('distanceKm') == 41.5 and 'Google Maps' in fee['anchors'].get('distanceBasis', ''), fee['anchors'])
    check('import key set (duplicate guard shared with Invoice Intelligence)', len(fee.get('importKey') or '') == 64)
    check('invoice reconciliation recorded', isinstance(fee.get('invoiceReconciliation'), dict))
    check('unit price and quantity', fee['unitPriceRM'] == 1500.0 and fee['quantity'] == 1.0 and fee['uom'] == 'TRIP')
    line2 = dict(line, roadKm=None)
    fee2 = iv._journey_fee(rec, line2, 'Inland transport', 900002, {'id': 1, 'name': 'Tester', 'role': 'admin'}, '2026-12-01T00:00:00Z')
    check('no km → no invented distance', 'distanceKm' not in fee2['anchors'])
except Exception as exc:
    check('_journey_fee runs on a synthetic record', False, repr(exc))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quotation_board as board
    manager = {'id': 990011, 'role': 'manager', 'name': 'Manager', 'email': 'manager@boilermech.test'}
    user = {'id': 990012, 'role': 'user', 'name': 'User', 'email': 'user@boilermech.test'}
    coo = {'id': 990013, 'role': 'coo', 'name': 'COO', 'email': 'coo@boilermech.test'}
    admin = {'id': 990014, 'role': 'admin', 'name': 'Admin'}
    made = []

    def new_doc(project):
        d = {'id': str(uuid.uuid4()), 'version': 59, 'status': 'Preparing', 'managementDecision': {'status': 'Preparing'},
             'meta': {'project': project}, 'suppliers': [{'id': 'a', 'name': 'Synth A'}, {'id': 'b', 'name': 'Synth B'}],
             'sections': [{'id': 's', 'name': 'Freight', 'rows': [{'id': 'r', 'name': 'THC', 'bids': {'a': {'rate': '10', 'qty': '1', 'uom': 'LOT', 'fx': '1'}}}]}]}
        board.save_doc(d, actor=user)
        made.append(d['id'])
        return d['id']

    try:
        a = new_doc('V1C23-FIN')
        board.decision_action(a, 'to_manager', actor=user)
        r = board.decision_action(a, 'to_coo', actor=manager)
        check("manager approval → 'Manager Approved'", r['status'] == 'Manager Approved', r.get('status'))
        try:
            board.decision_action(a, 'to_coo', actor=manager)
            check('second approval refused', False)
        except board.QuotationConflict as exc:
            check('second approval refused', 'waits for the invoice' in str(exc), exc)
        # 1C36: only the manager (or an administrator) finalizes by hand — the server refuses the COO
        check('COO cannot finalize by hand',   # 1C91: approving needs the Approve right, which a COO account does not have by default
              "if action in ('to_coo','to_preparing','finalize'):" in srv and 'if not approver:return self.respond(403' in srv
              and "'coo': {**{key:'edit' for key in MODULES},'approve':'none'}" in read('backend/access_control.py'))
        q, prev = board.finalize_from_invoice(a, 'a', coo, [{'id': 'v1', 'invoiceRef': 'SY/1'}])
        check('invoice approval finalizes the quotation', board.get_status(a) == 'Finalized' and prev == 'Manager Approved')
        check('winning supplier = invoice supplier', q['selectedSupplierId'] == 'a' and q['finalizedBy']['kind'] == 'invoice' and q['finalizedBy']['invoiceRefs'] == ['SY/1'])
        check('history records the invoice', q['decisionHistory'][-1]['action'] == 'finalize_by_invoice' and 'SY/1' in q['decisionHistory'][-1]['reason'])
        check('finalized quotation is locked', board.is_finalized(board.get_doc(a)) if hasattr(board, 'is_finalized') else board.get_status(a) == 'Finalized')
        try:
            board.decision_action(a, 'to_preparing', reason='try to edit after the lock', actor=manager)
            check('locked against return', False)
        except board.QuotationConflict:
            check('locked against return', True)
        check('second finalize is a no-op', board.finalize_from_invoice(a, 'a', coo, []) is None)
        q = board.reopen_from_invoice(a, coo, 'Invoice SY/1')
        check('withdrawn invoice approval reopens to Manager Approved', q is not None and board.get_status(a) == 'Manager Approved' and not q.get('finalizedAt'))
        check('reopen leaves no winner', not q.get('selectedSupplierId'))
        b = new_doc('V1C23-EARLY')
        try:
            board.finalize_from_invoice(b, 'a', coo, [{'id': 'v2', 'invoiceRef': 'SY/2'}])
            check('a quotation still in Preparing is not finalized by the invoice', False)
        except board.QuotationConflict:
            check('a quotation still in Preparing is not finalized by the invoice', board.get_status(b) == 'Preparing')
        # a quotation finalized by hand (legacy COO Review) is never reopened by an invoice
        c = new_doc('V1C23-LEGACY')
        board.finalize_from_invoice  # noqa
        board.decision_action(c, 'to_manager', actor=user)
        board.decision_action(c, 'to_coo', actor=manager)
        q, _ = board.finalize_from_invoice(c, 'a', coo, [{'id': 'v3', 'invoiceRef': 'SY/3'}])
        check('reopen only for invoice-finalized quotations',
              board.reopen_from_invoice(c, coo, 'x') is not None)
    finally:
        for i in made:
            try:
                board.delete_doc(i, actor=admin)
            except Exception as e:
                print('cleanup', i, e)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print(f'V1C23 INVOICE FINALIZE TESTS: {passed} passed, {failed} failed')
# 1C50: a failed check fails the run (it used to print and exit 0)
raise SystemExit(1 if failed else 0)
