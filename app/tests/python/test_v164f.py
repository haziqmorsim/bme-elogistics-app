"""V164F tests: supplier quotation read page by page (layout kept for the reviewer's screen),
plus the V164F screen wiring. Offline only (no database writes)."""
import io, os, re, sys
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


import quote_pages as qp
import supplier_document_import as sdi

# ── words → printed lines and cells
words = [(50, 100, 120, 110, 'Terminal'), (124, 100, 190, 110, 'handling'), (300, 100, 340, 110, '520.00'), (400, 101, 440, 111, '780.00'),
         (50, 130, 90, 140, 'B/L'), (94, 130, 120, 140, 'fee'), (300, 130, 340, 140, '150.00'),
         (50, 60, 120, 70, 'Description'), (300, 60, 330, 70, '20GP'), (400, 60, 430, 70, '40HC')]
L = qp.lines_from_words(words)
check('three lines, top to bottom', [len(l['cells']) for l in L] == [3, 3, 2], L)
check('a space keeps words in one cell', L[1]['cells'][0]['t'] == 'Terminal handling', L[1])
check('a wide gap starts a new cell', [c['t'] for c in L[1]['cells'][1:]] == ['520.00', '780.00'], L[1])
check('cell positions kept', L[1]['cells'][1]['x0'] == 300, L[1])
check('empty words', qp.lines_from_words([]) == [] and qp.lines_from_words([(0, 0, 1, 1, '  ')]) == [])

# ── sheets → the same shape
S = qp.sheet_pages([('Rates', [['Description', 'Unit', 'Rate (RM)'], ['THC', '20GP', '520'], ['', '', ''], ['B/L fee', 'BL', '150']])])
pg = S['pages'][0]
check('one page per sheet', S['pageCount'] == 1 and pg['sheet'] == 'Rates', S)
check('blank rows dropped', len(pg['lines']) == 3, pg)
check('one cell per column, ordered by column', [c['t'] for c in pg['lines'][1]['cells']] == ['THC', '20GP', '520'] and pg['lines'][1]['cells'][2]['x0'] > pg['lines'][1]['cells'][1]['x0'], pg)

# ── CSV upload with pages (single-supplier sheet)
csv_blob = 'Description,Unit,Rate\nOcean freight,20GP,USD 350\nTHC,20GP,450\n'.encode()
r = sdi.extract(csv_blob, 'abc.csv', store=False, with_pages=True)
check('csv pages returned', r.get('pages') and r['pages'][0]['lines'][1]['cells'][0]['t'] == 'Ocean freight', r)
r2 = sdi.extract(csv_blob, 'abc.csv', store=False)
check('supplier portal path unchanged (no pages)', 'pages' not in r2, list(r2))

# ── a real text PDF (generated) with pages
try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    have_rl = True
except Exception:
    have_rl = False
try:
    import pymupdf  # noqa: F401
    have_fitz = True
except Exception:
    have_fitz = False
if have_rl and have_fitz:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont('Helvetica-Bold', 12); c.drawString(50, 800, 'ACME FREIGHT SDN BHD')
    c.setFont('Helvetica', 10)
    c.drawString(50, 760, 'Description'); c.drawString(300, 760, '20GP'); c.drawString(400, 760, '40HC')
    c.drawString(50, 740, 'Terminal handling charges'); c.drawString(300, 740, '520.00'); c.drawString(400, 740, '780.00')
    c.drawString(50, 720, 'Documentation fee'); c.drawString(300, 720, '150.00')
    c.showPage()
    c.drawString(50, 800, 'Terms and conditions'); c.drawString(50, 780, 'Payment within 30 days.')
    c.save()
    r = sdi.extract(buf.getvalue(), 'acme.pdf', store=False, with_pages=True)
    check('pdf: two pages', r['kind'] == 'pdf' and r['pageCount'] == 2 and len(r['pages']) == 2, r)
    rows = [' | '.join(c['t'] for c in l['cells']) for l in r['pages'][0]['lines']]
    check('pdf: columns kept apart', 'Terminal handling charges | 520.00 | 780.00' in rows, rows)
    check('pdf: letterhead line read', any('ACME FREIGHT' in x for x in rows), rows)
    check('pdf: text pages are not OCR', not r['pages'][0]['ocr'], r['pages'][0])
    # an empty / image-only PDF without OCR gives a clear message
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4); c.showPage(); c.save()
    try:
        orig = qp._ocr_words
        qp._ocr_words = lambda page: []
        sdi.extract(buf.getvalue(), 'blank.pdf', store=False, with_pages=True)
        check('blank pdf rejected', False)
    except ValueError as e:
        check('blank pdf rejected with a clear message', 'empty' in str(e).lower() or 'paste the quote text' in str(e).lower(), e)
    finally:
        qp._ocr_words = orig
else:
    print('SKIP pdf checks (reportlab / PyMuPDF not installed)')

# ── wiring
srv = read('server.py')
check('workbench upload asks for pages', re.search(r"supplier-quote/extract.*?with_pages=True", srv, re.S) is not None)
html = read('web/quotation_workbench.html')
check('reader script loaded after the aligner', html.index('quote_aligner.js') < html.index('quote_doc_parser.js') < html.index('quotation_workbench.js'))
wb = read('web/quotation_workbench.js')
check('workbench reads the pages (1C23: best of several readings)', 'BMQuoteDoc.parse({pages:v.pages},opts)' in read('web/quotation_workbench.js') and 'qaBestReading(d.pages)' in read('web/quotation_workbench.js'))
for k in ('qaRenderDoc', 'qaAddIgnored', 'qaDocLines', 'qtyFromCargo', "d.kind!=='excel-comparison'"):
    check('workbench uses ' + k, k in wb)
check('Inclusive prices toolbar button removed', 'qiDetectBtn' not in read('web/quote_inclusions.js') and 'qi-detect-btn' not in read('web/quote_inclusions.css'))
check('inclusive chips kept', '+ incl.' in read('web/quote_inclusions.js') or 'incl.' in read('web/quote_inclusions.js'))
pages_css = read('web/bm_v164_pages.css')
check('quotation list scrolls sideways', re.search(r'\.library-list-scroller\{overflow-x:auto', pages_css) is not None and '.library-list-scroller{overflow:hidden}' not in pages_css)
m3 = read('web/insights_map3d.js')
check('map layers fold away', 'data-c="lyr"' in m3 and 'lyrOpen' in m3 and 'paintLayers' in m3)
idx = read('web/index.html')
check('cache versions bumped', re.search(r'quotation_workbench\.html\?v=(16[4-9][A-Z]|[1-9][A-Z])', idx) and re.search(r'insights_map3d\.js\?v=(164F|[1-9][A-Z])', idx))

print(f'V164F TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
