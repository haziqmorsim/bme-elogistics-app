"""1C86 · lorry invoices in Invoice Intelligence (synthetic pages only — Example places, made-up DO numbers and plates):
a PDF with the invoice and its quotation / delivery orders / PR / checklists keeps only the invoice; a charge printed
under a trip is a fee of its own; a haulier's trip row gives its route, DOs, date and plate; a year-first date is read right;
a trip's journey stage comes from its two ends; a trip takes the project of its own delivery order in the same PDF;
two clearly printed invoices whose numbers differ in one look-alike digit stay two."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
import invoice_scanner as I  # noqa: E402
import nhs_trip_rows as N  # noqa: E402
import load2go_rows as L  # noqa: E402
import fee_codes as FC  # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


# ── 1 · not every page of the upload is an invoice ───────────────────────────────────────────────────────────────
QUOTE = """EXAMPLE HAULAGE SDN BHD
No. 1, Jalan Contoh, Example Town
To Quotation
Boilermech Sdn Bhd Date : 13-08-2026
Ref No : EH26-M001
No. Description Type of Lorry Qty. Unit Unit Rate (RM) Total (RM)
a) 40 ft, below 22T 1 Trip 1,450.00 1,450.00"""
DO_PAGE = """BOILERMECH SDN. BHD.
DELIVERY ORDER
NO : A 90001
Delivered to : Example Site
Date : 5/11/2026
Project : PB1234
1 Example cargo 3 UNIT"""
PR = """Example Company
PURCHASE REQUISITION   Doc. : FM-PR
Project No. PB1234   Qty 1   Unit price 1,200.00"""
CHECKLIST = """PROJECT NO. :   PB1234   Estimates measurement:   DESTINATION FROM :   Example Site
BOILER NO. :   Estimate weight:   DESTINATION TO :
CUSTOMER :   EXAMPLE CO
TRANSPORTER :   Example Haulage
DO NO : A 90001
5 TON (20FT)   1   1,300.00"""
INVOICE = """EXAMPLE HAULAGE SDN BHD
INVOICE
INVOICE NO : EH-0016
DATE : 30-Nov-26
NO. Description Qty Unit price (RM) Amount (RM)
1 Example Site to Example Town Date : 05/11/2026 1 RM 1,100.00 RM 1,100.00"""
JOB = """EXAMPLE HAULAGE
Delivery / Job Report
Date: 12 October 2026 (Monday, Loading)
Photo 1: loading at the factory"""
for text, kind in ((QUOTE, 'QUOTATION'), (DO_PAGE, 'DELIVERY ORDER'), (PR, 'PURCHASE REQUISITION'), (CHECKLIST, 'LORRY CHECKLIST'),
                   (JOB, 'JOB REPORT'), ('RETURN NOTE\nSITE : PB1234', 'RETURN NOTE'), ('Example Co\nGoods Returned Voucher\nGRV No.', 'GOODS RETURNED VOUCHER')):
    check('not an invoice: ' + kind, I.other_document_page(text) == kind, I.other_document_page(text))
check('an invoice page stays an invoice (even with "DO No" and "INVOICE CERTIFICATION" on it)',
      I.other_document_page(INVOICE + '\nDO No : A 90001\nINVOICE CERTIFICATION\nPO NO.') == '' and I.has_invoice_title(INVOICE))
check('a tax invoice that mentions its quotation stays an invoice', I.other_document_page('EXAMPLE CO\nTAX INVOICE\nInvoice No: X-1\nQuotation ref: Q-9') == '')
check('a quotation\'s rates never become fees: the page is excluded before grouping', "parsed['excludedFromImport']=True\n    parsed['otherDocument']=_kind" in (APP / 'backend' / 'invoice_scanner.py').read_text(encoding='utf-8'))

# ── 2 · NHS-style trips: a charge under a trip, a return, two DOs ────────────────────────────────────────────────
NHS_TEXT = """NO.   Description   Qty   Unit price (RM)   Amount (RM)
1   Example Site to Example Town   Date : 05/11/2026   1   RM 1,100.00   RM 1,100.00
DO No : A 90001, DO0000/024
Lorry No : ABC1234 (5T)
Additional charge   1   RM 100.00   RM 100.00
Pick Up point (Subang)
2   Example Town to Subang (Return)   Date : 06/11/2026   1   RM 500.00   RM 500.00
DO No : RETURN NOTE
Lorry No : ABC1234 (5T)
3   Subang to Example Port   Date : 07/11/2026   1   RM 720.00   RM 720.00
DO No : A 90002
Lorry No : XYZ987 (3T)
Subtotal (RM)   2,420.00"""
rows = N.extract(NHS_TEXT.splitlines(), 1, I.ddmmyyyy, 'svc')
check('the charge printed under trip 1 is a fee of its own (it was dropped: the rows never added up)',
      len(rows) == 4 and rows[1].get('subLine') and rows[1]['netRM'] == 100.0 and 'Pick Up point (Subang)' in rows[1]['description'], [(r['description'], r['netRM']) for r in rows])
check('the rows add up to the printed subtotal', abs(sum(r['netRM'] for r in rows) - 2420) < .01)
check('"(Return)" is not part of the place; the trip says it is a return', rows[2]['dest'] == 'Subang' and rows[2]['returnTrip'] and '(return)' in rows[2]['description'])
check('two DO numbers on one line are not "unclear characters"', rows[0]['deliveryOrderRefs'] == 'A 90001, DO0000/024' and not any('unclear' in w for w in rows[0]['warnings']))
check('the charge keeps its trip\'s route, date, DOs and lorry', rows[1]['origin'] == 'Example Site' and rows[1]['serviceDate'] == '05/11/2026' and rows[1]['vehicleRegistration'] == 'ABC1234')
check('the numbered-trip score ignores the charge rows', N.score({'fees': rows, 'summary': {'netRM': 2420.0}})[0])

# ── 3 · the haulier's trip rows (route, DOs, job, date, plate) ───────────────────────────────────────────────────────────────────────────────────────────
L2G = """EXAMPLE HAULAGE
BOILERMECH SDN BHD   INVOICE
NO.   I-S2026/90118
DATE   2026-12-10
ITEM NO.   DESCRIPTION   QTY   UOM   U. PRICE   DISC   AMOUNT (RM)
1   From Example Port to Example Site,(Drop offs: 1) Cargo   1   TRIP   1,700.00      1,700.00
DO No: DO0000/129, XX-90994, Job: J-00470
Date: 30-11-2026, Plate no: ABC3777
Total weight: 20.00 ton
2   Additional Charges   1   TRIP   150.00      150.00
(Pickup Point: Example Town)
3   From Example Site to Subang Jaya, Cargo Pagar DO No:GOOD RETURN VOUCHER, Job: J-00049 Date: 17-11-2026, Plate no: XYZ1866 Total weight: 3.00 ton   1   TRIP   1,000.00      1,000.00
INVOICE CERTIFICATION
SUB-TOTAL   2,850.00"""
lines = L2G.splitlines()
check('the haulier\'s invoice number (I-S2026/…) read', I.detect_invoice_ref(lines, 'LOAD2GO')[0] == 'I-S2026/90118')
check('a year-first date is read as it is (2026-12-10 was read as 26/12/2010)', I.ddmmyyyy('DATE 2026-12-10') == '10/12/2026' and I.ddmmyyyy('Date : 05/11/2026') == '05/11/2026')
r = L.extract(lines, 1, I.ddmmyyyy, 'svc')
check('three rows: a trip, its pickup charge, a return trip printed on one line', len(r) == 3 and [x['netRM'] for x in r] == [1700.0, 150.0, 1000.0], [(x['description'], x['netRM']) for x in r])
check('the trip: route, DOs, job, date, plate, weight', r[0]['origin'] == 'Example Port' and r[0]['dest'] == 'Example Site' and r[0]['deliveryOrderRefs'] == 'DO0000/129, XX-90994'
      and r[0]['jobRef'] == 'J-00470' and r[0]['serviceDate'] == '30/11/2026' and r[0]['vehicleRegistration'] == 'ABC3777' and r[0]['tonnage'] == '20T', r[0])
check('the pickup charge belongs to the trip above it', r[1].get('tripExtra') and 'pickup point Example Town' in r[1]['description'] and r[1]['routeText'] == r[0]['routeText'])
check('a row printed on one line still gives its DO, date and plate', r[2]['deliveryOrderRefs'] == 'GOOD RETURN VOUCHER' and r[2]['serviceDate'] == '17/11/2026' and r[2]['vehicleRegistration'] == 'XYZ1866' and r[2]['returnTrip'])
check('a handwritten "+DO NO" note does not replace the printed DO line',
      L.extract("ITEM NO. DESCRIPTION QTY UOM U. PRICE DISC AMOUNT (RM)\n1 From Example Port to Example Site, 1 TRIP 1,750.00 1,750.00\n(Drop offs: 1) Cargo Pagar +DO NO : XX-\nDO No: A 90070, Job: J-00747 19908\nDate: 04-11-2026, Plate no: ABC7219".splitlines(), 1, I.ddmmyyyy, 's')[0]['deliveryOrderRefs'] == 'A 90070')
check('the haulier rows are kept (the generic reader no longer replaces them)', 'LOAD2GO' in I._V13_KNOWN)

# ── 4 · the journey stage of a lorry trip from its two ends ──────────────────────────────────────────────────────
def trip(o, d, **k):
    return dict({'tripDetails': True, 'origin': o, 'dest': d, 'code': '02B', 'routeText': o + ' → ' + d, 'deliveryOrderRefs': ''}, **k)


fees = [trip('Subang', 'Example Site'), dict(trip('Subang', 'Example Site'), tripDetails=False, tripExtra=True, code='02G'),
        trip('Example Site', 'Subang', returnTrip=True), trip('Example Town', 'Subang Jaya'), trip('Subang', 'Example Town', returnTrip=True),
        trip('Kg Baru Subang', 'Boilermech, Subang'), trip('Example Town', 'Example Site')]
FC._land_ends(fees)
check('factory → site 02B; its pickup charge the same; site → factory 02C; return to a supplier 02A; factory → factory 02E',
      [f['code'] for f in fees] == ['02B', '02B', '02C', '02C', '02A', '02E', '02B'], [f['code'] for f in fees])
check('a person\'s code is never changed', FC._land_ends([dict(trip('Example Site', 'Subang'), confirmed=True)]) == 0)

# ── 5 · the project of a trip from its delivery order in the same PDF ────────────────────────────────────────────
scan = {'_pageTexts': {1: L2G, 2: DO_PAGE, 3: CHECKLIST}, 'otherPages': [{'page': 2, 'kind': 'DELIVERY ORDER'}, {'page': 3, 'kind': 'LORRY CHECKLIST'}],
        'invoices': [{'fees': [dict(trip('Subang', 'Example Site'), deliveryOrderRefs='A 90001, DO0000/024', vehicleRegistration='ABC1'),
                               dict(trip('Example Site', 'Subang'), deliveryOrderRefs='RETURN NOTE', vehicleRegistration='ABC1'),
                               dict(trip('Subang', 'Example Port'), deliveryOrderRefs='A 99999', vehicleRegistration='XYZ1')]}]}
L.link_projects(scan)
fs = scan['invoices'][0]['fees']
check('a trip takes the project printed on its delivery order', fs[0].get('shipment') == 'PB1234' and 'check it' in fs[0]['warnings'][-1])
check('the lorry coming back takes the project of the trip before it', fs[1].get('shipment') == 'PB1234')
check('a trip whose DO is not in the PDF keeps no project (never guessed)', not fs[2].get('shipment'))
check('a project already on the fee is never replaced', (lambda s: (L.link_projects(s), s['invoices'][0]['fees'][0]['shipment'])[1])(
      {'_pageTexts': {2: DO_PAGE}, 'otherPages': [{'page': 2, 'kind': 'DELIVERY ORDER'}], 'invoices': [{'fees': [dict(trip('a', 'b'), deliveryOrderRefs='A 90001', shipment='MP0001')]}]}) == 'MP0001')

# ── 6 · two invoices a look-alike digit apart ────────────────────────────────────────────────────────────────────
a = {'summary': {'grossRM': 1802.0}, 'tableCheck': {'validated': True}}
b = {'summary': {'grossRM': 1961.0}, 'tableCheck': {'validated': True}}
check('two pages each adding up to their own printed total stay two invoices', I.two_whole_invoices(a, b) and not I.two_whole_invoices(a, {'summary': {}}))

# ── 7 · the review says which pages were left out ────────────────────────────────────────────────────────────────
wb = (APP / 'web' / 'invoice_workbench.js').read_text(encoding='utf-8')
check('Invoice Intelligence: the status line names the pages that are not invoices', 'function otherPagesNote(r)' in wb and '${otherPagesNote(scan)}' in wb)

# ── 8 · a lorry trip counts once, from its invoice ───────────────────────────────────────────────────────────────
import trip_history as TH  # noqa: E402
REG = [{'row_key': 'r1', 'source_sheet': 'Analysis', 'supplier': 'Example Haulage', 'project_no': 'PB1234', 'origin': 'PORT EXAMPLE', 'destination': 'EXAMPLE SITE, PAHANG',
        'delivery_date': '2026-11-04', 'invoice_rm': 1750.0, 'total_rm': 1855.0, 'invoice_no': '', 'do_no': ''},
       {'row_key': 'r2', 'source_sheet': 'Analysis', 'supplier': 'Example Haulage', 'project_no': 'PB1234', 'origin': 'EXAMPLE SITE, PAHANG', 'destination': 'SUBANG JAYA',
        'delivery_date': '2026-11-13', 'invoice_rm': 1200.0, 'invoice_no': '', 'do_no': ''},
       {'row_key': 'r3', 'source_sheet': 'Analysis', 'supplier': 'Example Haulage', 'project_no': 'PB1234', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE',
        'delivery_date': '2026-10-22', 'invoice_rm': 1900.0, 'invoice_no': 'EH-10075', 'do_no': ''},
       {'row_key': 'r4', 'source_sheet': 'Analysis', 'supplier': 'Other Lorry Co', 'project_no': 'PB1234', 'origin': 'SUBANG', 'destination': 'EXAMPLE PORT',
        'delivery_date': '2026-11-07', 'invoice_rm': 720.0, 'invoice_no': '', 'do_no': 'A 90002'}]
scan = {'invoices': [{'supplierShort': 'EXAMPLE HAULAGE', 'invoiceRef': 'EH-12101', 'fees': [
    dict(trip('Example Port', 'Example Site'), netRM=1750.0, serviceDate='05/11/2026'),
    dict(trip('Example Port', 'Example Site'), tripDetails=False, tripExtra=True, netRM=150.0, serviceDate='05/11/2026'),
    dict(trip('Example Site', 'Subang Jaya'), netRM=1000.0, serviceDate='17/11/2026'),
    dict(trip('Example Town', 'Example Site'), netRM=1900.0, serviceDate='23/10/2026'),
    dict(trip('Subang', 'Example Port'), netRM=720.0, serviceDate='07/11/2026', deliveryOrderRefs='A 90002'),
    dict(trip('Subang', 'Example Town'), netRM=500.0, serviceDate='08/11/2026', deliveryOrderRefs='RETURN NOTE')]}]}
TH.mark_scan(scan, REG)
fs = scan['invoices'][0]['fees']
check('the register row of the same trip is linked to the invoice line', fs[0].get('excelRowId') == TH.excel_id(REG[0]) and fs[0].get('excelRowSame') and 'PB1234' in fs[0]['excelRowNote'])
check('a charge under a trip is never linked (the register row is the trip)', not fs[1].get('excelRowId'))
check('the same trip with another amount: linked — the invoice amount is the one that counts', fs[2].get('excelRowId') == TH.excel_id(REG[1]) and not fs[2].get('excelRowSame') and 'RM 1200.00' in fs[2]['excelRowNote'])
check('a register row kept under another invoice number is never replaced', not fs[3].get('excelRowId'))
check('another haulier\'s trip is not this one; "RETURN NOTE" is not a DO number', not fs[4].get('excelRowId') and not fs[5].get('excelRowId') and TH.dos('RETURN NOTE') == set()
      and TH.dos('A 90001, DO0000/024') == {'A90001', 'DO0000024'})
check('nothing is held back: every invoice line is imported', not any(f.get('alreadyInHistory') or f.get('possiblyInHistory') for f in fs))
check('a register row of several trips (RM 5,700 for three lorries) is never replaced by one RM 1,900 trip', not TH.match(dict(trip('Example Town', 'Example Site'), netRM=1900.0, serviceDate='23/10/2026'), 'EXAMPLE HAULAGE', 'EH-1',
      [{'row_key': 'm', 'source_sheet': 'A', 'supplier': 'Example Haulage', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE', 'delivery_date': '2026-10-23', 'invoice_rm': 5700.0, 'invoice_no': ''}])[0])
_rows = [{'row_key': 'a', 'source_sheet': 'S', 'supplier': 'Example Haulage', 'origin': 'EXAMPLE TOWN', 'destination': 'PAHANG', 'delivery_date': '2026-11-03', 'invoice_rm': 1100.0, 'invoice_no': ''},
         {'row_key': 'b', 'source_sheet': 'S', 'supplier': 'Example Haulage', 'origin': 'SUBANG JAYA', 'destination': 'PAHANG', 'delivery_date': '2026-11-03', 'invoice_rm': 100.0, 'invoice_no': ''}]
_scan = {'invoices': [{'supplierShort': 'EXAMPLE HAULAGE', 'invoiceRef': 'X', 'fees': [dict(trip('Example Town', 'Example Site'), netRM=1100.0, serviceDate='05/11/2026'),
         dict(trip('Example Town', 'Example Site'), tripDetails=False, tripExtra=True, netRM=100.0, serviceDate='05/11/2026', description='Additional charge · Pick Up point (Subang)')]}]}
TH.mark_scan(_scan, _rows)
check('the register names the state, the invoice the town: one end, the amount and the date (±3 days) are enough', _scan['invoices'][0]['fees'][0].get('excelRowId') == TH.excel_id(_rows[0]))
check('a pickup charge the register keeps as a row of its own is linked to that row', _scan['invoices'][0]['fees'][1].get('excelRowId') == TH.excel_id(_rows[1]))
check('a register row is linked once only', (lambda s: (TH.mark_scan(s, REG[:1]), [bool(f.get('excelRowId')) for f in s['invoices'][0]['fees']])[1])(
      {'invoices': [{'supplierShort': 'EXAMPLE HAULAGE', 'invoiceRef': 'X', 'fees': [dict(trip('Example Port', 'Example Site'), netRM=1750.0, serviceDate='05/11/2026'),
                                                                                     dict(trip('Example Port', 'Example Site'), netRM=1750.0, serviceDate='05/11/2026')]}]}) == [True, False])
recs = [{'id': 10000001, 'isExcelSource': True, 'supplier': 'EXAMPLE', 'invoiceRef': 'EX0012', 'netRM': 2000.0, 'shipment': 'PB1234', 'sourcePages': 'Analysis · Row 9'},
        {'id': 10000002, 'isExcelSource': True, 'supplier': 'EXAMPLE', 'invoiceRef': '', 'netRM': 1200.0, 'shipment': 'PB1234', 'sourcePages': 'Analysis · Row 10'},
        {'id': 10000003, 'isExcelSource': True, 'supplier': 'EXAMPLE', 'invoiceRef': 'EX0099', 'netRM': 500.0, 'shipment': 'PB1234'},
        {'id': 2, 'supplier': 'EXAMPLE', 'invoiceRef': 'EX-0012', 'netRM': 2000.0, 'shipment': 'A 90001'},
        {'id': 3, 'supplier': 'EXAMPLE', 'invoiceRef': 'EH-1', 'netRM': 1000.0, 'shipment': 'PB1234', 'replacesExcelId': 10000002},
        {'id': 4, 'supplier': 'EXAMPLE', 'invoiceRef': 'EX-0012', 'netRM': 1130.0, 'shipment': 'PB1234'}]
out = TH.count_once(recs)
check('Journey: the Excel rows an invoice replaces are left out; the invoice lines stay', sorted(x['id'] for x in out) == [10000001, 10000002] and [r['id'] for r in recs] == [10000003, 2, 3, 4])
check('the invoice amount counts (RM 1,000, not the register\'s RM 1,200)', next(r for r in recs if r['id'] == 3)['netRM'] == 1000.0 and 'RM 1200.00' in next(r for r in recs if r['id'] == 3)['countedInHistory'])
check('an invoice line whose "project" is a DO number takes the register row\'s project', next(r for r in recs if r['id'] == 2)['shipment'] == 'PB1234' and next(r for r in recs if r['id'] == 2)['projectFromExcel'] == 'A 90001')
idx = (APP / 'web' / 'index.html').read_text(encoding='utf-8')
check('Journey page: the same count-once rule (twin of the server)', 'function bmCountOnce()' in idx and 'bmCountOnce();' in idx and 'r.countedInHistory' in idx and 'r.replacesExcelId' in idx)
check('Invoice Intelligence: the review says which Excel row the line replaces', 'function excelRowNote(f)' in wb and '${excelRowNote(f)}' in wb)
api = (APP / 'backend' / 'invoice_api.py').read_text(encoding='utf-8')
check('the import keeps the link to the Excel row', "record['replacesExcelId']=rec['replacesExcelId']" in api and "line.get('excelRowId')" in api)
check('the lorry stage codes 02A / 02C / 02E can be imported', 'fee_codes.LAND_NAMES.items()' in api)

# ── 9 · on the cloud host a one-page invoice is read by Claude too ───────────────────────────────────────────────
import scan_parts, ai_page_reader  # noqa: E402
_calls = []
_old_page, _old_en = scan_parts.page, ai_page_reader.enabled
scan_parts.page = lambda ref, p, ai=False: (_calls.append((p, ai)), {'page': p})[1]
ai_page_reader.enabled = lambda: True
scan_parts.pages('ref', [1]); one = list(_calls); _calls.clear()
scan_parts.pages('ref', [1, 2, 3]); three = sorted(_calls); _calls.clear()
ai_page_reader.enabled = lambda: False
scan_parts.pages('ref', [1]); off = list(_calls)
scan_parts.page, ai_page_reader.enabled = _old_page, _old_en
check('a one-page request is read by Claude (it was Tesseract only)', one == [(1, True)], one)
check('several pages still side by side by Claude; with the AI off, Tesseract', three == [(1, True), (2, True), (3, True)] and off == [(1, False)], (three, off))

# ── 10 · a trip's route is never "remembered" from another trip ──────────────────────────────────────────────────
import invoice_memory as IM  # noqa: E402
_mem = {'namesBySupplier': {'X': ['Land transport · Subang Jaya → Example Site · Cargo Pagar', 'Documentation fee', 'THC 20FT']}}
check('a route is never snapped to another trip\'s route of the same supplier', IM.fix_description('Land transport · Subang Jaya → Example Town · Cargo Pagar', 'X', _mem)[0].endswith('Example Town · Cargo Pagar'))
check('a number is never changed by the snap (THC 40FT stays)', IM.fix_description('THC 40FT', 'X', _mem)[0] == 'THC 40FT')
check('a spelling slip is still fixed (Documentaton fee → Documentation fee)', IM.fix_description('Documentaton fee', 'X', _mem)[0] == 'Documentation fee')
import re  # noqa: E402
for f in ('backend/load2go_rows.py', 'web/invoice_workbench.js', 'backend/nhs_trip_rows.py', 'backend/trip_history.py'):
    check(f + ': English only', not re.search(r'[\u3400-\u9fff]', (APP / f).read_text(encoding='utf-8')))
print('V1C86 LORRY TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
