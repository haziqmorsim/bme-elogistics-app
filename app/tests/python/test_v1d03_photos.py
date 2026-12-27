"""1D03 · "What if the invoice is a photo?" — a sheet on a desk, a picture out of focus, a photo put on a white page, a line of
bold print that must not be taken for a table's heading, a ruled line that must go while the words stay, a typewriter's 0 that looks
like a 6. Every page is drawn here; no key, no network, no Tesseract needed."""
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
os.environ.pop('ANTHROPIC_API_KEY', None)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:700])


import pymupdf  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

import invoice_layout as L  # noqa: E402
import page_cells as C  # noqa: E402
import page_image as I  # noqa: E402
import page_ocr as O  # noqa: E402
import page_words as PW  # noqa: E402
import page_zeros as Z  # noqa: E402
import quote_pages as Q  # noqa: E402
import quote_text_read as T  # noqa: E402

LINES = ['SAMPLE FORWARDING SDN BHD', 'Lot 12, Jalan Contoh 4, 47000 Example Town', 'TAX INVOICE', 'Bill To: BOILERMECH SDN BHD', 'Attn: LOGISTICS DEPARTMENT',
         'Destination: Example Port', 'Terminal Handling Charge   1   850.00   850.00', 'Bill of Lading Fee   1   120.00   120.00', 'EDI Transmission Fee   1   55.00   55.00',
         'Haulage Factory to Port   2   640.50   1,281.00', 'TOTAL (RM)   2,306.00']


def sheet(width=1654, rules=(), band=None):
    """The page as a picture, its text in Helvetica; rules: heights (points) of ruled lines; band: (y0, y1, white words) of a dark heading."""
    d = pymupdf.open()
    p = d.new_page(width=595, height=842)
    for i, t in enumerate(LINES):
        p.insert_text((50, 70 + i * 22), t, fontsize=10.5, fontname='hebo' if i in (0, 3, 4, 5) else 'helv')
    for y in rules:
        p.draw_line((48, y), (548, y), width=.8)
    if band:
        p.draw_rect(pymupdf.Rect(48, band[0], 548, band[1]), color=(.15, .2, .35), fill=(.15, .2, .35))
        p.insert_text((55, band[1] - 5), band[2], fontsize=10.5, fontname='hebo', color=(1, 1, 1))
    m = p.get_pixmap(matrix=pymupdf.Matrix(width / 595, width / 595), alpha=False)
    return Image.frombytes('RGB', (m.width, m.height), m.samples)


def ink(img, y0, y1, x0=.05, x1=.95):
    """How many dark pixels a strip of the page has (heights in points)."""
    k = img.width / 595.0
    h = img.convert('L').crop((int(img.width * x0), int(y0 * k), int(img.width * x1), int(y1 * k))).histogram()
    return sum(h[:140])


# ── out of focus ───────────────────────────────────────────────────────────────────────────
good = sheet()
soft = good.filter(ImageFilter.GaussianBlur(2.6))
a, b = O._steep(O._grey(good)), O._steep(O._grey(soft))
check('a sharp page and one out of focus are told apart', a > .45 and b < O.OUT_OF_FOCUS, (a, b))
g = O._focus(O._grey(good))
check('a sharp page stays as it is', ImageChops.difference(g, O._grey(good)).getbbox() is None and g.info.get('steep', 0) > .45, g.info)
g = O._focus(O._grey(soft))
check('a page out of focus is drawn sharper and knows it', O._steep(g) > b + .03 and g.info.get('steep', 1) < O.OUT_OF_FOCUS, (O._steep(g), b, g.info))
check('an empty page is no page out of focus', O._steep(Image.new('L', (1240, 1754), 255)) == 1.0)

# ── bold words run together on a blurred page: no heading, no ruled line ────────────────────────
dim = O._tone(O._grey(good.filter(ImageFilter.GaussianBlur(3.2)).point(lambda v: 90 + v * 130 // 255)))
out = O._clean(dim)
for i in (0, 3, 4, 5):
    y = 70 + i * 22
    was, now = ink(dim, y - 11, y + 4), ink(out, y - 11, y + 4)
    check('the words of a blurred line stay: ' + LINES[i][:26], was > 2000 and .9 * was <= now <= 1.15 * was, (was, now))
lined = O._grey(sheet(rules=(182, 270)))
out = O._clean(lined)
check('a ruled line goes', ink(lined, 180, 184) > 1500 and ink(out, 180, 184) < .03 * ink(lined, 180, 184), (ink(lined, 180, 184), ink(out, 180, 184)))
check('… and the words around it stay', abs(ink(out, 190, 212) - ink(lined, 190, 212)) <= .03 * ink(lined, 190, 212), (ink(lined, 190, 212), ink(out, 190, 212)))
lined = O._grey(sheet(rules=(182, 270)).filter(ImageFilter.GaussianBlur(2.6)))
out = O._clean(lined)
grey = lambda img, y0, y1: (lambda c: sum(i * n for i, n in enumerate(c.histogram())) / (c.width * c.height))(img.convert('L').crop((int(.1 * img.width), int(y0 * img.width / 595), int(.9 * img.width), int(y1 * img.width / 595))))
check('a ruled line goes on a blurred page too', grey(lined, 180, 184) < 215 and grey(out, 180, 184) > 235, (grey(lined, 180, 184), grey(out, 180, 184)))
banded = O._grey(sheet(band=(330, 348, 'DESCRIPTION          QTY          AMOUNT')))
out = O._clean(banded)
check('white words on a dark heading are turned dark on light', ink(banded, 330, 348) > 60000 and 3000 < ink(out, 330, 348) < 25000, (ink(banded, 330, 348), ink(out, 330, 348)))


# ── a sheet on a desk ────────────────────────────────────────────────────────────────────────
def photo(page, w=1200, h=1600, corners=((110, 150), (1090, 120), (1130, 1480), (70, 1450)), white_edge=0):
    """The page lying on a brown desk, seen a little from the side; white_edge: a hair of white at the picture's right."""
    desk = Image.effect_noise((w, h), 26).point(lambda v: 40 + v // 3)
    desk = Image.merge('RGB', (desk.point(lambda v: min(255, v + 34)), desk.point(lambda v: min(255, v + 12)), desk))
    A, y = [], []
    W, H = page.size
    for (u, v), (px, py) in zip(((0, 0), (W, 0), (W, H), (0, H)), corners):
        A.append([px, py, 1, 0, 0, 0, -u * px, -u * py])
        y.append(u)
        A.append([0, 0, 0, px, py, 1, -v * px, -v * py])
        y.append(v)
    c = I._solve(A, y)
    lying = page.convert('RGB').transform((w, h), Image.PERSPECTIVE, c, Image.BICUBIC)
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).polygon(list(corners), fill=255)
    out = Image.composite(lying.point(lambda v: v * 215 // 255), desk, mask)
    if white_edge:
        out.paste((255, 255, 255), (w - white_edge, 0, w, h))
    return out


for name, kw in (('', {}), (' with a hair of white at its edge', {'white_edge': 1}), (' with a white strip at its edge', {'white_edge': 4})):
    pic = photo(good, **kw)
    flat, found = I.flat(pic)
    check('the sheet on the desk is found' + name, found and abs(flat.height / flat.width - 1.4142) < .03 and 940 <= flat.width <= 1080, (found, flat.size))
    if found:
        q = flat.convert('L').reduce(8)                                   # (a hair of the desk may be left at the very edge)
        edge = [q.getpixel((x, y)) for x in range(2, q.width - 2) for y in (2, q.height - 3)] + [q.getpixel((x, y)) for y in range(2, q.height - 2) for x in (2, q.width - 3)]
        check('… and the desk is gone' + name, sum(v < 150 for v in edge) <= .02 * len(edge), sum(v < 150 for v in edge) / len(edge))
paper = Image.new('RGB', (1500, 2121), 'white')
small = photo(good, 1200, 1600)
paper.paste(small, (150, 110))
flat, found = I.flat(paper)
check('a photo put on a white page: the sheet in it is found', found and abs(flat.height / flat.width - 1.4142) < .03 and flat.width < 1100, (found, flat.size))
info = {}
done = I.picture(good, info)
check('a scan is no photo: nothing is cut or turned', info == {} and done.size == good.size, (info, done.size))
framed = Image.new('RGB', (1654, 2339), 'white')
ImageDraw.Draw(framed).rectangle([90, 90, 1560, 2240], outline=(20, 20, 20), width=5)
framed.paste(good.resize((1240, 1754)), (200, 200))
info = {}
I.picture(framed, info)
check('… nor a page with a printed frame round it', 'flat' not in info, info)

# ── a 0 with a dot in it that reads as a 6 ─────────────────────────────────────────────────────
W_ = lambda t, y=100.0, x=400.0: (x, y, x + 40, y + 9, t, 90.0)
words, unsure = [W_('35.60'), W_('356.00', 114), W_('1,866.00', 128), W_('626.06', 142), W_('16.50', 156)], []
same = {(400.0, 100.0): {3: '0'}, (400.0, 114.0): {2: '0'}, (400.0, 128.0): {4: '0'}, (400.0, 142.0): {0: '0', 2: '0', 5: '0'}, (400.0, 156.0): {1: '0'}}
got = O._same_print(words, unsure, same)
check('35.60 → 35.00, 356.00 → 350.00, never a 0 in front, nothing before a figure that is no 0', [w[4] for w in words] == ['35.00', '350.00', '1,860.00', '620.00', '16.50'], [w[4] for w in words])
check('… and each is said with what was read', [(u[0], '35.60' in u[1] or '356.00' in u[1] or '1,866.00' in u[1] or '626.06' in u[1]) for u in got] == [('35.00', True), ('350.00', True), ('1,860.00', True), ('620.00', True)], got)

# ── a dot-matrix printer's 0, with a stroke or a dot through it ──────────────────────────────────
FIGS = ['1,090.00', '2,435.15', '28,015.50', '7,897.15', '186.86', '9,869.68', '03/12/2026', '545.00', '6,848.96', '70.80']


def print_out(mark, face='cour', width=2480):
    """(picture, what Tesseract would give for it): figures in a typewriter face, their 0s with a stroke, a dot or nothing in them."""
    d = pymupdf.open()
    p = d.new_page(width=595, height=842)
    for i, t in enumerate(FIGS):
        p.insert_text((60 + 160 * (i % 3), 100 + 24 * (i // 3)), t, fontsize=10, fontname=face)
    zeros = 0
    for b in p.get_text('rawdict')['blocks']:
        for ln in b.get('lines', []):
            for sp in ln['spans']:
                for c in sp['chars']:
                    if c['c'] != '0':
                        continue
                    zeros += 1
                    x0, _, x1, _ = c['bbox']
                    base, h, w = c['origin'][1], 6.1, x1 - x0
                    if mark == 'stroke':
                        p.draw_line((x0 + .27 * w, base - .1 * h), (x1 - .27 * w, base - .9 * h), width=.6)
                    elif mark == 'dot':
                        p.draw_circle(((x0 + x1) / 2, base - h / 2), .75, color=(0, 0, 0), fill=(0, 0, 0))
    m = p.get_pixmap(matrix=pymupdf.Matrix(width / 595, width / 595), alpha=False)
    k = width / 595
    ws = p.get_text('words')
    data = {'text': [w[4].replace('0', '6') for w in ws], 'left': [int(w[0] * k) for w in ws], 'top': [int((w[1] + 2.2) * k) for w in ws],
            'width': [int((w[2] - w[0]) * k) for w in ws], 'height': [int((w[3] - w[1] - 4.4) * k) for w in ws]}
    return Image.frombytes('RGB', (m.width, m.height), m.samples).convert('L'), data, zeros


for mark in ('stroke', 'dot'):
    pic, data, zeros = print_out(mark)
    got = Z.find(pic, data)
    check('every 0 with a %s in it is found, and no 6, 8 or 9' % mark, len(got) == zeros, (len(got), zeros))
    clear = Z.wipe(pic, got)
    inner = lambda g: sum(g.getpixel((int((a[0] + a[2]) / 2 * g.width), int((a[1] + a[3]) / 2 * g.height))) for a in got) / max(1, len(got))
    check('… and is an ordinary 0 after that', inner(pic) < 120 and inner(clear) > 235 and Z.find(clear, data) == [], (inner(pic), inner(clear)))
    small = pic.resize((1654, int(pic.height * 1654 / pic.width)))
    check('… on the page at another size too', inner(Z.wipe(small, got)) > 235, inner(Z.wipe(small, got)))
for face in ('cour', 'helv', 'tiro'):
    pic, data, zeros = print_out('', face)
    check('ordinary 0s are left alone: ' + face, Z.find(pic, data) == [], len(Z.find(pic, data)))

# ── the figures and words of a scan ────────────────────────────────────────────────────────────
f = [{'desc': 'Customs Declaration Fee', 'net': 340.9, 'qty': 160.8, 'rate': 19.3, 'figs': [2.0, 160.8, 323.69, 19.3, 340.9]},
     {'desc': 'Port Charges', 'net': 1463.6, 'qty': 3.0, 'rate': 82.85, 'figs': [2.0, 3.0, 460.25, 82.85, 1463.6]}]
L._before_tax(f)
check('the amount column unreadable: the tax and the total of each line tell it', [(x['net'], x['tax'], x['gross'], x['qty'], x['rate']) for x in f] == [(321.6, 19.3, 340.9, 2.0, 160.8), (1380.75, 82.85, 1463.6, 3.0, 460.25)], f)
f = [{'desc': 'Haulage', 'net': 340.9, 'qty': 2.0, 'rate': 160.8, 'figs': [2.0, 160.8, 340.9]}, {'desc': 'Handling', 'net': 85.0, 'qty': 1.0, 'rate': 85.0, 'figs': [1.0, 85.0, 85.0]}]
L._before_tax(f)
check('… or quantity × price and six per cent on it; a line without tax stays', [(x['net'], x['tax']) for x in f] == [(321.6, 19.3), (85.0, 0.0)], f)
f = [{'desc': 'Haulage', 'net': 850.0, 'qty': 1.0, 'rate': 850.0, 'figs': [1.0, 850.0, 850.0]}, {'desc': 'Handling', 'net': 60.0, 'qty': 2.0, 'rate': 30.0, 'figs': [2.0, 30.0, 60.0]}]
L._before_tax(f)
check('… amounts before tax are left alone', [(x['net'], x.get('tax')) for x in f] == [(850.0, None), (60.0, None)], f)
r = L.read(C.from_text('SAMPLE FORWARDING SDN BHD\nTAX INVOICE\nBill No,          Inv, Date\nGX-17577          December 19, 2026\nNo    Details    Total (RM)\n1    Agency Fee    435.00\nTOTAL    435.00'))
check('a comma read for the full stop of a label', (r['no'], r['date']) == ('GX-17577', '19/12/2026'), (r['no'], r['date']))
for t, w in (('Destutfing Charges', 'Destuffing Charges'), ('Billot Lading Fee', 'Bill of Lading Fee'), ('ED! Transmission Fee', 'EDI Transmission Fee'), ('Customs Deciaraton Fee', 'Customs Declaration Fee'),
             ('MobileCrane50Ton', 'Mobile Crane 50 Ton'), ('Example Haulage WXY1234', 'Example Haulage WXY1234'), ('Transportation subject to 26% FAF surcharge', 'Transportation subject to 26% FAF surcharge'), ('FCA Example Port', 'FCA Example Port')):
    check('a fee word of a scan: ' + t, L.spelled(t) == w, L.spelled(t))
for t, w in (('f/entr', '/cntr'), ('per Shot', 'per shpt'), ('per 46HC', 'per 40HC'), ('26 ft lorry', '26 ft lorry'), ('per CBM', 'per CBM'), ('/nr', '/hr'), ('for', 'for'), ('the', 'the'), ('Tf incurred', 'If incurred'), ('id Ton Lorry', '10 Ton Lorry'), ('per case', 'per case')):
    check('a unit of a scan: ' + t, Q.ocr_fix([{'cells': [{'t': t}]}])[0]['cells'][0]['t'] == w, Q.ocr_fix([{'cells': [{'t': t}]}])[0]['cells'][0]['t'])

for t in ('for', 'far', 'Ihe', 'ioe'):                                       # "/hr" on a photocopy, in a line with a price
    row = [c['t'] for c in Q.ocr_fix([{'cells': [{'t': x} for x in ('Forklift Hire', t, '1', '90.00')]}])[0]['cells']]
    check('the unit of a line with a price: ' + t, row == ['Forklift Hire', '/hr', '1', '90.00'], row)
w = lambda t, c, x=100: (x, 50.0, x + 5.0 * len(t), 60.0, t, c)
got, unsure = PW.agree([[w('638.200', 46.0)], [w('638.200', 32.0)], [w('638.20', 95.0)]])
check('a last digit read twice is no other amount', [g[4] for g in got] == ['638.20'] and not unsure, (got, unsure))
got, unsure = PW.agree([[w('24.955', 90.0)], [w('24.955', 92.0)], [w('24.95', 80.0)]])
check('... and a weight keeps its three decimals', [g[4] for g in got] == ['24.955'], (got, unsure))
got, unsure = PW.agree([[w("'hr", 19.0)], [w('hr', 8.0)], [w("'hr", 19.0)]])
check('a unit all readings see faintly is kept', [g[4] for g in got] == ['/hr'], got)

# ── ruled lines a photocopier broke into dashes ──────────────────────────────────────────────────
half = Image.new('L', (1240, 200), 255)
dr = ImageDraw.Draw(half)
for x in range(90, 1150, 14):                                                # a dashed line
    dr.rectangle((x, 60, x + 7, 62), fill=0)
for x in range(90, 1150, 31):                                                # a line of which only dots are left
    dr.rectangle((x, 120, x + 3, 122), fill=0)
dark = half.point(lambda v: 255 if v < 165 else 0)
gone = O._broken(dark, 10)
check('a dashed and a dotted ruled line are found', gone and gone.crop((0, 55, 1240, 68)).histogram()[255] > 1200 and gone.crop((0, 115, 1240, 127)).histogram()[255] > 300, gone and gone.getbbox())
page = sheet(2480)
g = O._grey(page).reduce(2)
gone = O._broken(g.point(lambda v: 255 if v < 165 else 0), max(9, int(g.width / 120)))
check('the commas and tails of the words are no ruled line', gone is None, gone and (gone.getbbox(), gone.histogram()[255]))
line = Image.new('L', (1240, 60), 255)                                       # words whose tails and commas are the only thing at their height
dr = ImageDraw.Draw(line)
for x in range(60, 700, 24):
    dr.rectangle((x, 20, x + 14, 34), fill=0)
    if x % 48 == 12:
        dr.rectangle((x + 4, 34, x + 9, 39), fill=0)
gone = O._broken(line.point(lambda v: 255 if v < 165 else 0), 10)
check('... nor in a line full of them', gone is None or gone.crop((0, 0, 1240, 36)).histogram()[255] == 0 and gone.histogram()[255] < 12, gone and (gone.getbbox(), gone.histogram()[255]))

# ── a heading between the fees of a scan whose rows stand close together ─────────────────────────
cell = lambda t, x: {'t': t, 'x0': x, 'x1': x + 5 * len(t)}
rows = [['Description of Charges', 'Rate', 'Basis'], ['Low Sulphur Surcharge', 'RM 330.00', 'per 40HC'], ['Ocean Freight LCL', 'RM 220.50', 'per CBM'], ['Port Klang charges'], ['Terminal Handling Charge', 'RM 625.00', 'per 40HC'],
        ['Export Declaration K2', 'RM 115.00', 'SET'], ['EDI Fee', 'RM 50.00', '/shpt'], ['Lift on and lift off'], ['Handling Fee', 'RM 90.00', 'SET']]
doc = lambda ocr: {'pages': [{'page': 1, 'ocr': ocr, 'width': 595, 'lines': [{'y': 100 + 13.5 * i, 'cells': [cell(t, x) for t, x in zip(r, (45, 300, 420))]} for i, r in enumerate(rows)]}]}
got = [(l.get('description'), l.get('section')) for l in T.reading(doc(True))['lines']]
check('"Port Klang charges" is a heading, not the end of the fee above it', ('Ocean Freight LCL') in [d for d, _ in got] and any(d == 'Terminal Handling Charge (40HC)' and 'Port Klang' in str(s) for d, s in got), got)   # 1D22: the size in the unit column goes into the name

# ── small losses that cost a whole fee ─────────────────────────────────────────────────────────
rows = [['Item Charges', 'Basis', 'Total (RM)'], ['1', 'Crane 50 Ton', '/day', '3,025.50'], ['2', 'Forwarding Fee', 'per shipment', '340.00'], ['3', 'Ocean Freight - 40HC', '/cntr', 'PAS CYA OV 0}'], ['4', 'EDI Fee', 'Per Shpt', '40.50'],
        ['5', 'Waiting Time', 'HOUR', 'If incurred']]
at = {3: (45, 300, 420), 4: (45, 75, 300, 420)}
doc = {'pages': [{'page': 1, 'ocr': True, 'width': 595, 'lines': [{'y': 100 + 14 * i, 'cells': [cell(t, x) for t, x in zip(r, at[len(r)])]} for i, r in enumerate(rows)]}]}
got = T.reading(doc)['lines']
check('two headings that came as one ("Item Charges") still head the table', [(x['description'], x['rate']) for x in got][:2] == [('Crane 50 Ton', 3025.5), ('Forwarding Fee', 340.0)], got)
check('a fee whose price is no figure stays, without a price, and is said', any(x['description'] == 'Ocean Freight - 40HC' and x['rate'] is None and x.get('_garbled') for x in got) and len(got) == 5, [(x['description'], x['rate'], x.get('cond')) for x in got])
check('… but one with a condition is no such fee', not any(x.get('_garbled') for x in got if x['description'] == 'Waiting Time'), got)
for t, w in (('MYR 1, 272. 00', 'MYR 1,272.00'), ('TOTAL SERVICE TAX: MYR 72. 00', 'TOTAL SERVICE TAX: MYR 72.00'), ('LOT 12, 875 JALAN CONTOH', 'LOT 12, 875 JALAN CONTOH'), ('1. 20 Ton Lorry', '1. 20 Ton Lorry'), ('Dec 12, 2026', 'Dec 12, 2026')):
    check('an amount read in pieces: ' + t, [c.t for c in C.from_text(t)[0].cells] == [w], [c.t for c in C.from_text(t)[0].cells])
reading = lambda wide: [(1.9, 130.2, 14.3, 134.8, 'Port', 96.0), (16.2, 130.2, 39.7 if wide else 32.4, 136.2, 'Klang', 96.0), (33.1, 129.0, 38.7, 137.2, 'to', 96.0), (42.1, 129.9, 52.7, 134.8, 'Example', 95.0)]
got = [w[4] for w in sorted(PW.agree([reading(True), reading(False), reading(True)])[0])]
check('a small word whose box lies in its neighbour\'s is not lost', got == ['Port', 'Klang', 'to', 'Example'], got)
for t, w in (('TGHU9726517', ''), ('TGHUST26S17', ''), ('SIU260713', 'SIU260713'), ('EFL/INV/2026/6140', 'EFL/INV/2026/6140')):
    check('a container is no invoice number: ' + t, L.as_number(t) == w, L.as_number(t))
check('the number of something else, its name misread', [x[2] for x in L.find_labels('Comainer No: TGHU9726517')] == ['x'] and [x[2] for x in L.find_labels('Imvoice No : SI123')] == ['no'], (L.find_labels('Comainer No: TGHU9726517'), L.find_labels('Imvoice No : SI123')))

print('1D03 photos:', P, 'passed,', F, 'failed')
sys.exit(1 if F else 0)
