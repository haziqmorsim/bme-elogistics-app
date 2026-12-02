"""V139B regression tests: supplier quotation intake from PDF/Excel, document submissions,
deployment origin checks. Run: python RUN_ALL_TESTS.py"""
import io, tempfile, pathlib, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '←', info)


import openpyxl
import supplier_document_import as sdi
sdi.SOURCE_DIR = pathlib.Path(tempfile.mkdtemp()) / 'src'

# ── generic single-supplier Excel quotation ──
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Quote'
for row in [['ABC Freight Sdn Bhd'], ['Quotation No:', 'QT-2026-118'], ['Date:', '12/11/2026'], ['Project:', 'MP0901'],
            ['Origin:', 'Subang'], ['Destination:', 'Port Klang'], [],
            ['No', 'Description', 'Container', 'Qty', 'UOM', 'Unit Price (RM)', 'Amount (RM)'],
            [1, 'Haulage Subang to Westport', '40HC', 2, 'TRIP', 850, 1700], [2, 'Bill of Lading fee', '', 1, 'SET', 250, 250],
            [3, 'Terminal handling charges', '40HC', 2, 'CONTAINER', 780, 1560], [None, 'Sub Total', None, None, None, None, 3510],
            [None, 'SST 6%', None, None, None, None, 210.6]]:
    ws.append(row)
buf = io.BytesIO(); wb.save(buf)
r = sdi.extract(buf.getvalue(), 'quote.xlsx'); d = r['drafts'][0]
check('excel: 3 fee lines, totals rows skipped', len(d['lines']) == 3, [l['description'] for l in d['lines']])
check('excel: meta read', (d['supplier'], d['quotationRef'], d['quotationDate'], d['project'], d['origin'], d['destination']) ==
      ('ABC Freight Sdn Bhd', 'QT-2026-118', '2026-11-12', 'MP0901', 'Subang', 'Port Klang'), d)
check('excel: total NET', d['totalNet'] == 3510.0, d['totalNet'])
check('excel: qty x rate', d['lines'][0]['quantity'] == 2 and d['lines'][0]['unitPrice'] == 850 and d['lines'][0]['total'] == 1700)
check('excel: stage suggested', all(l['stage'] for l in d['lines']), [l['stage'] for l in d['lines']])
check('excel: evidence row', d['lines'][1]['evidence'].endswith('row 10'), d['lines'][1]['evidence'])
check('source stored', sdi.source_path(r['source']['sha256'], r['source']['ext']).exists())

# printed total that disagrees with qty x rate is flagged, never silently trusted
wb = openpyxl.Workbook(); ws = wb.active
for row in [['Description', 'Qty', 'UOM', 'Rate', 'Amount'], ['Forwarding fee', 2, 'SET', 100, 250]]:
    ws.append(row)
buf = io.BytesIO(); wb.save(buf)
l = sdi.extract(buf.getvalue(), 'x.xlsx')['drafts'][0]['lines'][0]
check('mismatch flagged', l['total'] == 200 and any('differs' in w for w in l['warnings']), l)

# CSV
r = sdi.extract(b'Description,Qty,UOM,Rate,Amount\nForwarding fee,1,SET,120,120\nCustoms clearance,1,SET,300,300\nTotal,,,,420\n', 'q.csv')
check('csv: 2 lines', [x['description'] for x in r['drafts'][0]['lines']] == ['Forwarding fee', 'Customs clearance'])

# comparison workbook -> one draft per supplier
src = pathlib.Path('quotation_source_evidence/PB0931_original.xlsx')
if src.exists():
    r = sdi.extract(src.read_bytes(), src.name)
    check('comparison: one draft per supplier', r['kind'] == 'excel-comparison' and len(r['drafts']) == 3, (r['kind'], len(r['drafts'])))
    check('comparison: lines priced', all(x['pricedLines'] > 0 for x in r['drafts']))

# rejections
for blob, name, why in [(b'hello', 'a.txt', 'unsupported'), (b'', 'a.pdf', 'empty'), (b'\xd0\xcf\x11\xe0old', 'a.xls', 'old xls')]:
    try:
        sdi.extract(blob, name); check('reject ' + why, False)
    except ValueError:
        check('reject ' + why, True)

try:
    sdi.source_path('../../x', '.pdf'); check('path traversal refused', False)
except ValueError:
    check('path traversal refused', True)

# ── document submissions validate like form submissions ──
import quotation_portal as qp
doc = {'schema': 'boilermech-supplier-quotation-v1', 'intake': 'document', 'reviewerCheckedDocument': True,
       'sourceDocument': {'name': 'q.xlsx', 'sha256': 'a' * 64, 'ext': '.xlsx', 'size': 10},
       'supplier': 'ABC', 'project': 'MP0901', 'quotationRef': 'QT-1', 'quotationDate': '2026-11-12', 'customFields': [],
       'lines': [{'description': 'B/L fee', 'stage': '04', 'container': '', 'quantity': 1, 'uom': 'SET', 'unitPrice': 250, 'total': 250}]}
v = qp.validate(doc)
check('document intake accepted', v['intake'] == 'document' and v['sourceDocument']['sha256'] == 'a' * 64 and v['supplierSignatory'])
for bad, why in [(dict(doc, reviewerCheckedDocument=False), 'unchecked'), (dict(doc, sourceDocument=None), 'no source'),
                 (dict(doc, sourceDocument={'sha256': 'zz', 'ext': '.exe'}), 'bad source'),
                 (dict(doc, lines=[dict(doc['lines'][0], stage='')]), 'no stage'),
                 (dict(doc, lines=[dict(doc['lines'][0], total=999)]), 'bad total')]:
    try:
        qp.validate(bad); check('document refused: ' + why, False)
    except ValueError:
        check('document refused: ' + why, True)
form = dict(doc); form.pop('intake'); form.pop('sourceDocument'); form.pop('reviewerCheckedDocument')
try:
    qp.validate(form); check('form intake still needs supplier signatory', False)
except ValueError:
    check('form intake still needs supplier signatory', True)

# ── deployment: same-origin check ──
import importlib, os
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@x.supabase.co/postgres')
import server
H = lambda **h: {k.replace('_', '-'): v for k, v in h.items()}
check('origin: local ok', server._same_origin({'Origin': 'http://127.0.0.1:18765', 'Host': '127.0.0.1:18765'}))
check('origin: no origin header ok', server._same_origin({'Host': 'bm.example.com'}))
check('origin: same host ok', server._same_origin({'Origin': 'http://bm.example.com', 'Host': 'bm.example.com'}))
check('origin: foreign refused', not server._same_origin({'Origin': 'https://evil.example', 'Host': 'bm.example.com'}))
check('origin: lookalike refused', not server._same_origin({'Origin': 'http://bm.example.com.evil.io', 'Host': 'bm.example.com'}))
check('cookie flags default', server._cookie_flags({}) == '; HttpOnly; Path=/; SameSite=Strict')

print(f'\nV139B PYTHON TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
