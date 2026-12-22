"""1C39: Work Orders — the Excel import (a synthetic work order made here, no company document), numbers, totals,
the life of a work order (Draft → Issued → Revise → Issued … / Cancelled), the supplier memory and the settings.
The parts that write run against the TEST database only (BM_V157A_DB_TESTS=1)."""
import io, os, re, sys, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)

import workorders as WO
import openpyxl

# ── a synthetic Excel work order, laid out like the company form (letterhead, three blocks, item table, T & C) ──
def make_xlsx(revision=1):
    """The company form's grid: many narrow columns — labels, colons and values at fixed columns (1-based here)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    put = lambda r, c, v: ws.cell(row=r, column=c, value=v)
    put(3, 1, 'EXAMPLE ENGINEERING SDN BHD')
    put(4, 1, 'Lot 1, Jalan Contoh 2, 40000 Example Town, Selangor')
    put(5, 1, 'Tel No. : 0300000000')
    put(9, 32, 'WORK ORDER')
    left = [(13, 'Vendor No.', 'TC-X0001'), (15, 'Supplier', 'Example Fabricators'), (17, 'Address', 'No. 1 Jalan Satu'), (19, '', 'Example Town, 43000'),
            (31, 'GST Reg No.', '')]
    mid = [(13, 'Your Reference', ''), (15, 'Delivery Date', ''), (17, 'Ship To', 'Customer Site'), (19, 'Address', ''), (25, 'Attn.', 'Example Person'),
           (29, 'Tel No.', '012-000 0000'), (34, 'Fax No.', '')]
    right = [(13, 'PO No.', 'WO26-0007'), (14, 'Revision', str(revision)), (16, 'PO Date', '06-Oct-2026'), (18, 'PR/MR No', 'WR26/0001'),
             (20, 'Requestor', 'TESTER'), (22, 'Issued By', 'clerk'), (24, 'Currency', 'MYR'), (28, 'Payment Terms', '30D'), (33, 'Page', '1')]
    for (cols, block) in (((1, 4, 6), left), ((15, 19, 22), mid), ((32, 38, 40), right)):
        for r, label, value in block:
            if label:
                put(r, cols[0], label)
                put(r, cols[1], ':')
            if value:
                put(r, cols[2], value)
    hr = 41
    for c, v in ((1, 'NO.'), (3, 'ITEM CODE'), (8, 'DESCRIPTION'), (20, 'TAX CODE'), (24, 'TASK NO.'), (26, 'PROJ. NO.'), (29, 'UOM'), (34, 'QTY'), (36, 'UNIT PRICE'), (42, 'AMOUNT')):
        put(hr, c, v)
    put(43, 8, 'REVISION 1 : ADD PAYMENT TERM')
    items = [(1, 'To fabricate 2 sets of example frames', ['complete with supports', 'as per drawing'], 'SET', 2, 1500, 3000),
             (2, 'To supply and install example platform', [], 'LOT', 1, 4200.5, 4200.5)]
    r = 45
    for no, first, more, uom, qty, price, amt in items:
        for c, v in ((1, no), (3, '900001'), (8, first), (24, '47'), (26, 'PX0001'), (29, uom), (34, qty), (36, price), (42, amt)):
            put(r, c, v)
        r += 1
        for m in more:
            put(r, 8, m)
            r += 1
        r += 1
    put(r, 8, 'T & C :')
    put(r + 1, 8, '1. Example term one.')
    put(r + 2, 8, '2. Example term two.')
    put(r + 4, 3, 'Please state our PO No., WO No. & Project No. in your DO & Invoice')
    put(r + 6, 24, 'Total MYR Excl. GST')
    put(r + 6, 34, 3)
    put(r + 6, 42, 7200.5)
    put(r + 7, 34, 'SST Amount')
    put(r + 7, 42, 0)
    put(r + 8, 34, 'Total MYR Incl. GST')
    put(r + 8, 42, 7200.5)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

imp = WO.import_excel(make_xlsx(), 'example.xlsx')
d = imp['draft']
check('import: WO no., revision, date', d['woNo'] == 'WO26-0007' and d['revision'] == 1 and d['header']['poDate'] == '2026-10-06', (d['woNo'], d['revision'], d['header']['poDate']))
check('import: supplier block', d['header']['supplier'] == 'Example Fabricators' and d['header']['vendorNo'] == 'TC-X0001'
      and d['header']['address'].split('\n') == ['No. 1 Jalan Satu', 'Example Town, 43000'], d['header'])
check('import: delivery and order blocks', d['header']['shipTo'] == 'Customer Site' and d['header']['attn'] == 'Example Person'
      and d['header']['prNo'] == 'WR26/0001' and d['header']['requestor'] == 'TESTER' and d['header']['currency'] == 'MYR' and d['header']['paymentTerms'] == '30D', d['header'])
check('import: items with their description lines', len(d['lines']) == 2 and d['lines'][0]['description'].split('\n') == ['To fabricate 2 sets of example frames', 'complete with supports', 'as per drawing']
      and d['lines'][0]['projectNo'] == 'PX0001' and d['lines'][1]['uom'] == 'LOT', d['lines'])
check('import: note above the items and the terms', d['headNote'] == 'REVISION 1 : ADD PAYMENT TERM' and d['terms'].split('\n') == ['1. Example term one.', '2. Example term two.'], (d['headNote'], d['terms']))
check('import: letterhead and the printed total', imp['letterhead']['company'] == 'EXAMPLE ENGINEERING SDN BHD' and imp['printedTotal'] == 7200.5, imp['letterhead'])
norm = WO._normalise({**d, 'lines': d['lines']})
check('totals: amount = qty × unit price, sum and SST', norm['totals']['subtotal'] == 7200.5 and norm['totals']['total'] == 7200.5 and norm['totals']['qty'] == 3)
check('SST by percent', WO.totals({'lines': [{'amount': 1000, 'qty': 1}], 'sstMode': 'percent', 'sstPercent': 8})['total'] == 1080.0)
for bad, why in (({**d, 'header': {**d['header'], 'supplier': ''}}, 'supplier required'), ({**d, 'woNo': 'x'}, 'number format'),
                 ({**d, 'lines': [{'description': '', 'qty': 1, 'unitPrice': 2}]}, 'description required'), ({**d, 'lines': []}, 'an item required'),
                 ({**d, 'lines': [{'description': 'a', 'qty': 'abc'}]}, 'a number')):
    try:
        WO._normalise(bad)
        check('refused: ' + why, False)
    except ValueError:
        check('refused: ' + why, True)
try:
    WO.import_excel(b'not an excel file', 'x.txt')
    check('a file that is not Excel is refused', False)
except ValueError:
    check('a file that is not Excel is refused', True)

js = (ROOT / 'web' / 'workorders.js').read_text(encoding='utf-8')
check('page: list, form, import, print, revise, cancel, duplicate', all(x in js for x in ('function listHtml', 'function detailHtml', 'function importExcel', 'function printPages', "a==='revise'", "a==='cancel'", "a==='duplicate'")))
check('print: header on every page, Page n of N, totals and signatures under the last items (1D01: the terms after them)', 'Page ${k} of ${n}' in js and "${k===last?close:''}" in js and 'Authorized Signature' in js and 'REVISED' in js)
check('everything in English', not any('一' <= ch <= '鿿' for f in ('workorders.js', 'workorder_view.js', 'workorders.css') for ch in (ROOT / 'web' / f).read_text(encoding='utf-8')))
nav = (ROOT / 'web' / 'left_nav.js').read_text(encoding='utf-8')
check('Work Orders in WORKSPACE with a right of its own (1C95)', ("'supplier','workorder','delivery','packing'" in nav or "'supplier','workorder','delivery','lorry','packing'" in nav)   # 1C77: Lorry Quotes after Deliveries
      and "workorder:'workorder'" in nav)
src = (ROOT / 'server.py').read_text(encoding='utf-8')
check('editing needs Work Orders Edit', "Work Orders Edit access is required" in src and "access.allowed(user,'workorder','edit')" in src)

if os.environ.get('BM_V157A_DB_TESTS') != '1':
    print(f'V1C39 WORK ORDER TESTS: {passed} passed, {failed} failed (TEST database not enabled for the rest)')
    sys.exit(1 if failed else 0)

user = {'id': 9201, 'role': 'user', 'username': 'user@example.test', 'displayName': 'Test User'}
made = []
try:
    n0 = WO.next_number()
    check('numbers WO{yy}-{nnnn}', re.fullmatch(r'WO\d{2}-\d{4}', n0), n0)
    a = WO.save({**d, 'woNo': n0}, user)
    made.append(a['id'])
    check('saved as a draft, the Excel revision kept', a['status'] == 'Draft' and a['revision'] == 1 and a['totals']['total'] == 7200.5, (a['status'], a['revision']))
    check('the next number goes up', WO.next_number() != n0)
    try:
        WO.save({**d, 'woNo': n0}, user)
        check('the same number twice is refused', False)
    except WO.Conflict:
        check('the same number twice is refused', True)
    b = WO.save({**d, 'woNo': WO.next_number(), 'revision': 0}, user)
    made.append(b['id'])
    try:
        WO.save({**a, 'header': {**a['header'], 'tel': '1'}, 'updatedAt': '2000-01-01T00:00:00+00:00'}, user)
        check('an older copy cannot overwrite a newer save', False)
    except WO.Conflict:
        check('an older copy cannot overwrite a newer save', True)
    i = WO.issue(a['id'], user)
    check('issued and locked', i['status'] == 'Issued' and i['issuedAt'])
    try:
        WO.save({**i}, user)
        check('an issued work order is not changed', False)
    except WO.Conflict:
        check('an issued work order is not changed', True)
    try:
        WO.delete(a['id'], user)
        check('an issued work order is not deleted', False)
    except WO.Conflict:
        check('an issued work order is not deleted', True)
    r = WO.revise(a['id'], 'Add an example payment term', user)
    check('revise: revision + 1, back to draft, the issued copy kept', r['status'] == 'Draft' and r['revision'] == 2 and len(r['revisions']) == 1 and r['revisions'][0]['revision'] == 1)
    r2 = WO.save({**r, 'notes': 'Example milestone 50% / 50%'}, user)
    check('the revision is saved and keeps its number', r2['revision'] == 2 and r2['notes'].startswith('Example'))
    c = WO.cancel(a['id'], 'Example cancellation reason', user)
    check('cancelled with a reason', c['status'] == 'Cancelled' and c['cancelReason'])
    WO.delete(b['id'], user)
    made.remove(b['id'])
    check('a draft never issued is deleted', all(o['id'] != b['id'] for o in WO.list_orders()))
    v = next((x for x in WO.vendors() if x['supplier'] == 'Example Fabricators'), None)
    check('the supplier is remembered with its details', v and v['vendorNo'] == 'TC-X0001' and 'Example Town' in v['address'], v)
    old = WO.get_settings()
    try:
        s = WO.save_settings({'letterhead': imp['letterhead'], 'terms': imp['terms'], 'footerNote': 'Example note', 'itemCode': '900001', 'supplierAcceptance': False}, user)
        check('settings saved', s['letterhead']['company'] == 'EXAMPLE ENGINEERING SDN BHD' and WO.get_settings()['supplierAcceptance'] is False)
    finally:
        WO.save_settings(old, user)
finally:
    import db_backend as db
    with db.connect(WO.DB, timeout=10) as conn:
        for wid in made:
            conn.execute('DELETE FROM bm_work_orders WHERE id=?', (wid,))
        conn.commit()
print(f'V1C39 WORK ORDER TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
