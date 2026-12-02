"""V1C·16 OCR: a photocopied invoice (dark specks all over the page) is read with its amounts, and two reads of one
invoice number that differ only in look-alike characters no longer stop a clearer read from being used.
A generated invoice (synthetic — no supplier document), photocopied in code. Needs Tesseract and reportlab."""
import io
import os
import random
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT]
P = F = 0


def check(name, cond, info=''):
    global P, F
    if cond:
        P += 1
    else:
        F += 1
        print('FAIL', name, str(info)[:300])


import invoice_scanner as S   # noqa: E402

# ── look-alike reads of one invoice number ───────────────────────────────────────────────────────────
same = S.same_ref_read
check('TI2699498 and T12690498 are one number read twice', same('TI2699498', 'T12690498'))
check('IV/2610/365 and lV/2610/365', same('IV/2610/365', 'lV/2610/365'))
check('INV-20560 and INV-2O560', same('INV-20560', 'INV-2O560'))
check('two different invoices stay different', not same('INV-20560', 'INV-29772') and not same('TI2622162', 'TI2648490'))
check('short numbers must match exactly (after look-alikes)', not same('1234', '1235') and same('IO5', '105'))
check('the rescue read and the alternate read use it', S._rescue_read.__code__.co_names.count('same_ref_read') >= 1 and 'same_ref_read(parsed.get' in open(os.path.join(ROOT, 'backend/invoice_scanner.py'), encoding='utf-8').read())
check('photocopy specks are removed before the 300 dpi read', 'MedianFilter(3)' in open(os.path.join(ROOT, 'backend/invoice_scanner.py'), encoding='utf-8').read())

try:
    import pytesseract
    pytesseract.get_tesseract_version()
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from PIL import Image, ImageEnhance, ImageFilter
    READY = subprocess.run(['pdftoppm', '-v'], capture_output=True).returncode == 0
except Exception:
    READY = False

if READY:
    rows = [('CONTAINER WASHING', 3, 'UNIT', 100.50), ('CUSTOMS CLEARANCE', 1, 'SET', 280.00), ('SEAL FEE', 1, 'UNIT', 55.00),
            ('TOLL CHARGES', 1, 'TRIP', 75.75), ('HAULAGE CHARGES', 1, 'TRIP', 1365.50), ('DEMURRAGE', 3, 'DAY', 380.75),
            ('DOCUMENTATION FEE', 3, 'SET', 105.75)]
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, 'syn16.pdf')
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    c.setFont('Helvetica-Bold', 15); c.drawString(40, H - 50, 'HARBOURLINE LOGISTICS SDN BHD')
    c.setFont('Helvetica', 9); c.drawString(40, H - 64, 'No 8, Jalan Pelabuhan 2, 42000 Port Klang, Selangor')
    c.setFont('Helvetica-Bold', 13); c.drawString(W - 170, H - 50, 'TAX INVOICE')
    c.setFont('Helvetica', 10); c.drawString(W - 200, H - 80, 'Invoice No : INV-73418'); c.drawString(W - 200, H - 95, 'Date : 12/11/2026')
    c.drawString(40, H - 90, 'Bill To : BOILERMECH SDN BHD')
    y = H - 160
    c.setFont('Helvetica-Bold', 9)
    for x, t in [(40, 'No'), (70, 'Description'), (330, 'Qty'), (370, 'UOM'), (420, 'Unit Price'), (500, 'Amount (RM)')]:
        c.drawString(x, y, t)
    y -= 20; total = 0
    c.setFont('Helvetica', 9.5)
    for i, (d, q, u, rate) in enumerate(rows):
        amt = round(q * rate, 2); total += amt
        c.drawString(44, y, str(i + 1)); c.drawString(70, y, d); c.drawRightString(355, y, str(q)); c.drawString(370, y, u)
        c.drawRightString(475, y, f'{rate:,.2f}'); c.drawRightString(W - 45, y, f'{amt:,.2f}')
        y -= 18
    c.setFont('Helvetica-Bold', 10); c.drawRightString(475, y - 6, 'TOTAL (RM)'); c.drawRightString(W - 45, y - 6, f'{total:,.2f}')
    c.showPage(); c.save()
    # photocopy it: 200 dpi, a little blur and low contrast, dark specks everywhere, JPEG
    root = os.path.join(tmp, 'pg')
    subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', '-singlefile', path, root], capture_output=True)
    im = Image.open(root + '.png').convert('L')
    im = ImageEnhance.Contrast(im).enhance(.8).filter(ImageFilter.GaussianBlur(.6))
    R = random.Random(16); px = im.load(); w, h = im.size
    for _ in range(w * h // 60):
        x, yy = R.randrange(w), R.randrange(h); px[x, yy] = max(0, px[x, yy] - R.randint(40, 120))
    jb = io.BytesIO(); im.save(jb, 'JPEG', quality=55); im = Image.open(io.BytesIO(jb.getvalue()))
    buf = io.BytesIO(); im.convert('RGB').save(buf, 'PDF', resolution=200)
    res = S.scan_pdf(buf.getvalue(), '', ocr=True)
    inv = (res.get('invoices') or [{}])[0]
    fees = inv.get('fees') or []
    want = {round(q * r, 2) for _, q, _, r in rows}
    got = [round(float(f['netRM']), 2) for f in fees if f.get('netRM') is not None]
    check('a photocopied invoice: every amount is read', want <= set(got), (sorted(got), sorted(want)))
    check('… and no amount is read wrongly', all(a in want for a in got), sorted(set(got) - want))
else:
    print('(Tesseract, pdftoppm or reportlab missing: the photocopy read is skipped)')

print(f'V1C16 OCR TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
