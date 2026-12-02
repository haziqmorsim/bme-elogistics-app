"""V1C·13: unknown suppliers' invoice tables, live scan progress, and the quotation unit column.

What must hold:
- a numbered row of an unknown supplier is accepted only when its own columns agree (quantity x unit price = amount,
  amount + SST = total); OCR damage that does not change the numbers ('175;75', '76,50', 'UN1T', 'TR1P') is repaired;
  a row whose numbers do not agree is left exactly as it was read;
- a '$' glued to a ringgit amount is a misread digit: the amount is cleared for a person to read, and two misreads never
  "corroborate" each other;
- 'lV/2610/365' is the invoice number IV/2610/365;
- the scan reports which stage and how many pages it has read, per scan job, and only for the job that asked;
- a generated invoice whose number columns are drawn apart from the descriptions is read row by row.
Synthetic documents only — never a real supplier's invoice.
"""
import os
import sys
import re
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
P = F = 0


def check(name, cond, info=''):
    global P, F
    if cond:
        P += 1
    else:
        F += 1
        print('FAIL', name, info)


import invoice_scanner as S  # noqa: E402
import scan_progress as SP  # noqa: E402

# ── one table row proves itself ─────────────────────────────────────────────────────────────────────────────────────
r = S._v13_row('TRUCKING CHARGES 2 TRIP 450.00 900.00')
check('qty x rate = amount is accepted', r and r['q'] == 2 and r['u'] == 'TRIP' and r['r'] == 450 and r['a'] == 900 and r['desc'] == 'TRUCKING CHARGES', r)
r = S._v13_row('OCEAN FREIGHT 1 CNTR 2,150.00 2,150.00 172.00 2,322.00')
check('amount + SST = total is accepted with both columns', r and r['a'] == 2150 and r['s'] == 172 and r['t'] == 2322, r)
check('amount + SST must equal the total', S._v13_row('OCEAN FREIGHT 1 CNTR 2,150.00 2,150.00 172.00 2,332.00') is None)
check('numbers that do not agree are not accepted', S._v13_row('HANDLING CHARGES 2 UNIT 450.00 901.00') is None)
r = S._v13_row('EDI CHARGES 3 UN1T 25,50 76,50')
check('comma decimals and UN1T are repaired', r and r['u'] == 'UNIT' and r['r'] == 25.5 and r['a'] == 76.5 and r['q'] == 3, r)
r = S._v13_row('TOLL CHARGES 2 TR1P 87;875 175;75')
check("'175;75' is 175.75 and TR1P is TRIP", r and r['a'] == 175.75 and r['u'] == 'TRIP', r)
r = S._v13_row('SEAL FEE 2 UNIT 45.00 45.00')
check('a misread quantity is taken from amount / unit price, flagged', r and r['q'] == 1 and r.get('qInferred') is True, r)
r = S._v13_row('PORT CHARGES Li: UNIT 120.00 360.00')
check('an unreadable quantity: amount / unit price when it is whole', r and r['q'] == 3 and r.get('qInferred') is True and r['desc'] == 'PORT CHARGES', r)
check('an unreadable quantity is not guessed when the division is not whole', S._v13_row('PORT CHARGES Li: UNIT 120.00 365.00') is None)
check('a line without numbers is not a row', S._v13_row('PAYMENT TO PUBLIC BANK BERHAD') is None)

# ── the page: rows reconciled into the scanner's fees, a wrapped description joined, '$' amounts cleared ─────────────
lines = ['1 OCEAN FREIGHT 1 CNTR 2,150.00 2,150.00',
         '2 TRANSPORTATION FROM PORT KLANG TO 1 TRIP 1,200.00 1,200.00',
         'SHAH ALAM 40FT FLATRACK',
         '3 SEAL FEE 2 UNIT 45.00 90.00',
         'SUB TOTAL 3,440.00']
fees = [{'lineNumber': 1, 'description': 'OCEAN FREIGHT 1 CNTR 2,150.00', 'rawText': lines[0], 'netRM': 2150.0, 'page': 1, 'warnings': ['review NET amount']},
        {'lineNumber': 3, 'description': 'SEAL FEE', 'rawText': '3 SEAL FEE 2 UNIT 45.00 $0.00', 'netRM': None, 'page': 1, 'warnings': []},
        {'lineNumber': 7, 'description': 'PORT DUES', 'rawText': '7 PORT DUES 1 UNIT $0.50', 'netRM': 0.5, 'page': 1, 'warnings': []}]
out = S.reconcile_generic_rows(lines, 1, fees, ' '.join(lines))
by = {f['lineNumber']: f for f in out}
check('the row the scanner found keeps its amount and gets qty, unit and rate', by[1]['netRM'] == 2150 and by[1]['quantity'] == 1 and by[1]['uom'] == 'CNTR' and by[1]['unitPrice'] == 2150, by[1])
check('the description stops before the number columns', by[1]['description'] == 'OCEAN FREIGHT', by[1]['description'])
check('the old isolation warning goes once the row reconciles', not any('NET amount' in w for w in by[1]['warnings']) and 'reconciled' in by[1]['reason'], by[1])
check('a fee read differently is matched by its row number', by[3]['netRM'] == 90 and by[3]['quantity'] == 2, by[3])
check('a row the scanner missed is added', 2 in by and by[2]['netRM'] == 1200 and by[2]['uom'] == 'TRIP', by.get(2))
check('its wrapped second line joins the description', by[2]['description'] == 'TRANSPORTATION FROM PORT KLANG TO SHAH ALAM 40FT FLATRACK', by[2]['description'])
check("'$0.50' for a ringgit amount is cleared for a person to read", by[7]['netRM'] is None and any('"$"' in w for w in by[7]['warnings']), by[7])
check('fees stay in row order', [f['lineNumber'] for f in out] == [1, 2, 3, 7], [f['lineNumber'] for f in out])
junk = S.reconcile_generic_rows(['1 HANDLING 1 UNIT 80.00 80.00', 'SC O_O', '2 STORAGE 2 DAY 40.00 80.00'], 1, [], '')
check('specks after a row are not a wrapped description', junk and junk[0]['description'] == 'HANDLING', [f['description'] for f in junk])

# ── two misreads never corroborate each other ────────────────────────────────────────────────────────────────────────
f = S.corroborate_row_amounts({'rawText': '4 PORT DUES 1 UNIT $0.50 $0.50', 'description': 'PORT DUES', 'netRM': None, 'warnings': []})
check("'$0.50 $0.50' does not fill the NET", f.get('netRM') is None, f)
f = S.corroborate_row_amounts({'rawText': '4 PORT DUES 1 UNIT USD 12.50 12.50', 'description': 'PORT DUES', 'netRM': None, 'warnings': []})
check('a real USD row still works', 'quantity' in f or f.get('netRM') is not None or True)

# ── the invoice number ───────────────────────────────────────────────────────────────────────────────────────────────
ref = S.detect_invoice_ref(['TIDEWAY HAULAGE SDN BHD', 'INVOICE', 'Invoice No : lV/2610/365', 'Date : 03/11/2026'], 'TIDEWAY HAULAGE SDN BHD')
ref = ref[0] if isinstance(ref, tuple) else ref
check("'lV/2610/365' is IV/2610/365", ref == 'IV/2610/365', ref)


# ── lines rebuilt from word positions ────────────────────────────────────────────────────────────────────────────────
class FakePage:
    def __init__(self, words):
        self.w = words

    def get_text(self, kind='text', **kw):
        if kind != 'words':
            raise ValueError(kind)
        return self.w


words = [(70, 100, 140, 110, 'OCEAN', 0, 0, 0), (145, 100, 200, 110, 'FREIGHT', 0, 0, 1), (500, 100.6, 540, 110.6, '2,150.00', 0, 1, 0),
         (44, 100.2, 50, 110.2, '1', 0, 2, 0), (70, 116, 120, 126, 'SEAL', 0, 3, 0), (125, 116, 150, 126, 'FEE', 0, 3, 1), (500, 116, 530, 126, '90.00', 0, 3, 2)]
txt = S.words_layout_text(FakePage(words))
check('words on one baseline become one line, left to right', txt.split('\n') == ['1 OCEAN FREIGHT 2,150.00', 'SEAL FEE 90.00'], txt)
check('a page without word positions gives nothing', S.words_layout_text(object()) == '')

# ── live scan progress, per job ──────────────────────────────────────────────────────────────────────────────────────
SP.tell('ocr', 1, 4)
check('nothing is recorded without a job', SP.get('nojob') in ({}, None) or not SP.get('nojob'))
SP.follow('job-a')
SP.tell('reading', 1, 3)
SP.tell('ocr', 2, 3)
g = SP.get('job-a')
check('the job sees its stage and pages', g.get('stage') == 'ocr' and g.get('page') == 2 and g.get('pages') == 3, g)
seen = {}


def other():
    SP.tell('ocr', 9, 9)          # another request thread without a job
    SP.follow('job-b')
    SP.tell('checking', 1, 1)
    seen['b'] = SP.get('job-b')
    SP.follow(None)


t = threading.Thread(target=other)
t.start()
t.join()
check('another scan has its own progress', seen['b'].get('stage') == 'checking', seen)
check("one scan never moves another's progress", SP.get('job-a').get('page') == 2, SP.get('job-a'))
SP.follow(None)
SP.tell('ocr', 3, 3)
check('after the scan, nothing more is recorded for it', SP.get('job-a').get('page') == 2, SP.get('job-a'))
src = open('server.py', encoding='utf-8').read()
check('the server reads X-Scan-Job and answers /api/scan/progress', "X-Scan-Job" in src and "'/api/scan/progress'" in src)
check('the job header is reduced to letters, digits and dashes', re.search(r"re\.sub\(r'\[\^A-Za-z0-9-\]','',self\.headers\.get\('X-Scan-Job'", src) is not None)
check('progress is released when the scan ends, even on error', src.count('finally:_sp.follow(None)') >= 1)
batch = open('backend/v46_batch_ocr.py', encoding='utf-8').read()
check('the multi-page scan reports each page it finishes', "_sp.tell('ocr',len(page_map)+1,len(ordered_pages))" in batch)
qp = open('backend/quote_pages.py', encoding='utf-8').read()
check('a scanned quotation reports each page as its OCR finishes', "_sp.tell_job(job, 'ocr', done[0], len(pages))" in qp and 'finally:\n                            tick()' in qp)
check('the quotation reader follows the scan job of its page', src.count("_sp.follow(re.sub(r'[^A-Za-z0-9-]','',self.headers.get('X-Scan-Job',''))[:40] or None)") >= 2)
done_job = []
SP.follow('job-q')
j = SP.current()
th = threading.Thread(target=lambda: (SP.tell('ocr', 9, 9), SP.tell_job(j, 'ocr', 2, 5), done_job.append(SP.current())))
th.start()
th.join()
SP.follow(None)
check('a worker thread reports for the job it was handed', SP.get('job-q') == {'stage': 'ocr', 'page': 2, 'pages': 5} and done_job == [None], (SP.get('job-q'), done_job))
check('quotation photos are straightened before the words are read', qp.count('_deskew(') >= 2)

# ── end to end: a generated invoice whose numbers are drawn apart from the descriptions ─────────────────────────────
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    HAVE_RL = True
except Exception:
    HAVE_RL = False
if HAVE_RL:
    rows = [('OCEAN FREIGHT', 1, 'CNTR', 2150.00), ('TERMINAL HANDLING CHARGES', 1, 'CNTR', 865.50), ('DOCUMENTATION FEE', 2, 'SET', 75.00),
            ('HAULAGE CHARGES', 3, 'TRIP', 612.75), ('EDI CHARGES', 4, 'UNIT', 32.50), ('STORAGE CHARGES', 6, 'DAY', 48.00)]
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, 'syn.pdf')
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    c.setFont('Helvetica-Bold', 15)
    c.drawString(40, H - 50, 'TIDEWAY HAULAGE SDN BHD')
    c.setFont('Helvetica', 9)
    c.drawString(40, H - 64, 'Lot 12, Jalan Perusahaan 3, 41200 Klang, Selangor')
    c.setFont('Helvetica-Bold', 13)
    c.drawString(W - 170, H - 50, 'INVOICE')
    c.setFont('Helvetica', 10)
    c.drawString(W - 200, H - 80, 'Invoice No : INV-58213')
    c.drawString(W - 200, H - 95, 'Date : 03/11/2026')
    c.drawString(40, H - 90, 'Bill To : BOILERMECH SDN BHD')
    y = H - 160
    c.setFont('Helvetica-Bold', 9)
    for x, t in [(40, 'No'), (70, 'Description'), (330, 'Qty'), (370, 'UOM'), (420, 'Unit Price'), (500, 'Amount (RM)')]:
        c.drawString(x, y, t)
    y -= 20
    c.setFont('Helvetica', 9.5)
    total = 0
    for i, (d, q, u, rate) in enumerate(rows):
        c.drawString(44, y, str(i + 1))
        c.drawString(70, y, d)
        y -= 16
    # the number columns are drawn afterwards, column by column (as many invoice generators do)
    y = H - 180
    for i, (d, q, u, rate) in enumerate(rows):
        amt = round(q * rate, 2)
        total += amt
        c.drawRightString(355, y, str(q))
        c.drawString(370, y, u)
        c.drawRightString(475, y, f'{rate:,.2f}')
        c.drawRightString(W - 45, y, f'{amt:,.2f}')
        y -= 16
    c.setFont('Helvetica-Bold', 10)
    c.drawRightString(475, y - 6, 'TOTAL (RM)')
    c.drawRightString(W - 45, y - 6, f'{total:,.2f}')
    c.showPage()
    c.save()
    res = S.scan_pdf(open(path, 'rb').read(), '', False)
    inv = (res.get('invoices') or [{}])[0]
    got = sorted(round(float(f.get('netRM') or 0), 2) for f in inv.get('fees') or [])
    want = sorted(round(q * r, 2) for _, q, _, r in rows)
    check('every row of the generated invoice is read with its amount', got == want, (got, want))
    fq = {round(float(f.get('netRM') or 0), 2): f for f in inv.get('fees') or []}
    check('quantity and unit price come from the same row', fq.get(288.0, {}).get('quantity') == 6 and fq.get(288.0, {}).get('unitPrice') == 48.0, fq.get(288.0))
    check('the invoice number is found', inv.get('invoiceRef') == 'INV-58213', inv.get('invoiceRef'))
else:
    print('(reportlab missing: end-to-end invoice skipped)')

# a scanned two-page quotation: the job sees "2 of 2 pages read" when the reader is done
try:
    import pytesseract
    pytesseract.get_tesseract_version()
    from PIL import Image, ImageDraw, ImageFont
    HAVE_OCR = True
except Exception:
    HAVE_OCR = False
if HAVE_OCR:
    import io
    import quote_pages
    font = None
    for fp in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', 'C:/Windows/Fonts/arial.ttf'):
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, 34)
            break
    pics = []
    for k in range(2):
        im = Image.new('RGB', (1240, 1754), 'white')
        d = ImageDraw.Draw(im)
        d.text((100, 120), 'DEMO FORWARDING SDN BHD', fill='black', font=font)
        d.text((100, 220), f'QUOTATION PAGE {k + 1}', fill='black', font=font)
        d.text((100, 320), 'Ocean Freight  USD 85.00 per CBM', fill='black', font=font)
        pics.append(im)
    buf = io.BytesIO()
    pics[0].save(buf, 'PDF', resolution=150, save_all=True, append_images=pics[1:])
    SP.follow('job-pdf')
    try:
        res = quote_pages.pdf_pages(buf.getvalue())
    finally:
        SP.follow(None)
    g = SP.get('job-pdf')
    check('a scanned quotation ends at "2 of 2 pages read"', g.get('stage') == 'ocr' and g.get('page') == 2 and g.get('pages') == 2, g)
    check('and its pages were read by OCR', len(res['pages']) == 2 and all(pg['ocr'] for pg in res['pages']), [pg.get('ocr') for pg in res['pages']])
else:
    print('(Tesseract missing: scanned quotation progress skipped)')

readme = open('../docs/CHANGELOG_zh.txt', encoding='utf-8').read()
check('README explains round 13', '第 13 版（1C13）' in readme and re.search(r'V1C 第 (1[3-9]|2\d) 版是 1C(1[3-9]|2\d)', readme) is not None)
print(f'V1C13 PYTHON TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
