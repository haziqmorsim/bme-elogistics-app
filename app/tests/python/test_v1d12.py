"""1D12 · quotations written in sentences and invoices of sixteen layouts, read by the real Claude on the live site: what the second reader
marked for nothing, what took time for nothing. Synthetic pages only."""
import os
import random
import re
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


import ai_page_check as C      # noqa: E402
import ai_page_reader as R      # noqa: E402
import ai_quote_read as A      # noqa: E402
import fee_codes      # noqa: E402
import quote_prose as QP      # noqa: E402
import quote_text_read as Q      # noqa: E402
import service_classifier      # noqa: E402

fees = lambda t: [(l['type'], l['rate'], l['uom']) for l in Q.read_text(t)['record']['lines']]      # noqa: E731

# ── the price a supplier names only to come down from it
NORMAL = 'Our normal rate for a 40ft trailer from Example Works to Example Mill is RM 2,630.00 per trip; however for this project we are happy to reduce it to RM 2,280.00 per trip.'
check('the normal rate is no fee', fees(NORMAL) == [('40ft trailer from Example Works to Example Mill', 2280.0, 'TRIP')], fees(NORMAL))
rec = {'lines': [{'type': 'Trailer', 'rate': 2280.0, 'uom': 'TRIP'}]}
check('… and not said to be left out', Q.left_over(NORMAL, rec) == [], Q.left_over(NORMAL, rec))
STANDARD = 'Our standard rate for a 10 ton lorry is RM 950.00 per trip. Crane is RM 1,200.00 per day.'
check('a standard rate with nothing after it is one', [x[1] for x in fees(STANDARD)] == [950.0, 1200.0], fees(STANDARD))

# ── respectively
check('each price with its own size', fees('Haulage from Example Works to Port Klang is RM 650.00 and RM 980.00 for a 20GP and a 40HC respectively.') ==
      [('Haulage from Example Works to Port Klang (20GP)', 650.0, 'CONT'), ('Haulage from Example Works to Port Klang (40HC)', 980.0, 'CONT')])
check('three of them, sizes first', [(a, b) for a, b, _ in fees('Haulage for 20GP, 40GP and 40HC is RM 650.00, RM 880.00 and RM 980.00 per trip respectively.')] == [('Haulage (20GP)', 650.0), ('Haulage (40GP)', 880.0), ('Haulage (40HC)', 980.0)])
check('we quote', [(a, b) for a, b, _ in fees('We quote RM 650.00 and RM 980.00 for the 3 ton lorry and the 10 ton lorry respectively.')] == [('3 ton lorry', 650.0), ('10 ton lorry', 980.0)])
check('two prices for three things are left as they are', QP._respectively('Haulage for 20GP, 40GP and 40HC is RM 650.00 and RM 980.00 respectively.') is None)

# ── figures of a row
row = lambda t: Q._row_figures(Q.Row([{'t': t, 'x0': 0, 'x1': 900}], page=1, y=0, ocr=False))      # noqa: E731
check('RM2.6k', 2600.0 in row('Crane 25t RM2.6k per day incl operator'), row('Crane 25t RM2.6k per day incl operator'))
check('a date is no price', row('No. SQ26-84339 19 October 2026 Customer') == set(), row('No. SQ26-84339 19 October 2026 Customer'))
check('19 ringgit is', row('Seal RM 19 only') == {19.0}, row('Seal RM 19 only'))

# ── a quotation in sentences, scanned: the quick reading settles it when every price is there and none is over
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import pytesseract
    pytesseract.get_tesseract_version()
    FONT = next(f for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf') if os.path.exists(f))
except Exception as e:      # noqa: BLE001
    print('(no Tesseract or font here: the scanned pages are left out)', e)
    FONT = ''


def page(ps, seed):
    im = Image.new('L', (1654, 2339), 255)
    d, f, y = ImageDraw.Draw(im), ImageFont.truetype(FONT, 27), 120
    for t in ['ALPHA SAMPLE FREIGHT SDN BHD', 'No. SQ26-84339   |   19 October 2026   |   Customer: BOILERMECH SDN BHD', ''] + ps + ['Yours faithfully,']:
        for ln in textwrap.wrap(t, 88) or ['']:
            d.text((110, y), ln, font=f, fill=20)
            y += 44
        y += 22
    im = im.rotate(random.Random(seed).uniform(-.8, .8), fillcolor=255, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(.6))
    return Image.fromarray((np.asarray(im).astype(int) + np.random.RandomState(seed).randint(-12, 13, (2339, 1654))).clip(0, 255).astype('uint8')).convert('RGB')


def record(ls):
    return A.reconcile(A.record_from({'supplier': 'X', 'lines': [{'description': x[0], 'rate': x[1], 'unit': x[2], 'min': x[3] if len(x) > 3 else None} for x in ls]}))


DOCS = [
    (['For your shipment from Port Klang to Example Port, the ocean freight is RM 3,650.00 per 40HC and the terminal handling charge is RM 640.50 per container, while the container seal costs RM 25.00 each.',
      'The bill of lading fee will be RM 185.00 per B/L and we charge RM 35.00 per set for the EDI submission.'],
     [('Ocean freight', 3650, 'CONT'), ('Terminal handling charge', 640.5, 'CONT'), ('Container seal', 25, 'CONT'), ('Bill of lading fee', 185, 'BL'), ('EDI submission', 35, 'SET')]),
    (['Freight for one 20ft container is RM 3,140.00, on top of which a fuel surcharge of 8% of the freight applies.',
      'Marine insurance can be arranged at 0.35% of the cargo value, subject to a minimum premium of RM 80.00. Handling at destination is RM 455.00 per container.'],
     [('Freight 20ft', 3140, 'CONT'), ('Fuel surcharge', 8, '%'), ('Marine insurance', .35, '%', 80), ('Handling at destination', 455, 'CONT')]),
]
if FONT:
    for i, (ps, ls) in enumerate(DOCS):
        look = Q.quick_look([page(ps, i + 1)])
        check('sentences %d: settled' % i, Q.confirms(look, record(ls)), (look['text'], Q.against(look, record(ls)), Q.missed(look, record(ls))))
        bad = [list(x) for x in ls]
        bad[1][1] += 10
        check('sentences %d: a figure read differently is not' % i, not Q.confirms(look, record(bad)))
        check('sentences %d: a fee left out is not' % i, not Q.confirms(look, record(ls[:-1])))

# ── the whole reading with a made-up answer of Claude: right → settled at once, the thorough second reading never begins; wrong twice → said
if FONT:
    import io
    import json
    import ai_agent
    A.enabled = lambda: True
    ai_agent.enabled = lambda: True
    THOROUGH = []
    real = Q.second_look
    Q.second_look = lambda *a: THOROUGH.append(1) or real(*a)

    def pdf(ps, seed):
        b = io.BytesIO()
        page(ps, seed).save(b, 'PDF', resolution=200, quality=85)
        return b.getvalue()

    def answers(ls):
        ai_agent._send = lambda body, deadline=None: {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': json.dumps(
            {'supplier': 'ALPHA SAMPLE FREIGHT SDN BHD', 'lines': [{'description': x[0], 'rate': x[1], 'unit': x[2]} for x in ls]})}]}
    ps, ls = DOCS[0]
    answers(ls)
    got = A.read_record(pdf(ps, 21), 'a.pdf')
    check('right: settled by one look', got.get('seen') and not got['record'].get('unsure') and not got['record'].get('unread') and not THOROUGH, (got.get('took'), got['record'].get('unsure'), got['record'].get('unread'), THOROUGH))
    bad = [list(x) for x in ls]
    bad[0][1] = 3850
    answers(bad)
    got = A.read_record(pdf(ps, 22), 'b.pdf')
    check('wrong twice: said', not got.get('seen') and THOROUGH and (got['record'].get('unsure') or got['record'].get('unread') or got['record'].get('unprinted')), (got.get('took'), got['record'].get('unsure'), got['record'].get('unread')))
    answers(ls[:-1])
    got = A.read_record(pdf(ps, 23), 'c.pdf')
    check('a fee left out twice: said', not got.get('seen') and (got['record'].get('unread') or got['record'].get('unsure')), (got.get('took'), got['record'].get('unread')))
    TAB = ['Seal Fee ........ RM 25.00', 'Documentation Fee ........ RM 185.00', 'Customs Clearance ........ RM 300.00', 'Total ........ RM 510.00']
    tl = [('Seal Fee', 185, 'SHPT'), ('Documentation Fee', 25, 'SHPT'), ('Customs Clearance', 300, 'SHPT')]
    ai_agent._send = lambda body, deadline=None: {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': json.dumps(
        {'supplier': 'ALPHA SAMPLE FREIGHT SDN BHD', 'quotedTotal': {'total': 510}, 'lines': [{'description': x[0], 'rate': x[1], 'unit': x[2]} for x in tl]})}]}
    got = A.read_record(pdf(TAB, 24), 'd.pdf')
    check('two prices that changed places: said though they add up', not got.get('seen') and got['record'].get('unsure'), (got.get('took'), got['record'].get('check'), got['record'].get('unsure')))

# ── invoices
import invoice_scanner as S      # noqa: E402

tax = lambda gross, sst: S.align_summary({'tableCheck': {'validated': True}, 'pages': [1], 'fees': [{'netRM': 2001.49}], 'summary': {'netRM': 2001.49, 'sstRM': sst, 'grossRM': gross}})['summary']['sstRM']      # noqa: E731
check('the printed tax stays beside a rounding line', tax(2121.60, 120.09) == 120.09 and tax(2121.55, 120.09) == 120.09, (tax(2121.60, 120.09), tax(2121.55, 120.09)))
check('a tax misread is still put right by the total', tax(2121.58, 120.04) == 120.09, tax(2121.58, 120.04))
check('SI2026 is not S12026', C.letters_kept('SI2026-73285', 'S12026-73285') and C.letters_kept('CI2026041', 'C12026041'))
check('another figure is another number', not C.letters_kept('SI2026-73285', 'S12026-73286') and not C.letters_kept('CI20260B1', 'CI2026081') and not C.letters_kept('A1234', 'A1235'))
check('a Malay total is a total', bool(R._TOTAL_LINE.search('JUMLAH BESAR (RM)   4,479.20')) and bool(R._TOTAL_LINE.search('GRAND TOTAL 1,060.00')))
s = {'invoices': [{'supplier': 'X', 'origin': '', 'dest': '', 'fees': [{'description': d, 'netRM': 5.0, 'warnings': ['Unrecognized fee description']} for d in
                                                                       ('Caj pengangkutan Example Works ke Example Mill', 'Caj menunggu di tapak', 'Dokumentasi', 'Sewa kren 25 tan')]}]}
service_classifier.fill(s)
fee_codes.refine(s)
got = [(f['code'][:2], f['warnings']) for f in s['invoices'][0]['fees']]
check('Malay fees have the codes of their English names', got == [('02', []), ('02', []), ('04', []), ('04', [])] and s['invoices'][0]['fees'][2]['code'] == '04A', got)

check('English only here', not re.search('[\u4e00-\u9fff]', open(os.path.abspath(__file__), encoding='utf-8').read()))
print('test_v1d12: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
