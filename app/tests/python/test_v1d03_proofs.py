"""1D03 · "What if every reading says the same wrong figure?" — a digit read twice, a sub-total or the tax taken for a charge, a
typewriter's 0 read as an 8 in the line and in the total alike, a month that cannot be, two bills on one sheet, a dash that is a speck.
Every figure is made up here; no key, no network, no Tesseract needed."""
import copy
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
os.environ.pop('ANTHROPIC_API_KEY', None)
os.environ['BM_OCR_PREFETCH'] = '0'
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:700])


import pymupdf  # noqa: E402
from PIL import Image  # noqa: E402

import invoice_layout as L  # noqa: E402
import invoice_scanner as sc  # noqa: E402
import page_cells as C  # noqa: E402
import page_digits as D  # noqa: E402
import page_image as I  # noqa: E402
import page_ocr as O  # noqa: E402
import quote_pages as Q  # noqa: E402
import quote_text_read as T  # noqa: E402


def fee(net, tax=None, gross=None, qty=None, rate=None, desc='Haulage', c=90.0, d=2):
    f = {'desc': desc, 'net': net, 'net_d': d, 'net_c': c, 'raw': desc, 'figs': [v for v in (qty, rate, net, tax, gross) if v is not None], 'more': []}
    for k, v in (('tax', tax), ('gross', gross), ('qty', qty), ('rate', rate)):
        if v is not None:
            f[k] = v
            f[k + '_d'], f[k + '_c'] = (0 if k == 'qty' else 2), c
    return f


def tot(net, tax, gross, words=None):
    return {'net': net, 'tax': tax, 'gross': gross, 'words': words, 'ok': True, 'typed': False, 'cands': [], 'discs': [],
            'lines': [(k, [v], 30 + i, k) for i, (k, v) in enumerate((('net', net), ('tax', tax), ('total', gross))) if v is not None]}


amounts = lambda r: [f['net'] for f in r['rows']]

# ── another column taken for the amounts ─────────────────────────────────────────────────────────
r = L.solve([fee(25.0, desc='Seal Fee'), fee(5.15, rate=85.8), fee(254.7, rate=4245.0), fee(0.0, rate=130.0), fee(98.52, rate=1641.92)], tot(6127.72, 358.37, 6486.09), True)
check('6 per cent of the price, line after line, is the tax and not the amount', r['proved'] and amounts(r) == [25.0, 85.8, 4245.0, 130.0, 1641.92] and r['tax'] == 358.37, (r['proved'], amounts(r), r['tax']))
r = L.solve([fee(5.0, rate=85.8), fee(254.0, rate=4245.0), fee(6227.09)], tot(None, None, 6486.09), True)
check('... and amounts of an eighth of their price at most prove nothing', not r['proved'], amounts(r))
page = '\n'.join(['SAMPLE HAULAGE AGENCY SDN BHD', 'TAX INVOICE', 'Bill To: BOILERMECH SDN BHD', 'Invoice No: SF-26118     Date: 05/12/2026', '',
                  'No     Description     Qty     Unit Price     Amount (RM)', '1     Insurance Premium     1     85.80     85.80', '2     Trailer 40ft Factory to Port     1     4,245.00     4,245.00',
                  'oO     .     Sub Total     4,330.80', '3     Destuffing Charges     1     1,641.92     1,641.92', 'TOTAL (RM)     5,972.72'])
r = L.read(C.from_text(page))
check('a sub-total among the charges is none of them', r['proved'] and amounts(r) == [85.8, 4245.0, 1641.92], (r['proved'], amounts(r)))

# ── amount, tax and total of one line ────────────────────────────────────────────────────────────
f = [fee(585.0, 46.88, 631.8), fee(140.88, 11.2, 151.2), fee(240.0, 19.2, 295.2)]
left = L._row_tax(f)
check('two of the three figures of a line tell the third', left == 0 and [(x['net'], x['tax'], x['gross']) for x in f] == [(585.0, 46.8, 631.8), (140.0, 11.2, 151.2), (240.0, 19.2, 259.2)], f)
r = L.solve([fee(140.08, 11.28, 151.2), fee(1720.0, None, 1720.0), fee(240.0, 19.2, 259.2)], tot(2100.08, 30.48, 2130.56), True)
check('a line that contradicts itself is not proved by the sum', not r['proved'], (r['proved'], amounts(r)))

# ── a 0 with a stroke or a dot, read as an 8 in the lines and in the total ───────────────────────
lines = [fee(140.08, 11.28, 151.2), fee(1720.0, None, 1720.0), fee(240.08, 19.2, 259.2), fee(585.0, 46.88, 631.8)]
r = L._solve(copy.deepcopy(lines), tot(2685.08, 77.2, 2762.28), True, {})
check('taken for a 0 where every line and the total say so', r['proved'] and amounts(r) == [140.0, 1720.0, 240.0, 585.0] and (r['net'], r['tax'], r['gross']) == (2685.0, 77.2, 2762.2), (r['proved'], amounts(r), r['net'], r['tax'], r['gross']))
check('... and it is said', any('typeface' in n for n in r['notes']), r['notes'])
r = L._solve([fee(188.0, 15.04, 203.04), fee(68.5, 5.48, 73.98)], tot(256.5, 20.52, 277.02), True, {})
check('... real 6s and 8s stay as they are', r['proved'] and amounts(r) == [188.0, 68.5] and r['gross'] == 277.02 and not r['notes'], (amounts(r), r['notes']))

r = L._solve([fee(486.0, None, 486.0), fee(120.0, None, 120.0)], tot(686.0, None, 686.0), True, {})
check('... a line of 80.00 that was not seen is never hidden by it', not r['proved'], (r['proved'], amounts(r), r['gross']))
r = L._solve([fee(188.0, 15.04, 203.04), fee(68.5, 5.48, 73.98)], tot(256.5, 20.52, 277.82), True, {})
check('... the total alone misread: the sum before tax and the tax say which', r['proved'] and r['gross'] == 277.02, (r['proved'], r['gross'], r['notes']))

# ── one figure more or less than the total ───────────────────────────────────────────────────────
r = L.solve([fee(25.0), fee(85.8), fee(4245.0), fee(130.08), fee(1641.92)], tot(6127.72, 358.37, 6486.09), True)
check('lines that come to more than a total that proves itself: the one figure is put right', r['proved'] and amounts(r) == [25.0, 85.8, 4245.0, 130.0, 1641.92], (r['proved'], amounts(r)))
r = L.solve([fee(25.0, qty=1, rate=25.0), fee(85.8, qty=1, rate=85.8), fee(4245.0, qty=1, rate=4245.0), fee(130.0, qty=1, rate=130.0), fee(1641.52)], tot(6127.72, 358.37, 6486.09), True)
check('... to less: a line may be missing, so it is only said', not r['proved'] and any(f.get('maybe') == 1641.92 for f in r['rows']), (r['proved'], [f.get('maybe') for f in r['rows']]))
r = L.solve([fee(556.4), fee(40.0, c=64.0, d=0, desc='Handling')], tot(556.4, 33.38, 589.78), True)
check('... a line that is just what is too much: no other figure is changed for it', 556.4 in amounts(r) and 516.4 not in amounts(r), (r['proved'], amounts(r)))
check('a sub-total however it was read', [L.kind_of_total(x) for x in ('Sub Total', 'Suttotal', 'Sub-lotal', 'Sultan', 'Soft loan')] == ['net', 'net', 'net', '', ''], [L.kind_of_total(x) for x in ('Sub Total', 'Suttotal', 'Sub-lotal', 'Sultan', 'Soft loan')])
r = L.solve([fee(25.0), fee(85.8), fee(7.0, c=11.0, d=0, desc='Ref DO 10234'), fee(4245.0)], tot(4355.8, None, 4355.8))
check('a speck without decimals in the amount column is no charge', r['proved'] and amounts(r) == [25.0, 85.8, 4245.0], (r['proved'], amounts(r)))

# ── dates ────────────────────────────────────────────────────────────────────────────────────────
for t, w in (('04.21.2026', ('04/11/2026', '21/04/2026')), ('12/27/2026', ('12/07/2026', '27/12/2026')), ('21.12.2026', ('21/12/2026', '')), ('Dec 21, 2026', ('21/12/2026', ''))):
    check('a month that cannot be: ' + t, L.day_first(t) == w, L.day_first(t))
word = lambda t, x, y, c=95.0: (x, y, x + 4.8 * len(t), y + 9.0, t, c)


def header(date, c):
    ws = [word('SAMPLE FORWARDING SDN BHD', 45, 40), word('TAX INVOICE', 250, 60), word('Invoice No :', 45, 90), word('SF-26118', 110, 90), word('Date :', 300, 90), word(date, 335, 90, c),
          word('Description', 45, 130), word('Amount (RM)', 480, 130), word('Agency Fee', 45, 145), word('435.00', 505, 145), word('TOTAL', 45, 165), word('435.00', 505, 165)]
    return L.read(C.from_words(ws))


r = header('04.21.2026', 45.0)
check('... on a scan the day comes first, and it is said', r['date'] == '04/11/2026' and not r['dateSure'] and r['dateOthers'] == ['21/04/2026'], (r['date'], r['dateSure'], r['dateOthers']))
r = header('04.21.2026', 95.0)
check('... printed clearly it is a month-first date, said as well', r['date'] == '21/04/2026' and not r['dateSure'], (r['date'], r['dateSure'], r['dateOthers']))

# ── two bills on one sheet, a credit note that names its invoice ─────────────────────────────────
B = 'Bill To: BOILERMECH SDN BHD'


def bill(no, date, rows, total, title='CASH BILL / INVOICE', more=()):
    return ['SAMPLE HAULAGE SDN BHD', 'Lot 12, Jalan Contoh 4, 47000 Example Town', title, B, 'Invoice No: ' + no, 'Date: ' + date, *more, [(50, 'No'), (80, 'Description'), (-360, 'Qty'), (-440, 'Rate (RM)'), (-540, 'Amount (RM)')]] + \
        [[(50, str(i)), (80, d), (-360, q), (-440, p), (-540, a)] for i, (d, q, p, a) in enumerate(rows, 1)] + [[(300, 'TOTAL (RM)'), (-540, total)]]


def scan(lines):
    d = pymupdf.open()
    p, y = d.new_page(width=595, height=842), 60
    for ln in lines:
        for x, t in ln if isinstance(ln, list) else [(50, ln)]:
            p.insert_text((x if x > 0 else -x - pymupdf.get_text_length(t, 'helv', 10), y), t, fontsize=10, fontname='helv')
        y += 18
    return sc.scan_pdf(d.tobytes())['invoices']


one = bill('SH-10021', '02/12/2026', [('Lorry Hire 10 Ton', '1', '380.00', '380.00'), ('Overtime', '2', '40.00', '80.00')], '460.00')
two = bill('SH-10022', '03/12/2026', [('Lorry Hire 3 Ton', '1', '250.00', '250.00')], '250.00')
inv = scan(one + ['', ''] + two)
seen = lambda inv: [(v['invoiceRef'], v['invoiceDate'], [f['netRM'] for f in v['fees']], v['pages']) for v in inv]
both = [('SH-10021', '02/12/2026', [380.0, 80.0], [1]), ('SH-10022', '03/12/2026', [250.0], [1])]
check('two bills on one sheet: both are read, each by itself', seen(inv) == both, seen(inv))
check('... each with its own total', [v['summary'].get('netRM') or v['summary'].get('grossRM') for v in inv] == [460.0, 250.0], [v['summary'] for v in inv])
three = bill('SH-10023', '03/12/2026', [('Overtime', '3', '40.00', '120.00')], '120.00')
inv = scan(one + ['', ''] + two + ['', ''] + three)
check('three bills on one sheet: all three', seen(inv) == both + [('SH-10023', '03/12/2026', [120.0], [1])], seen(inv))
inv = scan(one + ['', ''] + one)
check('... the same bill twice (original and copy) is one', [f['netRM'] for f in inv[0]['fees']] == [380.0, 80.0] and not [w for w in inv[0].get('ocrWarnings') or [] if 'Another invoice' in w], inv[0].get('ocrWarnings'))
inv = scan([x.replace('Invoice No: ', 'Credit Note No: ') if isinstance(x, str) else x for x in bill('CN-26118', '12/12/2026', [('THC overcharged', '1', '100.00', '100.00')], '100.00', 'CREDIT NOTE', ('Ref Invoice: SF-26110',))])
check('a credit note has its own number, not that of the invoice it is for', inv[0]['invoiceRef'] == 'CN-26118' and inv[0]['documentType'] == 'CREDIT_NOTE' and not any('SF-26110' in w for w in inv[0].get('ocrWarnings') or []), (inv[0]['invoiceRef'], inv[0].get('ocrWarnings')))

# ── has the number as many digits as were read? ──────────────────────────────────────────────────
d = pymupdf.open()
p = d.new_page(width=595, height=842)
true = ['3,425.00', '120.00', '155.00', '6,335.00', '3,175.50', '175.00', '350.00', '205.00', '580.00', '250.00', '1,468.90', '340.00']
for i, t in enumerate(true):
    p.insert_text((450 - pymupdf.get_text_length(t, 'helv', 10), 100 + 20 * i), t, fontsize=10, fontname='helv')
m = p.get_pixmap(matrix=pymupdf.Matrix(2480 / 595, 2480 / 595), colorspace=pymupdf.csGRAY, alpha=False)
pic = Image.frombytes('L', (m.width, m.height), m.samples)
ws = [(w[0], w[1] + 2.5, w[2], w[3] - 3.0, w[4], 95.0) for w in p.get_text('words')]
check('every number as it is printed', D.Digits(pic, ws, 2480 / 595).count() == {}, D.Digits(pic, ws, 2480 / 595).count())
i, j = [w[4] for w in ws].index('3,175.50'), [w[4] for w in ws].index('580.00')
ws[i] = ws[i][:4] + ('31,175.50', 56.0)
ws[j] = (ws[j][0] + 5.6,) + ws[j][1:4] + ('80.00', 39.0)
got = D.Digits(pic, ws, 2480 / 595).count()
check('a digit read twice and a digit left out are seen in the print', got == {i: '3,175.50', j: '580.00'}, got)

# ── a page on its side whose letters stand in columns too ────────────────────────────────────────
keep = I.lying, I._osd, I._words_seen
seen = iter((1, 2, 129, 0))
I.lying, I._osd, I._words_seen = (lambda img: False), (lambda img: (90, .09)), (lambda img: next(seen))
check('a typewritten page on its side is turned', I.turn(Image.new('L', (80, 60), 255)) == 90)
I.lying, I._osd, I._words_seen = keep

# ── the quotation's number under a stamp ─────────────────────────────────────────────────────────
base = [word('SAMPLE FORWARDING SDN BHD', 45, 40), word('QUOTATION', 250, 75), word('To :', 45, 97), word('BOILERMECH SDN BHD', 70, 97), word('Quotation', 340, 97), word('-263494', 430, 97),
        word('Date :', 340, 110), word('27 December 2026', 375, 110), word('Ocean Freight', 45, 180), word('160.00', 380, 180)]
looks, O._looks = O._looks, lambda crop, h, block=False: ['Quotation Nom QT-263494', 'Quotation NamQT-263494', 'Quotation N @9QT;263492__']
ws = O._head_again([Image.new('L', (1240, 1754), 255)], list(base), 595.0, 0.0)
check('a number read under its label by two looks is put there', [w[4] for w in ws if abs(w[1] - 97) < 1 and w[0] >= 340] == ['Quotation', ':', 'QT-263494'], [w[4] for w in ws])
O._looks = lambda crop, h, block=False: ['Quotation No QT-263494', 'Quotation No QT-283494', 'x']
ws = O._head_again([Image.new('L', (1240, 1754), 255)], list(base), 595.0, 0.0)
check('... looks that do not agree change nothing', ws == base, [w[4] for w in ws])
O._looks = lambda crop, h, block=False: 1 / 0
good = [w[:4] + ('QT-263494', w[5]) if w[4] == '-263494' else w for w in base]
check('... and a number that was read is not looked at again', O._head_again([Image.new('L', (1240, 1754), 255)], list(good), 595.0, 0.0) == good)
O._looks = looks

# ── a speck before a price ───────────────────────────────────────────────────────────────────────
cell = lambda t, x: {'t': t, 'x0': x, 'x1': x + 5 * len(t)}


def quote(rows, ocr=True):
    lines = [{'y': 40.0, 'cells': [cell('SAMPLE FORWARDING SDN BHD', 45)]}, {'y': 75.0, 'cells': [cell('QUOTATION', 250)]}, {'y': 97.0, 'cells': [cell('Quotation No 1: OT-263494', 340)]},
             {'y': 160.0, 'cells': [cell('CHARGES', 45), cell('RATE (RM)', 370), cell('UNIT', 440)]}]
    lines += [{'y': 175.0 + 14 * i, 'cells': [cell(a, 45), cell(b, 380), cell(c, 440)]} for i, (a, b, c) in enumerate(rows)]
    return T.reading({'pages': [{'page': 1, 'ocr': ocr, 'lines': lines}]})


rows = [('Ocean Freight - 40HC', '3,175.50', 'per cont'), ('Forklift Hire (if incurred)', '-155.00', 'per hour'), ('Less: special discount', '-200.00', 'lot'), ('Delivery Order Fee', '250.00', '/BL')]
r = quote(rows)
check('a speck before a scanned price is no minus', [l['rate'] for l in r['lines']] == [3175.5, 155.0, -200.0, 250.0], [(l['description'], l['rate']) for l in r['lines']])
check('... and QT- is the quotation number whose Q was read as an O', r.get('quotationNo') == 'QT-263494', r.get('quotationNo'))
r = quote(rows, False)
check('... in a typed quotation a minus is a minus', [l['rate'] for l in r['lines']][1] == -155.0, [(l['description'], l['rate']) for l in r['lines']])

# ── names a bad fax leaves ───────────────────────────────────────────────────────────────────────
name = lambda t, price='90.00': Q.ocr_fix([{'cells': [{'t': t}, {'t': price}]}])[0]['cells'][0]['t']
for t, w in (('Rill of hading Mee', 'Bill of Lading Fee'), ('EPI Fee', 'EDI Fee'), ('10 Ton Tarry to Site', '10 Ton Lorry to Site'), ('Isport Customs Clearance', 'Import Customs Clearance'), ('Lashing and Seouring', 'Lashing and Securing'),
             ('Landing Fee', 'Landing Fee'), ('Boarding Fee', 'Boarding Fee'), ('D/O CHARGES', 'D/O CHARGES'), ('Forwarding Fees', 'Forwarding Fees'), ('Tail Gate Lorry', 'Tail Gate Lorry'), ('Example Valley Charges', 'Example Valley Charges')):
    check('a fee as a whole: ' + t, name(t) == w, name(t))
check('... only on a line with a price', name('Rill of hading Mee', 'words') == 'Rill of hading Mee', name('Rill of hading Mee', 'words'))
for t, c, w in (('Otee Rcignntttem', 90, True), ('Ocean Freight 40HC', 20, False), ('Lori Sewa ke Tapak', 90, False), ('Lori Sewa ke Tapak', 30, True)):
    check('letters that make no words: %s (%d)' % (t, c), L.garbled(t, c) == w, L.garbled(t, c))
doc = {'pages': [{'doubts': [{'t': 'LQ26005015', 'alt': ['1026005035', 'LO26005015', '22-Dec-2026']}, {'t': '325.00', 'alt': ['125.00']}]}]}
check('the number of the quotation in more than one reading', T.ref_doubt(doc, 'LQ26005015') == ['1026005035', 'LO26005015'] and T.ref_doubt(doc, 'QT-1') == [], T.ref_doubt(doc, 'LQ26005015'))

# ── a heading as far down as the next price, an address whose comma was lost ─────────────────────
rows = [T.Row([cell(t, 45)] + ([cell(p, 380)] if p else []), page=1, y=y, ocr=True) for t, p, y in (
    ('Ocean Freight - 40HC', '3,245.00', 100), ('Low Sulphur Surcharge', '330.00', 115), ('Ocean Freight LCL', '220.50', 130), ('Port Example charges', '', 143.4), ('Terminal Handling Charge', '625.00', 158.4), ('EDI Fee', '50.00', 173))]
check('a heading between the prices of a fax', T._wrap_room(rows, rows[3], {'description': 'Ocean Freight LCL'}) < 13.4, T._wrap_room(rows, rows[3], {'description': 'Ocean Freight LCL'}))
f = {'description': 'Transportation', 'note': 'To: Example Sdn Bhd, Lot 1', 'unit': 'TRIP', 'rate': 2500.0, 'qty': None, 'cond': '', 'includes': []}
T._continue(f, T.Row([cell('North Example Land District', 45)], page=1, y=200, ocr=True), {'cols': [('desc', 40, 300), ('rate', 370, 420)]})
check('a line of the address stays with the address', f['description'] == 'Transportation' and f['note'].endswith('Land District'), f)

# ── a date in two pieces, how much cargo there is, "/hr" ─────────────────────────────────────────
check('a figure of the date standing apart', T.iso_date('26/1 1/2026') == '2026-11-26' and L.scan_date('Date : 05.1 2.2026') == '05/12/2026', (T.iso_date('26/1 1/2026'), L.scan_date('Date : 05.1 2.2026')))
lines = [{'y': 150.0, 'cells': [cell('Cargo : 2 packages of boiler parts, 12.35 QRM, 7500 KGS', 45)]}, {'y': 160.0, 'cells': [cell('CHARGES', 45), cell('RATE (RM)', 370), cell('UNIT', 440)]},
         {'y': 175.0, 'cells': [cell('Unstuffing Charges', 45), cell('50.00', 380), cell('/CBM', 440)]}]
r = T.reading({'pages': [{'page': 1, 'ocr': True, 'lines': lines}]})
check('how much cargo there is costs nothing', [(l['description'], l['rate']) for l in r['lines']] == [('Unstuffing Charges', 50.0)], [(l['description'], l['rate']) for l in r['lines']])
check('... and "12.35 CRM" is 12.35 CBM', name('Cargo : 2 packages, 12.35 CRM, 7500 KGS') == 'Cargo : 2 packages, 12.35 CBM, 7500 KGS', name('Cargo : 2 packages, 12.35 CRM, 7500 KGS'))
import page_words as W  # noqa: E402
row = [word('Forklift Hire', 46, 50), word('100.50', 379, 50), word('or', 421, 50, 45.0)]
got, _ = W.agree([row, row[:2] + [word("'or", 421, 50, 40.0)], row[:2] + [word('ite', 420, 50, 50.0)]])
check('"or" alone in the column after a price is "/hr"', [g[4] for g in sorted(got)][-1] == '/hr', [g[4] for g in got])
row = [word('RM', 300, 50), word('100.00', 316, 50), word('or', 348, 50), word('5%', 361, 50), word('whichever', 375, 50)]
got, _ = W.agree([row, row, row])
check('... in a sentence it is "or"', 'or' in [g[4] for g in got], [g[4] for g in got])

# ── a decimal point that was not seen ────────────────────────────────────────────────────────────
check('"2,37500" has lost its point', W._same('RM2,37500') == 'RM2,375.00' and W._same('12,345') == '12,345', W._same('RM2,37500'))
got, unsure = W.agree([[word('RM237500', 336, 50, 64.0)], [word('RM2,37500', 336, 50, 38.0)], [word('RM237500', 336, 50, 47.0)]])
check('... the reading that saw the comma tells it', [g[4] for g in got] == ['RM2,375.00'] and not unsure, (got, unsure))
doc = {'pages': [{'ocr': True, 'lines': [{'y': 100, 'cells': [cell('10 Ton Lorry to Site', 45), cell('RM 965.00', 330)]}, {'y': 115, 'cells': [cell('Crane 50 Ton', 45), cell('RM237500', 330)]}]}]}
got = T.scan_doubts(doc, {'lines': [{'type': '10 Ton Lorry to Site', 'rate': 965.0}, {'type': 'Crane 50 Ton', 'rate': 237500.0}]})
check('... when none did, the price is given to be checked', got == [{'amount': '237500', 'text': 'Crane 50 Ton', 'other': ['2,375.00']}], got)
blank = Image.new('L', (1240, 1754), 252)
dr = __import__('PIL.ImageDraw', fromlist=['ImageDraw']).Draw(blank)
for x in range(100, 1000, 12):                                               # three short lines of print on a page
    for y in (100, 130, 160):
        dr.line((x, y, x, y + 14), fill=25, width=2)
paper, ink = O._paper(blank)
check('a page with three lines on it is no faded copy', paper == 252 and ink < 130 and O._tone(blank) is blank, (paper, ink))

for t, w in (('RM 720.00 \u2014 Per, Container:', 'RM 720.00 Per Container'), ('100.50 | /cntr', '100.50 /cntr'), ('RM 50.00 - RM 80.00 per trip', 'RM 50.00 - RM 80.00 per trip'), ('RM, 235.00', 'RM 235.00')):
    check('specks between a price and its unit: ' + t, name(t) == w, name(t))
lines = [{'y': 57.0, 'cells': [cell('No. 40, Jalan Contoh 9,492.88 Example Town', 45), cell('Tel: 03-4197 9809', 400)]}, {'y': 160.0, 'cells': [cell('CHARGES', 45), cell('RATE (RM)', 370), cell('UNIT', 440)]},
         {'y': 175.0, 'cells': [cell('Unstuffing Charges', 45), cell('50.00', 380), cell('/CBM', 440)]}]
r = T.reading({'pages': [{'page': 1, 'ocr': True, 'lines': lines}]})
check('an address is no fee', [(l['description'], l['rate']) for l in r['lines']] == [('Unstuffing Charges', 50.0)], [(l['description'], l['rate']) for l in r['lines']])

# ── quantity, price and the words of a line ──────────────────────────────────────────────────────
one = lambda q, p, a, qc, pc, raw='': L.solve([dict(fee(a, qty=q, rate=p), qty_c=qc, rate_c=pc, raw=raw)], tot(a, None, a))['rows'][0]
f = one(2, 20.0, 1040.0, 97, 59)
check('2 x 520.00 whose 5 was not seen: the figure read less surely is the wrong one', (f['qty'], f['rate']) == (2, 520.0), (f['qty'], f['rate']))
f = one(2, 20.0, 1040.0, 90, 90, '2   $20.00   1,040.00')
check('... or the one with the "$" that is a 5', (f['qty'], f['rate']) == (2, 520.0), (f['qty'], f['rate']))
check('... when nothing tells, it is said', one(2, 20.0, 1040.0, 90, 90).get('odd') is True)
W4 = lambda y, *ws: [word(t, x, y) for t, x in ws]
page = W4(40, ('SAMPLE FORWARDING SDN BHD', 45)) + W4(60, ('TAX INVOICE', 250)) + W4(88, ('Invoice No :', 45), ('SF-26118', 110)) + W4(130, ('Qty', 45), ('Description', 90), ('Unit Price', 380), ('Amount (RM)', 480)) + \
    W4(150, ('4.000', 45), ('Waiting Time', 90), ('85.00', 390), ('340.00', 500)) + W4(162, ('(WXY 1234)', 90)) + W4(174, ('4.000', 45), ('Storage Charges', 90)) + W4(180.5, ('95.00', 390), ('380.00', 500)) + W4(192, ('(WXY 1234)', 90)) + \
    W4(215, ('TOTAL', 380), ('720.00', 500))
r = L.read(C.from_words(page))
check('the words of a line on a bent page stand a little above its figures', r['proved'] and [(f['desc'], f['net']) for f in r['rows']] == [('Waiting Time', 340.0), ('Storage Charges', 380.0)], (r['proved'], [(f['desc'], f['net'], f['more']) for f in r['rows']]))

# ── names and numbers a scan leaves in pieces ────────────────────────────────────────────────────
for t, w in (('EVERLINE EXAMPLE MARINE SPN BHD', 'EVERLINE EXAMPLE MARINE SDN BHD'), ('BLUE SAMPLE FREIGHTSDN BHD.', 'BLUE SAMPLE FREIGHT SDN BHD.'), ('JOHNSON SDN BHD', 'JOHNSON SDN BHD'), ('Example Son Trading', 'Example Son Trading')):
    check('a company: ' + t, L._company(t) == w, L._company(t))
for t, w in (('Ocean Freight 46HC', 'Ocean Freight 40HC'), ("Lorry 26' to Site", "Lorry 26' to Site"), ('Mobile Crane 58 Ton', 'Mobile Crane 50 Ton'), ('Boiler parts 68 tons', 'Boiler parts 68 tons')):
    check('a size: ' + t, L.spelled(t) == w, L.spelled(t))
r = L.read(C.from_words([word('SAMPLE FORWARDING SDN BHD', 45, 40), word('TAX INVOICE', 250, 60), word('Inv. No.', 330, 88), word('Inv. Date', 455, 88), word('INV-20261', 330, 98), word('18594', 377, 98), word('28/11/2026', 455, 98),
                             word('Description', 45, 130), word('Amount (RM)', 480, 130), word('Agency Fee', 45, 145), word('435.00', 505, 145), word('TOTAL', 45, 165), word('435.00', 505, 165)]))
check('the white beside a 1 is no space in the number', r['no'] == 'INV-2026118594', (r['no'], r['noOthers']))

# ── what is said is also shown ───────────────────────────────────────────────────────────────────
wb, qr = ((APP / 'web' / f).read_text(encoding='utf-8') for f in ('invoice_workbench.js', 'quote_records.js'))
check('the invoice page says what to check in one short line and beside the field', 'function headerChecks' in wb and 'iw-check-tag' in wb and 'Supplier name read' in wb)
check('... and a tonnage or a description that is hard to read', 'hard to read|check the tonnage|' in wb)
check('the quotation form shows a number read in two ways and a date of years ago', 'f.refOther' in qr and 'Quotation number — or' in qr and 'oldDate(f)' in qr)

check('the quotation form says that the same file or number is saved already, on any route', 'function sameAs(f)' in qr and 'You have this quotation already:' in qr and 'It is the same file.' in qr)

# ── 1D04 · a page in about ten seconds ────────────────────────────────────────────────────────────
import random
import page_clock
import fast_filter
from PIL import ImageFilter
_im = Image.frombytes('L', (97, 61), random.Random(4).randbytes(97 * 61))
check('the quick filters give the same picture as Pillow, to the last pixel', all(_im.filter(getattr(ImageFilter, n)(k)).tobytes() == _im.filter(getattr(fast_filter, n)(k)).tobytes()
      for n, k in (('MaxFilter', 3), ('MaxFilter', 9), ('MinFilter', 5), ('MedianFilter', 3))))
page_clock.stop()
check('no clock, no limit', not page_clock.over(1000))
page_clock.start()
check('a page has about nine seconds before the last look', not page_clock.over(5) and page_clock.over(9.5), page_clock.target())
page_clock.stop()
print('1D03 proofs: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
