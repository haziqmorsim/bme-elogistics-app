"""1D03 · Reading invoices and quotations nobody has seen before — typed, scanned, photographed; by Claude and by the system.
Every document here is made up on the spot (made-up companies, numbers and prices). No key, no network; the parts that need
Tesseract are skipped where it is not installed."""
import json
import os
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
os.environ.pop('ANTHROPIC_API_KEY', None)
os.environ.setdefault('OMP_THREAD_LIMIT', '1')
os.environ['BM_OCR_PREFETCH'] = '0'
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


import pymupdf  # noqa: E402


def pdf(items, w=595, h=842, bands=()):
    """items: (x, y, text[, size[, bold[, align r]]])"""
    d = pymupdf.open()
    p = d.new_page(width=w, height=h)
    for x0, y0, x1, y1, c in bands:
        p.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=c, fill=c)
    for it in items:
        x, y, t = it[:3]
        s = it[3] if len(it) > 3 else 9
        f = 'hebo' if len(it) > 4 and it[4] else 'helv'
        if len(it) > 5 and it[5] == 'r':
            x -= pymupdf.get_text_length(t, fontname=f, fontsize=s)
        p.insert_text((x, y), t, fontname=f, fontsize=s, color=it[6] if len(it) > 6 else (0, 0, 0))
    return d.tobytes()


def scan(blob, dpi=200, turn=0, grey=True):
    """The same document as a scanner gives it: a picture on a page, no text."""
    src, out = pymupdf.open(stream=blob, filetype='pdf'), pymupdf.open()
    for p in src:
        pix = p.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72).prerotate(turn), colorspace=pymupdf.csGRAY if grey else pymupdf.csRGB, alpha=False)
        q = out.new_page(width=pix.width * 72 / dpi, height=pix.height * 72 / dpi)
        q.insert_image(q.rect, pixmap=pix)
    return out.tobytes()


def invoice(no='EX/INV/2611-0442', head=('Invoice No', 'Invoice Date', 'Terms'), extra=(), title='TAX INVOICE'):
    """A layout the system has no rules for: the header's values stand under their labels, the charges under unusual headings."""
    R = [('Ocean freight Example Port A - Example Port B', '2', 'CTR', '1,450.00', '2,900.00'),
         ('Delivery Order Fee', '1', 'SET', '185.00', '185.00'),
         ('Terminal handling', '2', 'CTR', '420.50', '841.00'),
         ('Transport to Example Site, lorry ABC 1234', '3', 'TRIP', '615.25', '1,845.75')]
    it = [(45, 50, 'EXAMPLE FORWARDING SDN BHD', 15, 1), (45, 64, '12, Jalan Contoh 3, 40000 Example Town   Tel: 03-1234 5678', 8), (250, 100, title, 14, 1),
          (45, 130, 'Bill To: BOILERMECH SDN BHD'), (45, 142, 'Lot 1, Example Industrial Park')]
    vals = {'Invoice No': no, 'Invoice Date': '12 November 2026', 'Terms': '30 DAYS', 'Job No': 'J-88120', 'P.O. No': '4500012345'}
    for i, lab in enumerate(head):
        it += [(320 + i * 90, 130, lab, 8, 1), (320 + i * 90, 143, vals[lab], 9)]
    y = 190
    for x, t, a in ((45, 'Particulars', 'l'), (330, 'Qty', 'r'), (345, 'Unit', 'l'), (460, 'Unit Price (RM)', 'r'), (550, 'Amount (RM)', 'r')):
        it.append((x, y, t, 9, 1, a))
    for d, q, u, p, a in R:
        y += 18
        it += [(45, y, d), (330, y, q, 9, 0, 'r'), (345, y, u), (460, y, p, 9, 0, 'r'), (550, y, a, 9, 0, 'r')]
    y += 30
    for lab, v in (('Sub Total', '5,771.75'), ('Service Tax 6%', '346.31'), ('Total Payable', '6,118.06')):
        it += [(400, y, lab, 9, 1), (550, y, v, 9, 1, 'r')]
        y += 14
    it.append((45, y + 20, 'RINGGIT MALAYSIA SIX THOUSAND ONE HUNDRED EIGHTEEN AND CENTS SIX ONLY', 8))
    return pdf(it + list(extra))


NETS = [185.0, 841.0, 1845.75, 2900.0]
import invoice_scanner as sc  # noqa: E402


def one(r):
    i = (r.get('invoices') or [{}])
    return len(i), i[0] if i else {}


# ── a typed invoice of a layout nobody made rules for ─────────────────────────────────────────────────────────────
n, inv = one(sc.scan_pdf(invoice(), '', True))
check('typed: one invoice', n == 1, n)
check('typed: the number under its label', inv.get('invoiceRef') == 'EX/INV/2611-0442', inv.get('invoiceRef'))
check('typed: the date', inv.get('invoiceDate') == '12/11/2026', inv.get('invoiceDate'))
check('typed: the company', re.sub(r'\W', '', str(inv.get('supplier')).upper()) == 'EXAMPLEFORWARDINGSDNBHD', inv.get('supplier'))
check('typed: the charges', sorted(f['netRM'] for f in inv.get('fees') or []) == NETS, [f['netRM'] for f in inv.get('fees') or []])
s = inv.get('summary') or {}
check('typed: the totals', (s.get('netRM'), s.get('sstRM'), s.get('grossRM')) == (5771.75, 346.31, 6118.06), s)
check('typed: proved', (inv.get('tableCheck') or {}).get('validated') is True, inv.get('tableCheck'))
check('a "Delivery Order Fee" does not make the invoice a delivery order', any('elivery Order' in f['description'] for f in inv.get('fees') or []))
n, inv = one(sc.scan_pdf(invoice('88120-7', ('Job No', 'P.O. No', 'Invoice No')), '', True))
check('typed: not the job or order number beside it', inv.get('invoiceRef') == '88120-7', inv.get('invoiceRef'))
two = pymupdf.open(stream=invoice('A-1001'), filetype='pdf')
two.insert_pdf(pymupdf.open(stream=pdf([(200, 60, 'DELIVERY ORDER', 16, 1), (60, 100, 'DO No : 5512'), (60, 120, '1  Example pipes  24 PCS')]), filetype='pdf'))
two.insert_pdf(pymupdf.open(stream=invoice('A-1002'), filetype='pdf'))
r = sc.scan_pdf(two.tobytes(), '', True)
check('two invoices and a delivery order in one PDF', [i.get('invoiceRef') for i in r['invoices']] == ['A-1001', 'A-1002'], [i.get('invoiceRef') for i in r['invoices']])

# ── the layout reader alone ───────────────────────────────────────────────────────────────────────────────
import invoice_layout as L  # noqa: E402
import page_cells as C  # noqa: E402

T = '''SAMPLE HAULAGE SDN. BHD.
INVOICE
Invoice No : 26-0713    Date : 03/12/2026
No  Description  Qty  Rate  Amount
1  Trailer 40ft to Example Mill  2  1,250.00  2,500.00
2  Waiting time  3  80.00  240.00
Less Discount  (40.00)
TOTAL  RM 2,700.00'''
r = L.read(C.from_text(T))
check('a discount', (r['no'], r['date'], r['proved'], r['net'], r['gross']) == ('26-0713', '03/12/2026', True, 2740.0, 2700.0), {k: r.get(k) for k in ('no', 'date', 'proved', 'net', 'gross', 'disc')})
r = L.read(C.from_text(T.replace('2,500.00', '2,600.00')))
check('an amount misread: its quantity × price and the total put it right', r['proved'] and r['rows'][0]['net'] == 2500.0, r['rows'][0])
r = L.read(C.from_text(T.replace('2  Waiting time  3  80.00  240.00\n', '')))
check('a line missing: not proved', not r['proved'], r['proved'])
check('OCR: a small s among capitals', L.upper_look('OsB26474') == 'OSB26474', L.upper_look('OsB26474'))

# ── what Claude answers: the copy and the list under it ──────────────────────────────────────────────────────────────
import ai_page_check as K  # noqa: E402
import ai_page_reader as A  # noqa: E402

ANS = T + '''

=== SUMMARY
Issued by: SAMPLE HAULAGE SDN. BHD.
Invoice number: 26-0713
Invoice date: 03/12/2026
Charge: Trailer 40ft to Example Mill | 2 | - | 1,250.00 | 2,500.00 | - | -
Charge: Waiting time | 3 | - | 80.00 | 240.00 | - | -
Discount: 40.00
Total: 2,700.00'''
page, f = A.split(ANS)
check('the copy and the list apart', 'SUMMARY' not in page and f.get('no') == '26-0713' and len(f.get('rows') or []) == 2 and f.get('total') == '2,700.00', f)
check('no list: the copy may be cut off', A.split(T)[1] == {}, A.split(T)[1])
parsed = sc.parse_page(1, page, 'Claude page reading')
mk = sc._fee_maker(1, T)
check('the two parts agree: nothing to ask', K.summary(json.loads(json.dumps(parsed)), f, page, mk, False, None) == [], K.summary(json.loads(json.dumps(parsed)), f, page, mk, False, None))
f2 = dict(f, no='26-0718')
check('the number read differently in the two parts is asked again', 'invoice number' in K.summary(json.loads(json.dumps(parsed)), f2, page, mk, False, None))
f3 = dict(f, rows=[f['rows'][0][:3] + ['1,350.00', '2,700.00', '', ''], f['rows'][1]])
check('an amount read differently is seen', bool(K.summary(json.loads(json.dumps(parsed)), f3, page, mk, False, None)) or parsed.get('layoutProof'), '')

# ── several readings of one page, word by word ──────────────────────────────────────────────────────────────────
import page_words as W  # noqa: E402

row = lambda y, *ws: [(x, y, x + 5 * len(t), y + 7, t, c) for x, t, c in ws]
a = row(10, (10, 'Ocean', 95), (45, 'Freight', 95), (200, '1,450.00', 90)) + row(24, (10, 'THC', 90), (200, '42050', 80))
b = row(10, (10, 'Ocean', 95), (45, 'Freiqht', 60), (200, '1,450.00', 91)) + row(24, (10, 'THC', 92), (200, '420.50', 85)) + row(38, (10, 'Seal', 91), (32, 'Fee', 93), (200, '25.00', 92))
c = row(10, (10, 'Ocean', 95), (45, 'Freight', 95), (200, '1,490.00', 90)) + row(24, (10, 'THC', 90), (200, '420.50', 86)) + row(38, (10, 'Seal', 90), (32, 'Fee', 90), (200, '25.00', 90), (300, '~', 12))
ws, un = W.agree([a, b, c])
got = ' '.join(w[4] for w in ws)
check('the words most readings have, a line one of them lost, the decimal point', got == 'Ocean Freight 1,450.00 THC 420.50 Seal Fee 25.00', got)
check('a figure the readings differ on is said', any(u[0] == '1,450.00' and '1,490.00' in u[1] for u in un), un)
check('units a scan spoils', [W.unit_spelling(x) for x in ('Im3', 'fentr', 'Per Shot', 'Ihr')] == ['/m3', '/cntr', 'Per shpt', '/hr'], [W.unit_spelling(x) for x in ('Im3', 'fentr', 'Per Shot', 'Ihr')])
ln = [{'y': i * 12, 'cells': [{'t': 'Fee %d' % i, 'x0': 10, 'x1': 40}, {'t': t, 'x0': 180, 'x1': 220}]} for i, t in enumerate(('120.00', '85.50', '24050', '1,310.00'))]
check('a decimal point nobody saw', W.lost_points(ln) == 1 and ln[2]['cells'][1]['t'] == '240.50', ln[2])

# ── every digit against the page's own ────────────────────────────────────────────────────────────────────────
import page_digits as D  # noqa: E402
from PIL import Image  # noqa: E402

nums = ['1,284.50', '3,796.10', '562.80', '4,018.35', '907.64', '2,135.70', '846.92', '5,370.18', '619.40', '7,253.86', '138.05', '480.27']
doc = pymupdf.open(stream=pdf([(100, 60 + 22 * i, t, 11) for i, t in enumerate(nums)], 300, 340), filetype='pdf')
pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(4, 4), colorspace=pymupdf.csGRAY, alpha=False)
img = Image.frombytes('L', (pix.width, pix.height), pix.samples)
words = [(w[0], w[1] + 2.2, w[2], w[3] - 2.8, w[4], 92) for w in doc[0].get_text('words')]
check('digits read right: nothing is said', D.Digits(img, words, 4.0).check() == [], D.Digits(img, words, 4.0).check())
bad = list(words)
k = next(i for i, w in enumerate(bad) if w[4] == '562.80')
bad[k] = bad[k][:4] + ('562.30', 95)
odd = D.Digits(img, bad, 4.0).check()
check('an 8 read as a 3 is seen, whatever the reading\'s confidence', any(i == k and any(at == 4 and d == '8' for at, d, _ in o) for i, o in odd), odd)

# ── quotations ───────────────────────────────────────────────────────────────────────────────────────
import ai_quote_read as Q  # noqa: E402
import quote_text_read as X  # noqa: E402


def quote(rows, head, cols, tail=(), info=()):
    it = [(45, 50, 'EXAMPLE CARGO SERVICES SDN BHD', 14, 1), (250, 85, 'QUOTATION', 13, 1), (45, 110, 'To : BOILERMECH SDN BHD'), (360, 110, 'Quotation No : QT-26118'),
          (45, 122, 'Attn : Logistics Department'), (360, 122, 'Date : 18/11/2026'), (360, 134, 'Validity : 14 days')] + list(info)
    y = 180
    for (x, al), t in zip(cols, head):
        it.append((x, y, t, 9, 1, al))
    for r in rows:
        y += 16
        it += [(x, y, t, 9, 0, al) for (x, al), t in zip(cols, r)]
    for t in tail:
        y += 18
        it += [t(y)] if callable(t) else [(45, y, t, 8)]
    return pdf(it)


COL = ((45, 'l'), (75, 'l'), (330, 'l'), (548, 'r'))
B = quote([('1', 'Ocean Freight - 40HC', 'CTR', '3,405.00'), ('2', 'CFS Charges', 'per CBM', '741.00'), ('3', 'Export Declaration K2', '/set', '175.00')], ('Item', 'Charges', 'Basis', 'Total (RM)'), COL,
          [lambda y: (400, y, 'Grand Total', 9, 1), lambda y: (548, y - 18, '4,321.00', 9, 1, 'r'), '- Payment term: 30 days from invoice date.', '- Standard trading conditions apply, copy available on request.'],
          [(45, 146, 'Origin : Example Port A'), (200, 146, 'Destination : Example Port B'), (45, 158, 'Cargo : 3 packages of boiler parts, 12.35 CBM, 3000 KGS / 1 x 40HC')])
rec = X.read(B, 'q.pdf')['record']
L1 = [(l['type'], l['rate'], l['uom']) for l in rec['lines']]
check('"Item | Charges | Basis | Total": the fees, their units, nothing glued to the last one', L1 == [('Ocean Freight - 40HC', 3405.0, 'CONT'), ('CFS Charges', 60.0, 'CBM'), ('Export Declaration K2', 175.0, 'SET')], L1)
check('to the cent of the printed total', X.exact(rec), rec.get('check'))
check('origin and destination by their labels', (rec['origin'], rec['destination']) == ('Example Port A', 'Example Port B'), (rec['origin'], rec['destination']))
check('the contact without the next column', rec['contact'] == 'Logistics Department', rec['contact'])
raw = {'lines': [{'description': 'Low Sulphur Surcharge', 'rate': 196.68, 'qty': 2, 'amount': 380.0, 'unit': 'CONT'}, {'description': 'THC', 'rate': 510.0, 'qty': 3, 'amount': 2415.0, 'unit': 'CONT'}]}
marks = X.by_amount(raw)
check('a scan\'s price put right by its amount', raw['lines'][0]['rate'] == 190.0, raw['lines'][0])
check('one that cannot be decided is given back', [m['text'] for m in marks] == ['THC'], marks)

# the AI's prices of a scan against a second reader
look = {'rows': [('Ocean Freight', {3405.0}), ('CFS Charges', {60.0}), ('Export Declaration K2', {175.0}), ('Seal Fee', {25.0}), ('Terminal Handling Charge', {810.0})], 'maybe': {810.0: {510.0}}}
R0 = {'lines': [{'type': 'Ocean Freight', 'rate': 3405.0, 'uom': 'CONT'}, {'type': 'CFS Charges', 'rate': 60.0, 'uom': 'CBM'}, {'type': 'Export Declaration K2', 'rate': 175.0, 'uom': 'SET'},
                {'type': 'Terminal Handling Charge', 'rate': 510.0, 'uom': 'CONT'}, {'type': 'Seal Fee', 'rate': 25.0, 'uom': 'UNIT'}], 'check': {'ok': True, 'theirs': None}}
cp = lambda **k: json.loads(json.dumps(dict(R0, **k)))
check('the same prices: nothing said', X.against(look, cp()) == [], X.against(look, cp()))
r2 = cp()
r2['lines'][0]['rate'] = 3465.0
check('a digit read differently', [(u['text'], u['other']) for u in X.against(look, r2)] == [('Ocean Freight', ['3,405.00'])], X.against(look, r2))
r2 = cp()
r2['lines'][1]['rate'], r2['lines'][2]['rate'] = 175.0, 60.0
check('two prices that changed places', {u['text'] for u in X.against(look, r2)} == {'CFS Charges', 'Export Declaration K2'}, X.against(look, r2))
r2 = cp()
del r2['lines'][4]
check('a line left out', [u['text'] for u in X.missed(look, r2)] == ['Seal Fee'], X.missed(look, r2))
r2 = cp(check={'ok': True, 'theirs': 100.0, 'diff': 0.0})
r2['lines'][0]['rate'] = 1.0
check('a reading that comes to the printed total is not doubted', X.against(look, r2) == [])
check('near the total is not the total', not X.exact({'check': {'ok': True, 'theirs': 14984.16, 'diff': -2.08}}))

# ── the page put upright and clean ──────────────────────────────────────────────────────────────────────────
import page_ocr as O  # noqa: E402

band = pdf([(50, 60, 'EXAMPLE CONTAINER LINES SDN. BHD.', 16, 1), (55, 116, 'Description', 11, 1, 'l', (1, 1, 1)), (400, 116, 'Rate (RM)', 11, 1, 'l', (1, 1, 1)), (55, 140, 'Ocean Freight'), (400, 140, '1,450.00')], bands=((48, 100, 540, 124, (.13, .22, .36)),))
g = pymupdf.open(stream=band, filetype='pdf')[0].get_pixmap(matrix=pymupdf.Matrix(4, 4), colorspace=pymupdf.csGRAY, alpha=False)
g = Image.frombytes('L', (g.width, g.height), g.samples)
z = O._bands(g)
tone = lambda im, x0, y0, x1, y1: sorted(im.crop((int(x0 * 4), int(y0 * 4), int(x1 * 4), int(y1 * 4))).resize((40, 6)).tobytes())[120]
check('white letters on a dark heading are turned dark on white', tone(g, 200, 104, 380, 120) < 90 and tone(z, 200, 104, 380, 120) > 230, (tone(g, 200, 104, 380, 120), tone(z, 200, 104, 380, 120)))
check('a line of bold print stays as it is', g.crop((180, 170, 1600, 250)).tobytes() == z.crop((180, 170, 1600, 250)).tobytes())
st = pdf([(60, 60, 'Ocean Freight', 11), (400, 60, '1,450.00', 11), (60, 80, 'Terminal Handling Charge', 11), (400, 80, '420.50', 11)], bands=())
d = pymupdf.open(stream=st, filetype='pdf')
d[0].draw_rect(pymupdf.Rect(380, 40, 520, 72), color=(.85, .1, .15), width=2)
pm = d[0].get_pixmap(matrix=pymupdf.Matrix(3, 3), alpha=False)
im = Image.frombytes('RGB', (pm.width, pm.height), pm.samples)
clean = O.inkless(im)
check('a red stamp is taken out, the print stays', clean is not None and clean.getpixel((int(380 * 3), int(56 * 3))) > 230 and min(clean.crop((400 * 3, 50 * 3, 440 * 3, 62 * 3)).tobytes()) < 90, clean and clean.getpixel((1140, 168)))
check('a page without colour is left alone', O.inkless(im.convert('L').convert('RGB')) is None)

# ── with Tesseract: sideways, a scanned quotation the AI misreads ──────────────────────────────────────────────────────
ready = False
try:
    ready = sc._tesseract_binary_ready()
except Exception:  # noqa: BLE001
    pass
if not ready:
    print('Tesseract is not installed here: the scans are skipped')
else:
    n, inv = one(sc.scan_pdf(scan(invoice()), '', True))
    check('scan: number, date, charges, total', (inv.get('invoiceRef'), inv.get('invoiceDate'), sorted(f['netRM'] for f in inv.get('fees') or []), (inv.get('summary') or {}).get('grossRM')) == (
        'EX/INV/2611-0442', '12/11/2026', NETS, 6118.06), (inv.get('invoiceRef'), inv.get('invoiceDate'), [f['netRM'] for f in inv.get('fees') or []], inv.get('summary')))
    n, inv = one(sc.scan_pdf(scan(invoice(), turn=90), '', True))
    check('a page scanned lying on its side', n == 1 and inv.get('invoiceRef') == 'EX/INV/2611-0442' and sorted(f['netRM'] for f in inv.get('fees') or []) == NETS, (n, inv.get('invoiceRef'), inv.get('supplier')))
    n, inv = one(sc.scan_pdf(scan(invoice(), turn=180), '', True))
    check('a page scanned upside down', n == 1 and sorted(f['netRM'] for f in inv.get('fees') or []) == NETS, (n, inv.get('invoiceRef')))
    COL2 = ((45, 'l'), (300, 'l'), (400, 'r'), (420, 'l'))
    rows = [('Ocean Freight - 40HC', 'MYR', '3,405.00', 'per 40HC'), ('Terminal Handling Charge', 'MYR', '810.50', '/cntr'), ('Bill of Lading Fee', 'MYR', '165.00', 'Per BL'),
            ('Export Declaration K2', 'MYR', '125.00', '/set'), ('10 Ton Lorry to Site', 'MYR', '1,275.00', 'per trip'), ('Seal Fee', 'MYR', '25.00', 'per pc')]
    S = scan(quote(rows, ('CHARGES', 'CURR', 'RATE', 'UNIT'), COL2, ['- Duties and taxes, storage and demurrage are excluded.']))
    rec = X.read(S, 'q.pdf')['record']
    want = [('Ocean Freight - 40HC', 3405.0, 'CONT'), ('Terminal Handling Charge', 810.5, 'CONT'), ('Bill of Lading Fee', 165.0, 'BL'), ('Export Declaration K2', 125.0, 'SET'), ('10 Ton Lorry to Site', 1275.0, 'TRIP'), ('Seal Fee', 25.0, 'UNIT')]
    got = [(l['type'], l['rate'], l['uom']) for l in rec['lines']]
    check('a scanned quotation read by the system', got == want, got)
    check('its number, date and company', (rec['quoteRef'], rec['quoteDate'], rec['supplier'].upper()) == ('QT-26118', '2026-11-18', 'EXAMPLE CARGO SERVICES SDN BHD'), (rec['quoteRef'], rec['quoteDate'], rec['supplier']))

    import ai_agent  # noqa: E402
    import ai_answer_cache  # noqa: E402

    ai_answer_cache.get, ai_answer_cache.put = (lambda *a, **k: None), (lambda *a, **k: None)
    ai_agent.configured, ai_agent.provider = (lambda: True), (lambda: 'claude')
    asked = []

    def answer(lines):
        return {'supplier': 'Example Cargo Services Sdn Bhd', 'quotationNo': 'QT-26118', 'date': '2026-11-18', 'lines': [{'description': a, 'rate': b, 'unit': u, 'currency': 'MYR', 'cond': '', 'includes': []} for a, b, u in lines], 'quotedTotal': {}, 'cargo': {}}

    def fake(second):
        def send(body, deadline=None, **k):
            asked.append(body)
            lines = list(want)
            if len(asked) == 1 or second == 'same':
                lines[1] = ('Terminal Handling Charge', 310.5, 'CONT')
            return {'content': [{'type': 'text', 'text': json.dumps(answer(lines))}], 'stop_reason': 'end_turn'}
        return send
    ai_agent._send = fake('right')
    got = Q.read_record(S, 'q.pdf')
    check('the scan goes to the AI as a picture', any(b.get('type') == 'image' for b in asked[0]['messages'][0]['content']))
    check('a price the second reader reads differently is asked again', len(asked) == 2 and '810.50' in json.dumps(asked[1]['messages'][-1]), len(asked))
    check('… and put right', [l['rate'] for l in got['record']['lines']] == [w[1] for w in want] and not got['record'].get('unsure'), got['record'].get('unsure'))
    asked.clear()
    ai_agent._send = fake('same')
    got = Q.read_record(S, 'q.pdf')
    check('read the same again: shown to be checked', [(u['text'], u['amount'], u['other']) for u in got['record'].get('unsure') or []] == [('Terminal Handling Charge', '310.50', ['810.50'])], got['record'].get('unsure'))

    # an answer of Claude that ended half way down the page
    ask2 = []
    blank = scan(invoice())
    A.enabled, A.prepare, A.model = (lambda: True), (lambda page: 'x'), (lambda tier=1: 'quick' if tier == 1 else 'strong')
    full = '\n'.join(r.wide.replace('   ', '    ') for r in C.from_pdf(pymupdf.open(stream=invoice(), filetype='pdf')[0]))
    LIST = {'supplier': 'EXAMPLE FORWARDING SDN BHD', 'no': 'EX/INV/2611-0442', 'date': '12 November 2026', 'net': '5,771.75', 'tax': '346.31', 'total': '6,118.06', 'disc': '',
            'rows': [['Ocean freight', '2', 'CTR', '1,450.00', '2,900.00', '', ''], ['Delivery Order Fee', '1', 'SET', '185.00', '185.00', '', ''], ['Terminal handling', '2', 'CTR', '420.50', '841.00', '', ''], ['Transport', '3', 'TRIP', '615.25', '1,845.75', '', '']]}

    def tr(png, tier=1):
        ask2.append(tier)
        A.LAST.why, A.LAST.fields, A.LAST.ended = '', (LIST if tier == 2 else {}), tier == 2
        return full if tier == 2 else '\n'.join(full.split('\n')[:9])
    A.transcribe = tr
    n, inv = one(sc.scan_pdf(blank, '', True))
    check('a copy that stops half way is read again by the stronger model', ask2 == [1, 2] and sorted(f['netRM'] for f in inv.get('fees') or []) == NETS, (ask2, [f['netRM'] for f in inv.get('fees') or []]))

# ── what the pages say stays English ──────────────────────────────────────────────────────────────────────────
for f_ in ('page_cells', 'invoice_layout', 'page_image', 'page_ocr', 'page_words', 'page_digits', 'ai_page_check', 'ai_page_reader', 'ai_quote_read'):
    t = (APP / 'backend' / (f_ + '.py')).read_text(encoding='utf-8')
    check(f_ + ' is in English', not re.search('[\u3400-\u9fff]', t), re.findall('.{0,20}[\u3400-\u9fff].{0,20}', t)[:2])
js = (APP / 'web' / 'quote_records.js').read_text(encoding='utf-8')
check('the quote record form marks a price that is hard to read', 'Hard to read on the scan' in js and 'data-qdoubt' in js)
check('… and so does the workbench', 'Hard to read on the scan' in (APP / 'web' / 'quotation_workbench.js').read_text(encoding='utf-8'))
print(f'1D03 reading: {P} passed, {F} failed')
sys.exit(1 if F else 0)
