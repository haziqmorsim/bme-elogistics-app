"""1C93 · Quotation reading made sturdier — scans, photos, pictures in e-mails and the AI reading. Made-up quotations only
(synthetic names, places and numbers). Scans and photos: a ruled table's lines and the short sides of a total's box are
taken out before OCR, misread words and numbers are put right, a smudge is not a fee, a total's row is not joined to the
note above it; a row whose header was not read still gets its price, quantity and unit right; the route across the sea
within Malaysia is domestic; an e-mail's sent day is the quote date; the file's name says import or export; a fee with no
price carries no SST; the AI is given the file's name and the rules for the direction and the reference."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
os.environ.setdefault('BM_SERVERLESS', '1')
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


import ai_quote_read as A  # noqa: E402
import quote_changes as QC  # noqa: E402
import quote_pages as QP  # noqa: E402
import quote_text_read as T  # noqa: E402
import route_side as RS  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402


def fixed(t):
    return QP.ocr_fix([{'cells': [{'t': t}]}])[0]['cells'][0]['t']


# ── 1 · OCR words and numbers put right ─────────────────────────────────────────────────────────────────────────────
check('"Atcost" read without its space is "At cost"', 'At cost' in fixed('Example Insurance per shipment Atcost S'), fixed('Example Insurance per shipment Atcost S'))
check('a cell edge before it too ("fatcost"), the letters\' case kept', fixed('fatcost') == 'at cost' and fixed('ATCOST') == 'AT COST' and fixed('|Atcost') == 'At cost'
      and fixed('charged at cost.') == 'charged at cost.', (fixed('fatcost'), fixed('ATCOST')))
check('a word that only ends so is left alone', fixed('Flatcost') == 'Flatcost' and fixed('Atcosting') == 'Atcosting')
check('"pershipment" is "per shipment"', fixed('pershipment') == 'per shipment' and fixed('Persons') == 'Persons')
check('a thousands comma read as a point', fixed('= MYR 1.234.56') == '= MYR 1,234.56' and fixed('1.234.567.89') == '1,234,567.89', fixed('= MYR 1.234.56'))
check('a date or a short number is left alone', fixed('21.09.26') == '21.09.26' and fixed('1.5') == '1.5' and fixed('2,004.62') == '2,004.62')
check('a day read as letters before its month', fixed(': 0S NOVEMBER 2026') == ': 05 NOVEMBER 2026' and fixed('3O june 2026') == '30 june 2026', fixed(': 0S NOVEMBER 2026'))
check('a word before a month is left alone', fixed('IS NOVEMBER 2026') == 'IS NOVEMBER 2026' and fixed('Room 0S Nov') == 'Room 0S Nov')
check('a header\'s "VOM" and "Gurr\'" are UOM and Curr', fixed('VOM') == 'UOM' and fixed('Gurr\u2019') == 'Curr', (fixed('VOM'), fixed('Gurr\u2019')))

# ── 2 · ruled lines and the short sides of a box taken out; the letters stay ───────────────────────────────────────
FONT = next((f for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
                         'C:/Windows/Fonts/arial.ttf') if os.path.exists(f)), None)
font = ImageFont.truetype(FONT, 34) if FONT else ImageFont.load_default()
img = Image.new('L', (1800, 600), 255)
d = ImageDraw.Draw(img)
d.line((40, 60, 1760, 60), fill=0, width=3)                 # a table's rows
d.line((40, 120, 1760, 120), fill=0, width=3)
d.line((40, 60, 40, 120), fill=0, width=3)                   # the row's own short sides
d.line((1760, 60, 1760, 120), fill=0, width=3)
d.text((70, 72), 'Example handling fee', font=font, fill=0)
d.text((1500, 72), '15.00', font=font, fill=0)
# a total's box: two lines across, two short sides (a box of one row, too short to be a ruling on its own)
d.rectangle((1180, 300, 1700, 352), outline=0, width=3)
d.text((1220, 308), 'Total', font=font, fill=0)
d.text((1520, 308), '45.67', font=font, fill=0)
d.line((300, 420, 300, 470), fill=0, width=6)               # a letter-like stroke under nothing: not a side
clean, found = QP._erase_rulings(img)
white = lambda box: clean.crop(box).getextrema()[0] > 200
check('the ruled lines are found and taken out', found and white((100, 56, 1700, 66)) and white((100, 116, 1700, 126)))
check('the short sides of a box go too', white((1176, 308, 1186, 346)) and white((1694, 308, 1704, 346)) and white((36, 66, 46, 116)),
      [clean.crop(b).getextrema()[0] for b in ((1176, 308, 1186, 346), (1694, 308, 1704, 346), (36, 66, 46, 116))])
check('the letters and numbers in the box stay', clean.crop((1520, 306, 1640, 350)).getextrema()[0] < 60 and clean.crop((70, 70, 400, 112)).getextrema()[0] < 60)
check('a stroke that meets no line stays', clean.crop((296, 425, 304, 465)).getextrema()[0] < 60)
m = Image.new('L', (60, 60), 0)
md = ImageDraw.Draw(m)
md.line((0, 10, 59, 10), fill=255)
md.line((0, 40, 59, 40), fill=255)
dark = m.copy()
mdd = ImageDraw.Draw(dark)
mdd.line((20, 11, 20, 39), fill=255)                         # meets the line above and the line below: a side
mdd.line((45, 11, 45, 30), fill=255)                         # meets only the line above: a letter's stroke
sides = QP._box_sides(dark, m, 64)
check('a side runs from one line to the next; a stroke from one line only is not one', sides.getpixel((20, 25)) == 255 and sides.getpixel((45, 20)) == 0)
try:
    import invoice_scanner
    has_ocr = invoice_scanner._tesseract_binary_ready() and FONT is not None
except Exception:   # noqa: BLE001
    has_ocr = False
if has_ocr:
    dd = QP._image_data(clean.crop((1100, 280, 1760, 370)), '--psm 6')
    words = [t for t in dd['text'] if str(t).strip()]
    check('with its box gone the total is read', '45.67' in words and 'Total' in words, words)
else:
    print('(no Tesseract or font here: the OCR read of the box is not checked)')

# a word OCR is unsure of is kept when it is a well-formed amount or a reference
fake = {'text': ['Total', '1234.56', '\u2014QT26000001', 'x~', '15'], 'conf': ['95', '19', '4', '3', '2'],
        'left': [10, 200, 400, 600, 700], 'top': [10, 10, 10, 10, 10], 'width': [60, 80, 120, 20, 20], 'height': [20, 20, 20, 20, 20]}
_saved = (QP._image_data, getattr(sys.modules.get('invoice_scanner'), '_tesseract_binary_ready', None))
QP._image_data = lambda im, cfg: fake
try:
    import invoice_scanner
    invoice_scanner._tesseract_binary_ready = lambda: True
    got = [w[4] for w in QP._ocr_words(None, Image.new('L', (900, 300), 255))]
finally:
    QP._image_data = _saved[0]
    if _saved[1]:
        invoice_scanner._tesseract_binary_ready = _saved[1]
check('an unsure amount and an unsure reference are kept; noise is not', '1234.56' in got and 'QT26000001' in got and 'x~' not in got and '15' not in got, got)


# ── 3 · rows of a scan ────────────────────────────────────────────────────────────────────────────────────────────
def doc(*rows, ocr=True, body='', **kw):
    """rows: (y, [(text, x0, x1), …]) on one page"""
    return {'body': body, **kw, 'pages': [{'page': 1, 'ocr': ocr, 'lines': [{'y': y, 'cells': [{'t': t, 'x0': a, 'x1': b} for t, a, b in cells]} for y, cells in rows]}]}


def rec_of(d):
    return A.reconcile(A.record_from(T.reading(d)))


def line(rec, word):
    return next((l for l in rec['lines'] if word.lower() in l['type'].lower()), None)


skew = doc((100, [('Example fee one', 50, 160)]), (106, [('50.00', 420, 450)]),
           (120, [('Example fee two', 50, 160)]), (126, [('60.00', 420, 450)]),
           (160, [('*Any cargo of 2.5 tons and above per package will be subject to a heavy surcharge.', 50, 400)]),
           (170, [('6% SST', 437, 470), ('12.34', 550, 569)]),
           (180, [('Grand Total', 408, 500), ('1234.56', 550, 580)]))
texts = [r.text for r in T.rows_of(skew)]
check('a skewed scan\'s prices go back to their names, each name once', 'Example fee one 50.00' in texts and 'Example fee two 60.00' in texts
      and 'Example fee one' not in texts and 'Example fee two' not in texts, texts)
check('the note above a total is read once and not joined to it', sum('heavy surcharge' in t for t in texts) == 1 and not any('heavy' in t and 'SST' in t for t in texts), texts)

nohead = doc((100, [('1.', 40, 48), ('EXAMPLE AGENCY FEE', 60, 200), ('1.', 230, 236), ('SHIPME', 260, 300), ('MYR', 320, 345), ('120.00 1.00', 370, 440),
                    ('120.00 SST-SV', 460, 540), ('6.00', 560, 585), ('7.20', 600, 625), ('127.20', 640, 680)]),
             (116, [('2.', 40, 48), ('EXAMPLE DOCUMENT FEE', 60, 200), ('1', 230, 236), ('SET', 260, 290), ('MYR', 320, 345), ('40.00 1.00', 370, 440),
                    ('40.00 SST-SV', 460, 540), ('6.00', 560, 585), ('2.40', 600, 625), ('42.40', 640, 680)]),
             (132, [('3.', 40, 48), ('EXAMPLE DUTY ON CARGO VALUE', 60, 220), ('1', 230, 236), ('MYR', 320, 345), ('0.00 1.00', 370, 440), ('0.00 SST-NA', 460, 540),
                    ('6.00', 560, 585), ('0.00', 600, 625), ('0.00', 640, 680)]))
raw = T.reading(nohead)
fee = lambda w: next((l for l in raw['lines'] if w in l['description']), {})
check('no header read: the price is the one that times the quantity makes the amount (not the 6.00 tax rate)', fee('AGENCY').get('rate') == 120.0, fee('AGENCY'))
check('no header read: the unit in its own cell', fee('DOCUMENT').get('unit') == 'SET' and fee('DOCUMENT').get('rate') == 40.0, fee('DOCUMENT'))
check('no header read: the quantity before the currency is not a price of 1', fee('DUTY').get('rate') in (None, 0, 0.0), fee('DUTY'))

f = T._finish(T._fee('Example fee', rate=6.0, qty=130.0, amount=130.0, unit='SHPT'), '', '', '', '')
check('a price read under the quantity column is put back (the amount is the price of one)', f['rate'] == 130.0 and not f.get('qty'), f)
f = T._finish(T._fee('Example handling', rate=50.0, qty=1000.0, amount=53.0, unit='UNIT'), '', '', '', '')
check('"1,000" (a misread 1.000) is one when the amount says so', not f.get('qty'), f)
f = T._finish(T._fee('Example cartons', rate=2.0, qty=1000.0, amount=2000.0, unit='UNIT'), '', '', '', '')
check('a real 1,000 stays', f.get('qty') == 1000.0, f)
f = T._finish(T._fee('Example cover (', rate=1.0, unit='SHPT'), '', '', '', '')
check('a bracket a scan left open is trimmed from the name', f['description'] == 'Example cover', f['description'])
check('"Value +10%) x 0.3% OR": the percentage charged is the one multiplied by', T.cell_kind('Value +10%) x 0.3% OR', True)[:2] == ('pct', 0.3), T.cell_kind('Value +10%) x 0.3% OR', True))

HEAD = (60, [('Description', 50, 120), ('Rate', 300, 330), ('Unit', 380, 410), ('Remarks', 460, 520)])
tcell = lambda ocr: T.reading(doc(HEAD, (80, [('Example seal fee', 50, 150), ('50.00', 300, 330), ('SET', 380, 400), ('T', 600, 606)]), ocr=ocr))['lines'][0]
check('a lone "T" on a scan (a table corner) does not mark SST', not tcell(True).get('sst'), tcell(True))
check('a "T" in a PDF\'s own text still does', tcell(False).get('sst') is True, tcell(False))

junk = rec_of(doc(HEAD, (80, [('Example seal fee', 50, 150), ('50.00', 300, 330), ('SET', 380, 400)]),
                  (96, [('\u20181', 50, 60), ('9', 300, 306), ('9', 380, 386)]),
                  (112, [('DO', 50, 66), ('40.00', 300, 330), ('SET', 380, 400)])))
check('a smudge read as a row ("\'1 | 9 | 9") is not a fee; a short name ("DO") is', [l['type'] for l in junk['lines']] == ['Example seal fee', 'DO'], [l['type'] for l in junk['lines']])

inc = rec_of(doc(HEAD, (80, [('Example freight', 50, 150), ('350.00', 300, 340), ('W/M', 380, 410)]),
                 (96, [('Include local charges at origin such as clearance', 50, 280), ('1,234.56', 300, 345)]),
                 (112, [('Example seal fee', 50, 150), ('50.00', 300, 330), ('SET', 380, 400)])))
check('"Include local charges … | 1,234.56" says what the fee above includes; it is not a fee', [l['type'] for l in inc['lines']] == ['Example freight', 'Example seal fee']
      and 'Include local charges' in (line(inc, 'freight').get('note') or ''), inc['lines'])

ton = rec_of(doc((60, [('Description', 50, 120), ('Qty', 250, 270), ('UOM', 300, 330), ('Rate', 380, 410)]),
                 (80, [('Example transportation charges', 50, 200), ('1', 250, 256), ('1 TON', 300, 330), ('270.00', 380, 420)])))
check('"1 TON" under the unit of a transport line is the lorry: per trip', [(l['type'], l['uom'], l['rate']) for l in ton['lines']] == [('Lorry 1 ton', 'TRIP', 270)], ton['lines'])      # 1D45: named by its size

sec = rec_of(doc((40, [('(A) Example shipping charges', 50, 220)]), HEAD,
                 (80, [('Example freight', 50, 150), ('280.00', 300, 340), ('W/M', 380, 410)]),
                 (110, [('(B) Example incidental charges:', 50, 230), ('(Only incur when applicable)', 260, 420)]),
                 (126, [('Description', 50, 120), ('Remarks', 300, 340), ('Curr', 380, 400), ('Amt', 420, 440), ('Unit', 470, 490)]),
                 (142, [('Example examination fee', 50, 170), ('If applicable', 300, 360), ('MYR', 380, 400), ('100.00', 420, 450), ('per shipment', 470, 520)]),
                 (158, [('Example handling', 50, 140), ('(if any)', 300, 340)])))
names = [l['type'] for l in sec['lines']]
check('"(B) Example incidental charges: | (Only incur when applicable)" is a heading, not a fee', not any('incidental' in n.lower() for n in names)
      and line(sec, 'examination') and line(sec, 'examination')['rate'] == 100, names)
check('a fee with a bracketed note and no price stays a fee', line(sec, 'Example handling') is not None, names)

for dash in ('\u2014-', ''):
    opt = rec_of(doc((50, [('Example LCL quotation', 50, 200)]),
                     (70, [('1.', 40, 48), ('Example Freight', 60, 180), (': MYR 300.00 / trip', 200, 330)]),
                     (86, [('a.', 40, 48), ('Standard Lorry', 60, 180), (': MYR 400.00 / trip', 200, 330)]),
                     (102, [('b.', 40, 48), ('Crane Lorry', 60, 180), (': MYR 600.00 / trip', 200, 330)]),
                     (130, [('1.', 40, 48), ('Standard Lorry - MYR 700.00 + SST 6% = MYR 742.00', 60, 380)]),
                     (146, [('2.', 40, 48), ('Crane Lorry ' + dash + ' MYR 900.00 + SST 6% = MYR 954.00' if dash else 'Crane Lorry', 60, 380)]
                      + ([] if dash else [('MYR 900.00 + SST 6% = MYR 954.00', 400, 600)]))))
    check('a total for each option (written "%s"): the other option is an alternative' % (dash or 'in its own cell'),
          line(opt, 'Crane') and line(opt, 'Crane').get('alt') and not line(opt, 'Standard').get('alt'), opt['lines'])

# ── 4 · the quotation's reference, date and direction ─────────────────────────────────────────────────────────────
pic = {'kind': 'email', 'subject': 'RE: Example rates', 'body': 'Dear Sir,\nPlease see our rates below.\nRegards,\nExample Sales',
       'sources': [{'name': 'image001.png', 'pages': [{'page': 1, 'ocr': True, 'lines': [
           {'y': 20, 'cells': [{'t': 'FREIGHT COST QUOTATION', 'x0': 10, 'x1': 200}]},
           {'y': 40, 'cells': [{'t': 'REFERENCE ABCD260001 // XYQ26_19//RFQ: PB1234 Example cargo to Example Port| MYR', 'x0': 10, 'x1': 590}]},
           {'y': 70, 'cells': [{'t': 'Item', 'x0': 10, 'x1': 40}, {'t': 'Price', 'x0': 300, 'x1': 330}, {'t': 'Unit', 'x0': 380, 'x1': 400}]},
           {'y': 90, 'cells': [{'t': 'Example freight', 'x0': 10, 'x1': 120}, {'t': '305.00', 'x0': 300, 'x1': 330}, {'t': 'per cbm', 'x0': 380, 'x1': 420}]}]}]}],
       'pages': [], 'sent': '2026-11-05 16:40'}
mp = T._meta(T.rows_of(pic), pic)
check('"REFERENCE ABCD260001 // XYQ26_19" at the top of a picture in an e-mail is the reference', mp.get('quotationNo') == 'ABCD260001 // XYQ26_19', mp.get('quotationNo'))
check('an e-mail with no date printed: the day it was sent', mp.get('date') == '2026-11-05', mp.get('date'))
fw = dict(pic, subject='FW: Example rates', body='Please see below.\n\nFrom: Example Sales <sales@example.com>\nSent: Tuesday, 3 November 2026 10:00\nTo: Example Buyer\n\nOur rates…')
check('a forwarded e-mail: the day the quotation in it was sent', T._meta(T.rows_of(fw), fw).get('date') == '2026-11-03', T._meta(T.rows_of(fw), fw).get('date'))
short = doc((20, [('Ref PB1234', 10, 100)]), (40, [('Quotation No.:', 10, 90), ('\u2014QT26000001', 100, 200)]), ocr=True)
check('"Quotation No.: —QT26000001" is read past the dash; a short "Ref PB1234" is not taken', T._meta(T.rows_of(short), short).get('quotationNo') == 'QT26000001',
      T._meta(T.rows_of(short), short).get('quotationNo'))
named = doc((20, [('Example Forwarding Sdn Bhd', 10, 200)]), (40, [('Example fee', 10, 100), ('RM 50.00', 300, 340)]), ocr=False, source={'name': 'EXAMPLE IMPORT QUOTATION.pdf'})
check('the file\'s name says IMPORT when the quotation does not', T._meta(T.rows_of(named), named).get('direction') == 'Import', T._meta(T.rows_of(named), named).get('direction'))
check('an e-mail\'s sent time is passed on with it', "'sent': str(msg.get('sent') or '')" in (APP / 'backend' / 'supplier_document_import.py').read_text(encoding='utf-8'))

# ── 5 · across the sea within Malaysia is domestic ────────────────────────────────────────────────────────────────
_ports = RS._PORTS
RS._PORTS = {'mainland': ('XQA',), 'borneo': ('XQB',)}           # made-up port codes, the way forwarders write them
check('places by postcode and port code', RS.side('Lot 1, 40000 Example Town') == 'mainland' and RS.side('Lot 2, 93000 Example Town') == 'borneo'
      and RS.side('EX XQA TO XQB') == 'mainland' and RS.side('XQB') == 'borneo' and RS.side('MYXQB') == 'borneo' and RS.side('Example Port') == '',
      [RS.side(x) for x in ('XQA', 'XQB', 'Example Port')])
RS._PORTS = _ports
check('the Peninsula to Borneo is domestic; the same side is not decided here', RS.direction({'origin': 'Lot 1, 40000 Example Town', 'destination': 'Lot 2, 93000 Example Town'}) == 'Domestic'
      and RS.direction({'origin': 'Lot 1, 40000 Example Town', 'destination': 'Lot 9, 47000 Example Town'}) == ''
      and RS.direction({'origin': 'Example Port', 'destination': 'Lot 2, 93000 Example Town'}) == '')
base = {'supplier': 'Example Forwarding', 'origin': 'Lot 1, 40000 Example Town', 'destination': 'Lot 2, 93000 Example Town',
        'lines': [{'description': 'Example freight', 'rate': 100, 'unit': 'W/M'}]}
check('a form that says "export" from the Peninsula to Borneo: domestic', A.record_from(dict(base, direction='Export'))['direction'] == 'Domestic')
check('no direction read: domestic', A.record_from(dict(base, direction=''))['direction'] == 'Domestic')
check('an import carried on across the sea stays an import', A.record_from(dict(base, direction='Import'))['direction'] == 'Import')
check('abroad to Malaysia is not changed', A.record_from(dict(base, origin='Example Port, Example Country', direction='Import'))['direction'] == 'Import')

# ── 6 · SST: a fee with no price carries none; a misread amount is not a tax rate ──────────────────────────────────
r6 = A.record_from({'supplier': 'Example', 'sstPercent': 1234.56, 'lines': [{'description': 'Example duty', 'rate': None, 'cond': 'cost', 'sst': True},
                                                                             {'description': 'Example others', 'rate': None, 'cond': 'tba', 'sst': True},
                                                                             {'description': 'Example fee', 'rate': 50, 'sst': True},
                                                                             {'description': 'Example storage', 'rate': 5, 'cond': 'if', 'sst': True},
                                                                             {'description': 'Example removal', 'rate': None, 'cond': 'if', 'sst': True}]})
check('no price (at cost, to be advised, "if" with no figure): no SST; priced fees keep theirs', [bool(l.get('sst')) for l in r6['lines']] == [False, False, True, True, False], r6['lines'])
check('an SST percentage that is a misread amount is dropped', r6['sstPercent'] is None and A.record_from({'sstPercent': 6, 'lines': []})['sstPercent'] == 6)
try:
    est = QC.estimate({'lines': [{'type': 'Example fee', 'rate': 100, 'uom': 'SHPT'}, {'type': 'Example discount', 'rate': -5, 'uom': '%', 'pctOf': 'all'}], 'sstPercent': 0}, {})
    check('a minus percentage (a discount) is counted, not a crash', abs(est['total'] - 95) < 0.01, est)
except Exception as exc:   # noqa: BLE001
    check('a minus percentage (a discount) is counted, not a crash', False, repr(exc))

# ── 7 · the AI is given the file's name and the rules ─────────────────────────────────────────────────────────────
tmp = tempfile.mkdtemp(prefix='bm_ac93_')
os.environ['BM_AI_ANSWER_CACHE'] = tmp
os.environ['ANTHROPIC_API_KEY'] = 'test-local'
for k in ('BM_AI_MODEL', 'BM_AI_PROVIDER', 'GEMINI_API_KEY', 'BM_AI_DISABLED', 'BM_AI_QUOTE_READ'):
    os.environ.pop(k, None)
import ai_agent  # noqa: E402

sent = []
ANSWER = {'supplier': 'Example Freight Sdn Bhd', 'quotationNo': 'EF-93', 'date': '2026-12-01', 'mode': 'LCL', 'direction': 'Export',
          'origin': 'Lot 1, 40000 Example Town', 'destination': 'Lot 2, 93000 Example Town', 'sstPercent': 6, 'quotedTotal': {'before': 150, 'sst': 3, 'total': 153},
          'lines': [{'description': 'Example freight', 'rate': 100, 'unit': 'SHPT', 'sst': False},
                    {'description': 'Example BL fee', 'rate': 50, 'unit': 'BL', 'sst': True}]}


def fake_send(body, deadline):
    sent.append(body)
    return {'content': [{'type': 'text', 'text': json.dumps(ANSWER)}], 'usage': {'input_tokens': 10, 'output_tokens': 10}}


ai_agent._send = fake_send
got = A.read_record(b'%PDF-1.4 synthetic quotation EF-93', 'EF-93 EXAMPLE EXPORT QUOTATION.pdf')
first = sent[0]['messages'][0]['content'] if sent else []
check('the AI is told the file\'s name first', first and first[0].get('type') == 'text' and first[0]['text'] == 'File name: EF-93 EXAMPLE EXPORT QUOTATION.pdf', first[:1])
prompt = first[-1]['text'] if first else ''
flat = re.sub(r'\s+', ' ', prompt)
check('the AI\'s rules: domestic within Malaysia, and the reference (never BoilerMech\'s own number)', 'Peninsular Malaysia to Sabah / Sarawak / Labuan (or back) is Domestic' in flat
      and "Never BoilerMech's own PO, project or RFQ number" in flat, flat[-1500:])
check('the AI\'s reading goes through the same checks (Peninsula to Borneo: domestic)', got['record']['direction'] == 'Domestic' and got['record']['check']['ok'], got['record'].get('check'))

# no real names in this file
src = Path(__file__).read_text(encoding='utf-8')
check('this test file has no characters outside English', not re.search(r'[\u3000-\u9fff\uac00-\ud7af]', src))
print(f'test_v1c93_read: {P} passed, {F} failed')
sys.exit(1 if F else 0)
