"""V1C22: invoice numbers in the shipped ledger match the printed supplier invoices.

Checks the correction table itself, that the ledger, the page copy and the legacy map carry the printed numbers,
that saved edits in app_state are corrected too, and that running the fix twice changes nothing.
"""
import copy
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import invoice_ref_fixes as F  # noqa: E402

P = Q = 0


def check(name, ok, info=''):
    global P, Q
    if ok:
        P += 1
    else:
        Q += 1
        print('FAIL', name, info)


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


ledger = json.loads(read('data/Audited_Fee_Data.json'))
page = read('data/bm_company_data.js')   # 1C26: the page records moved out of index.html
start = page.index('window.BM_RECORDS=') + len('window.BM_RECORDS=')
page_records = json.loads(page[start:page.index('];\n', start) + 1])
labels_at = page.index('window.BM_INVOICE_LABELS=') + len('window.BM_INVOICE_LABELS=')
labels = json.loads(page[labels_at:page.index('};', labels_at) + 1])
mapping = json.loads(read('data/invoice_number_mapping.json'))

wrong = set(F.FIXES)
check('no wrong number left in the ledger', not [r for r in ledger if r.get('invoiceRef') in wrong])
check('no wrong number left in the page copy', not [r for r in page_records if r.get('invoiceRef') in wrong])
check('legacy map carries printed numbers', not wrong & set(mapping.values()), mapping)
check('page labels carry printed numbers', not wrong & set(labels.values()), labels)
check('S13 is IVL-2609/134 (page 21), not the S07 number', mapping['S13'] == 'IVL-2609/134' == labels['S13'])
check('map and page labels agree', mapping == labels)

refs = {r['invoiceRef'] for r in ledger}
for old, (new, _) in F.FIXES.items():
    check('printed number present ' + new, new in refs)
check('ledger and page copy hold the same numbers', refs == {r['invoiceRef'] for r in page_records})
check('ledger and page copy hold the same dates',
      sorted((r['id'], r['invoiceRef'], r['invoiceDate']) for r in ledger)
      == sorted((r['id'], r['invoiceRef'], r['invoiceDate']) for r in page_records))

e = [r for r in ledger if r['invoiceRef'] == 'E67519IN']
check('E67519IN has 16 fee rows', len(e) == 16, len(e))
check('E67519IN BILL DATE 07/09/2026', all(r['invoiceDate'] == r['rawDate'] == '2026-09-07' for r in e))
check('E67519IN evidence text follows', all('2026-09-07' in r['sourceDateEvidence'] for r in e))
check('E67519IN anchor text follows',
      all('E67519IN' in r['shipmentAnchors']['shipmentAnchorEvidence'] for r in e if r.get('shipmentAnchors')))
check('no conflict note left', not [r for r in ledger if 'Invoice reference conflict' in str(r.get('auditNote'))])
fixed = [r for r in ledger if r.get('invoiceNumberReview') == F.REVIEW]
check('80 rows marked checked on the PDF (70 corrected + 10 confirmed)', len(fixed) == 80, len(fixed))
fixed = [r for r in fixed if r.get('excelInvoiceRef')]
check('70 corrected rows', len(fixed) == 70, len(fixed))
check('each keeps the Excel number for the record',
      all(r['excelInvoiceRef'] in wrong and r['excelInvoiceRef'] in r['invoiceAuditNote'] for r in fixed))
check('each note names the printed number', all(r['invoiceRef'] in r['invoiceAuditNote'] for r in fixed))
check('fix is idempotent on the ledger', sum(F.apply(copy.deepcopy(r)) for r in ledger) == 0)

# money is untouched: the corrected invoices still add up as before
sums = {}
for r in ledger:
    if r.get('invoiceNumberReview') == F.REVIEW:
        sums[r['invoiceRef']] = round(sums.get(r['invoiceRef'], 0) + float(r['netRM'] or 0), 2)
check('IVL-2609/125 NET', sums.get('IVL-2609/125') == 176754.0, sums.get('IVL-2609/125'))
check('ET2607/0705 NET 5300 + 540', sums.get('ET2607/0705') == 5840.0, sums.get('ET2607/0705'))
check('E67519IN NET', sums.get('E67519IN') == 19177.63, sums.get('E67519IN'))

# saved edits in app_state
state = {'overrides': {
    'a': {'invoiceRef': '1298701/N', 'auditNote': 'x | Invoice reference conflict: Excel 1298701/N; y'},
    'b': {'invoiceRef': 'E67519/N', 'invoiceDate': '2026-07-07', 'rawDate': '2026-07-07',
          'sourceDateEvidence': 'Printed invoice DATE: 2026-07-07',
          'shipmentAnchors': {'shipmentAnchorEvidence': 'p.38 / invoice E67519/N'}},
    'c': {'invoiceRef': 'QELF260800252', 'invoiceDate': '2026-07-07'},
    'd': 'not a record'},
    'archived': {'e': {'invoiceRef': 'IVL-2809/125'}}}
check('app_state: 3 records corrected', F.apply_state(state) == 3)
o = state['overrides']
check('override number', o['a']['invoiceRef'] == 'I29870IN' and o['a']['excelInvoiceRef'] == '1298701/N')
check('override conflict note dropped', o['a']['auditNote'] == 'x')
check('override date', o['b']['invoiceDate'] == o['b']['rawDate'] == '2026-09-07')
check('override evidence', o['b']['sourceDateEvidence'].endswith('2026-09-07')
      and 'E67519IN' in o['b']['shipmentAnchors']['shipmentAnchorEvidence'])
check('other invoices untouched', o['c'] == {'invoiceRef': 'QELF260800252', 'invoiceDate': '2026-07-07'})
check('archived corrected', state['archived']['e']['invoiceRef'] == 'IVL-2609/125')
check('second run changes nothing', F.apply_state(state) == 0)
s13 = {'overrides': {'x': {'invoiceRef': 'IVL-2609/124', 'legacyShipment': 'S13', 'invoiceNumberReview': 'EXCEL_VS_PREVIOUS_SOURCE_MISMATCH'},
                       'y': {'invoiceRef': 'IVL-2609/124', 'legacyShipment': 'S07'}}}
check('S13 edit saved under the old map is corrected', F.apply_state(s13) == 1
      and s13['overrides']['x']['invoiceRef'] == 'IVL-2609/134' and s13['overrides']['x']['invoiceNumberReview'] == F.REVIEW)
check('S07 keeps IVL-2609/124', s13['overrides']['y'] == {'invoiceRef': 'IVL-2609/124', 'legacyShipment': 'S07'})
check('odd state shapes', F.apply_state(None) == 0 and F.apply_state({'overrides': [{'invoiceRef': '129816/N'}]}) == 1)

# server and browser use the same table
js = read('web/project_filters.js')
table = json.loads(re.search(r"const REF_FIX=(\{.*?\});", js).group(1).replace("'", '"'))
check('browser table equals server table', table == {k: v[0] for k, v in F.FIXES.items()})
check('server applies it to app_state', 'invoice_ref_fixes.apply_state(state)' in read('server.py'))
check('page loads the new script', 'project_filters.js?v=1C22' in read('web/index.html'))

# ── OCR: invoice number vs date (synthetic numbers) ──
from collections import Counter  # noqa: E402
import header_fields as HF  # noqa: E402
import page_reread as PR  # noqa: E402

got = PR.number_settles_date('UNIMAJU', 'IVL-2605/031', '11/04/2026', Counter({'11/04/2026': 2, '11/05/2026': 2}), Counter())
check('tie between dates: the number\'s month wins', got and got[0] == '11/05/2026', got)
got = PR.number_settles_date('UNIMAJU', 'IVL-2605/031', '11/04/2026', Counter({'11/04/2026': 3, '11/05/2026': 2}), Counter())
check('no tie: the readings decide', got is None, got)
got = PR.number_settles_date('UNIMAJU', 'IVL-2605/031', '11/05/2026', Counter({'11/05/2026': 2, '11/04/2026': 2}), Counter())
check('tie already on the number\'s month: kept', got is None, got)
got = PR.number_settles_date('UNIMAJU', 'IVL-2603/031', '', Counter(), Counter({'17/03/2028': 3.5}))
check('impossible year fixed from the number', got and got[0] == '17/03/2026' and '2028' in got[1], got)
got = PR.number_settles_date('UNIMAJU', 'IVL-2603/031', '', Counter(), Counter({'17/03/2028': 1}))
check('one reading is not enough', got is None, got)
got = PR.number_settles_date('UNIMAJU', 'IVL-2603/031', '', Counter(), Counter({'17/03/2028': 2, '27/03/2028': 2}))
check('readings that disagree on the day: no fix', got is None, got)
got = PR.number_settles_date('UNIMAJU', 'IVL-2604/031', '', Counter(), Counter({'17/03/2028': 3}))
check('month differs from the number: no fix', got is None, got)
got = PR.number_settles_date('CNC', 'I50110IN', '', Counter(), Counter({'17/03/2028': 3}))
check('number without a year-month: no fix', got is None, got)


def inv(ref, date, short='CNC'):
    return {'supplierShort': short, 'invoiceRef': ref, 'invoiceDate': date}


docs = [inv('I50100IN', '02/03/2026'), inv('I50160IN', '20/03/2026'), inv('I50170IN', '30/03/2026'), inv('I50710IN', '05/03/2026')]
HF.series_check(docs)
check('series: the only look-alike that fits is used', docs[3]['invoiceRef'] == 'I50110IN', docs[3])
check('series: the change is explained', 'I50710IN' in docs[3]['ocrWarnings'][-1] and docs[3]['invoiceRefNeedsCheck'])
check('series: the others untouched', [d['invoiceRef'] for d in docs[:3]] == ['I50100IN', 'I50160IN', 'I50170IN']
      and not any(d.get('ocrWarnings') for d in docs[:3]))
docs = [inv('I50100IN', '02/03/2026'), inv('I59900IN', '30/03/2026'), inv('I59970IN', '05/03/2026')]
HF.series_check(docs)
check('series: several fits -> warning only', docs[2]['invoiceRef'] == 'I59970IN' and 'line up' in docs[2]['ocrWarnings'][-1], docs)
docs = [inv('I50100IN', '02/03/2026'), inv('I50770IN', '05/03/2026')]
check('series: too few invoices -> nothing', HF.series_check(docs) == 0 and not docs[1].get('ocrWarnings'))
docs = [inv('I50100IN', '02/03/2026'), inv('E50160IN', '20/03/2026'), inv('E50170IN', '30/03/2026'), inv('I50710IN', '05/03/2026')]
check('series: import and export numbers are separate series', HF.series_check(docs) == 0)
docs = [inv('IVL-2603/120', '24/03/2026', 'UNIMAJU'), inv('IVL-2603/125', '24/03/2026', 'UNIMAJU'),
        inv('IVL-2604/010', '02/04/2026', 'UNIMAJU'), inv('IVL-2602/140', '27/02/2026', 'UNIMAJU')]
check('series: monthly numbers compared within their month only', HF.series_check(docs) == 0)
docs = [inv('IVL-2603/120', '24/03/2026', 'UNIMAJU'), inv('IVL-2603/125', '24/03/2026', 'UNIMAJU'),
        inv('IVL-2603/130', '26/03/2026', 'UNIMAJU'), inv('IVL-2603/185', '20/03/2026', 'UNIMAJU')]
HF.series_check(docs)
check('series: same month, number too high for its date', docs[3]['invoiceRef'] == 'IVL-2603/105' or 'line up' in docs[3]['ocrWarnings'][-1], docs[3])
check('series: undated invoices are left alone', HF.series_check([inv('I50100IN', ''), inv('I50900IN', ''), inv('I50770IN', '')]) == 0)
# insurance debit note footer (synthetic amounts)
import ocr_rows as OR  # noqa: E402
import invoice_scanner as IS  # noqa: E402
foot = ['Additional Premium', '1,250.00', 'Premium Payable Excluding Service Tax 1,250.00',
        'Premium Subject to Service Tax at 8%', 'Service Tax Payable 100.00',
        'Total Premium Payable (including Service Tax and Stamp Duty) 1,350.00',
        'Total Amount Payable (including Service Tax and Stamp Duty) (Rounded) 1,350.00']
tot = OR.printed_totals(foot)
check('debit note: NET before tax is a printed total', 1250.0 in tot, tot)
check('debit note: NET + 8% tax = total is sure', 1250.0 in OR._SURE, OR._SURE)
summ = IS.invoice_summary(foot)
check('debit note: tax is the tax line, not the payable total', summ['sstRM'] == 100.0, summ)
check('service tax reg no. is not a tax amount',
      IS.invoice_summary(['Service Tax Reg No. : 12-3456', 'TOTAL 50.00'])['sstRM'] is None)
v46 = read('backend/v46_batch_ocr.py')
check('OCR page budget 150 s by default (was 40 s)', "BM_OCR_PAGE_SECONDS') or 150" in v46 and 'timeout=40)' not in v46)
check('a page that runs out of time is read again without the re-read', 'return run_page(temp_name, page_index, light=True, keep_other=keep_other)' in v46
      and "{'BM_NO_REREAD':'1'} if light" in v46)
check('the lighter reading is flagged for checking', 'read once at normal' in v46)
# section headings decide origin / destination codes (synthetic invoice)
import service_classifier as SC  # noqa: E402
sec_page = """No Description Qty UOM Amount
1 SEA FREIGHT 1 UNIT 1,000.00
2 BIL FEE* 1 SET 120.00
3 DOC FEE 1 SET 35.00
DESTINATION CHARGES: J
4 DOC FEE 1 SET 45.00
5 DIO FEE 1 SET 99.00
6 HANDLING 1 SET 77.00"""
fees = [{'description': d, 'code': c, 'netRM': n, 'rawText': r} for d, c, n, r in [
    ('SEA FREIGHT', '05A', 1000, '1 SEA FREIGHT 1 UNIT 1,000.00'), ('B/L FEE', '06A', 120, '2 BIL FEE* 1 SET 120.00'),
    ('DOC FEE', '04A', 35, '3 DOC FEE 1 SET 35.00'), ('DOC FEE', '04A', 45, '4 DOC FEE 1 SET 45.00'),
    ('D/O FEE', '06A', 99, '5 DIO FEE 1 SET 99.00'), ('HANDLING', '04B', 500, '6 HANDLING 1 SET 500,00')]]
SC.apply_sections({'fees': fees}, sec_page)
check('section: B/L above the destination heading is an export document fee', fees[1]['code'] == '04A', fees[1])
check('section: same fee name under the heading becomes destination', fees[2]['code'] == '04A' and fees[3]['code'] == '06A')
check('section: D/O stays 06A, handling becomes 06B', fees[4]['code'] == '06A' and fees[5]['code'] == '06B')
fees2 = [{'description': 'DOC FEE', 'code': '04A', 'netRM': 35, 'rawText': '1 DOC FEE 35.00'}]
check('section: rows without a printed number are left alone',
      SC.apply_sections({'fees': [dict(fees2[0], rawText='DOC FEE 35.00')]}, sec_page) == 0)
doc = {'fees': [{'description': 'DOC FEE', 'code': '04A', 'rawText': '4 DOC FEE 1 SET 45.00'},
                {'description': 'B/L FEE', 'code': '06A', 'rawText': '2 BIL FEE 1 SET 120.00'}],
       'sectionCuts': SC.section_cuts(sec_page)}
SC.fill({'invoices': [doc]}, {'06A': 'Import documents', '04A': 'Export documents'})
check('section: applied when the scan is finished', [f['code'] for f in doc['fees']] == ['06A', '04A']
      and doc['fees'][0]['service'] == 'Import documents', doc)
check('section: no heading, nothing changes', SC.apply_sections({'fees': fees2}, '1 DOC FEE 35.00') == 0 and fees2[0]['code'] == '04A')
api = read('backend/invoice_api.py')
check('import accepts every listed Service Code', 'from invoice_scanner import SERVICE as _service_list' in api)
check('FM numbers (year only) do not warn about the month', 'if len(yymm) == 4 and yymm[:2] == date[8:10]' in read('backend/page_reread.py'))
# Tesseract time limits scaled for slower computers (fake pytesseract, nothing is read)
import types, importlib  # noqa: E401,E402
_real = sys.modules.get('pytesseract')
fake = types.ModuleType('pytesseract')
seen = []
fake.image_to_string = lambda img, config='', timeout=0: seen.append(timeout) or 'x'
fake.image_to_data = lambda img, config='', output_type=None, timeout=0: seen.append(timeout) or {}
sys.modules['pytesseract'] = fake
os.environ['BM_OCR_TIMEOUT_FACTOR'] = '3'
import ocr_timeouts  # noqa: E402
importlib.reload(ocr_timeouts)
ocr_timeouts.install(); ocr_timeouts.install()
fake.image_to_string(None, timeout=8); fake.image_to_data(None, timeout=20); fake.image_to_string(None)
check('every Tesseract limit is 3x, once (installing twice does not make it 9x)', seen == [24, 60, 0], seen)
if _real is not None:
    sys.modules['pytesseract'] = _real
else:
    del sys.modules['pytesseract']
wb = read('web/invoice_workbench.js')
check('review shows number/date notes', 'function headerCheckMarkup' in wb and '${headerCheckMarkup(doc)}' in wb)
check('page loads the new workbench', re.search(r'invoice_workbench\.js\?v=1C2[2-9]', read('web/index.html')))

# live start-up: the ledger written to the database and saved edits read back are corrected
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import tempfile
    os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
    os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c22.sqlite')
    import server
    server.init_db()
    base = server.load_baseline_fees()
    check('database ledger has no wrong number', not [r for r in base if r.get('invoiceRef') in wrong])
    check('database ledger E67519IN date', {r['invoiceDate'] for r in base if r['invoiceRef'] == 'E67519IN'} == {'2026-09-07'})
    with server.db.connect(server.DB, timeout=15) as conn:
        rows = conn.execute("SELECT invoice_ref, invoice_date FROM baseline_fees WHERE invoice_ref LIKE 'E675%'").fetchall()
    check('database columns follow', rows and all(tuple(x) == ('E67519IN', '2026-09-07') for x in rows), rows)
    saved = {'version': 2, 'archived': {}, 'history': [], 'overrides': {
        '500': {'id': 500, 'invoiceRef': 'ET2607/D078', 'shipment': 'PB0876', 'basis': 'ACTUAL', 'netRM': 1}}}
    with server.db.connect(server.DB, timeout=15) as conn:
        conn.execute('DELETE FROM app_state')
        conn.execute('INSERT INTO app_state(id,payload,saved_at) VALUES (1,?,?)', (json.dumps(saved), '2026-12-01'))
    got = server.get_state()['overrides']['500']
    check('saved edit read back corrected', got['invoiceRef'] == 'ET2607/D079' and got['excelInvoiceRef'] == 'ET2607/D078', got)
else:
    print('database part skipped (set BM_V157A_DB_TESTS=1)')

print(f'V1C22 invoice refs: {P} passed, {Q} failed')
sys.exit(1 if Q else 0)
