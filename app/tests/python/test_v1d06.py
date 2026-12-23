"""1D06 · Quotations written as sentences in an e-mail, an e-mail answered with "the rest remains", e-mails saved as .eml, and
invoices whose charges are sentences. Synthetic texts only."""
import io
import os
import sys
import time
from email.message import EmailMessage

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
os.environ.pop('ANTHROPIC_API_KEY', None)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


import quote_text_read as Q      # noqa: E402

# ── one message, its fees: (a word of the name, the price, the unit or None)
SAID = [
    ('phone call', 'As discussed over the phone just now, we are able to arrange a low loader to move your panels at RM 6,800 per trip. The loading will take around 3 hours and anything beyond that is RM 250 per hour. Police escort (2 units) is another RM 1,600.',
     [('loader', 6800, 'TRIP'), ('', 250, 'HOUR'), ('escort', 1600, None)]),
    ('whereas', "Kindly be informed that the freight for 1 x 40'HC stands at USD 780 whereas local charges come to RM 1,150 per container.", [('freight', 780, None), ('local', 1150, 'CONT')]),
    ('tonner', 'The 5 tonner to Example Town is RM 850 and the 10 tonner is RM 1,250. Both prices exclude toll.', [('5 ton', 850, None), ('10 ton', 1250, None)]),
    ('billed back', 'Customs clearance would be RM 350 per set. For duty and SST we will bill you back as per customs receipt.', [('customs', 350, 'SET'), ('duty', None, None)]),
    ('he offers', 'Checked with my trucker. He can only offer RM 1,480 for a 21 ft lorry with crane, inclusive of driver and one helper.', [('lorry', 1480, None)]),
    ('old price', 'Transport per trip increased from RM 2,625 to RM 2,775.', [('transport', 2775, 'TRIP')]),
    ('old in brackets', 'Transport per trip: RM 3,745 (old price RM 3,645)', [('transport', 3745, 'TRIP')]),
    ('three lorries', '3T: RM 520 / 5T: RM 1,180 / 10T: RM 1,600 for one trip.', [('3t', 520, 'TRIP'), ('5t', 1180, 'TRIP'), ('10t', 1600, 'TRIP')]),
    ('at cost after thanks', 'Hi Alex, Thank you for your enquiry. Police escort at cost. Trailer RM 1,490 x 7 trips = RM 10,430.', [('escort', None, None), ('trailer', 1490, 'TRIP')]),
    ('percent and total', 'Just to confirm our earlier conversation: haulage at RM 1,020, plus the fuel adjustment of 18% (RM 183.60), total RM 1,203.60 per container.', [('haulage', 1020, None), ('fuel', 18, '%')]),
    ('a list whose first is the sum of the others', 'Lashing RM 1,550, haulage RM 420 & customs clearance RM 1,130.', [('lashing', 1550, None), ('haulage', 420, None), ('customs', 1130, None)]),
    ('an hour', 'Forklift RM 65 an hour, crane RM 1,300 daily.', [('forklift', 65, 'HOUR'), ('crane', 1300, 'DAY')]),
    ('brackets with a comma', 'We would charge you RM 2,800 for the crane (45 ton, 1 day) and RM 1,100 for the trailer.', [('crane', 2800, None), ('trailer', 1100, None)]),
    ('ex a town', 'ex Example 0.6 m3 : MYR 210 all in', [('ex example', 210, None)]),
    ('in the price already', 'Please note that the shipping line has implemented GRI of USD 200 per container. Our freight will be revised to USD 1,150 per container inclusive of the GRI.', [('freight', 1150, 'CONT')]),
    ('malay', 'Harga trailer 40 kaki RM 2,200 satu trip. Kalau tunggu lebih 3 jam, caj RM 80 sejam. Permit JPJ RM 300.', [('trailer', 2200, 'TRIP'), ('waiting', 80, 'HOUR'), ('permit', 300, None)]),
    ('chat', 'alex lorry rm550, wait time first 2 hrs free after that rm60/hr. toll your side pay', [('lorry', 550, None), ('wait', 60, 'HOUR')]),
    ('drawing', 'Price as per attached drawing for wooden case 3.2 x 1.5 x 1.8 m is RM 1,380 each.', [('wooden case', 1380, None)]),
]
for name, text, want in SAID:
    got = Q.reading({'body': text, 'pages': []})['lines']
    ok = len(got) == len(want) and all(w in g['description'].lower() and g['rate'] == v and (u is None or g['unit'] == u) for g, (w, v, u) in zip(got, want))
    check('said: ' + name, ok, [(g['description'], g['rate'], g['unit']) for g in got])

r = Q.reading({'body': 'Trailer RM 700 and lashing RM 100, total RM 800.', 'pages': []})
check('a total of two fees is the total, not the last fee', r['quotedTotal'].get('total') == 800 and [l.get('amount') for l in r['lines']] == [None, None], r['lines'])
r = Q.reading({'body': 'We could offer a package of RM 6,300 which already takes care of the permit, two escort cars and the toll.', 'pages': []})
check('a package and what it takes care of', len(r['lines']) == 1 and len(r['lines'][0]['includes']) == 3, r['lines'])
check('an odd "0.00 each" does not stop the reading', isinstance(Q.reading({'body': 'Total for all 3 deliveries is RM 4,200, meaning RM 00 each.', 'pages': []}), dict))

# ── an answer that changes one price of the quotation under it
OLD = """

From: Example Person <a@example.com>
Sent: Monday, 14 December 2026 9:12 AM
To: Alex <alex@example.org>
Subject: RE: Quotation from Example Works to Example Mill

Dear Alex,

Haulage RM 1,000 per trip
Lashing RM 250
Customs clearance RM 350
Permit RM 150

Regards
Example Person
"""
for said, want in (('Haulage can go down to RM 900, the rest remains.', [900, 250, 350, 150]), ('Ok, lashing RM 200 & permit waived. Others same as before.', [1000, 200, 350, 0]),
                   ('Forklift RM 180 to be added, the rest unchanged.', [1000, 250, 350, 150, 180]), ('Rates remain the same.', [1000, 250, 350, 150])):
    got = Q.reading({'body': 'Hi Alex,\n\n' + said + '\n\nThanks' + OLD, 'subject': 'RE: Quotation', 'pages': []})['lines']
    check('answer: ' + said[:30], [l['rate'] for l in got] == want, [(l['description'], l['rate'], l.get('note')) for l in got])
got = Q.reading({'body': 'Hi Alex,\n\nHaulage RM 900 per trip.\n\nThanks' + OLD, 'subject': 'RE: Quotation', 'pages': []})['lines']
check('a new price alone stands alone', [l['rate'] for l in got] == [900], got)

# ── .eml (new Outlook, Gmail)
import eml_files      # noqa: E402
m = EmailMessage()
m['From'], m['To'], m['Subject'], m['Date'] = 'Example Person <sales@solidexample.test>', 'alex@example.org', 'Quotation from Example Works to Example Mill', 'Tue, 15 Dec 2026 01:30:00 +0000'
m.set_content('Dear Alex,\n\nOur price for a 10 ton lorry is RM 1,350 per trip and waiting is RM 80 per hour after 3 hours.\n\nRegards\nExample Person\nSolid Example Logistics Sdn Bhd')
blob = m.as_bytes()
check('.eml is an e-mail', eml_files.is_mail(blob, 'quote.eml') and not eml_files.is_mail(b'%PDF-1.4 nothing', 'quote.pdf'))
rec = Q.read(blob, 'quote.eml')['record']
check('.eml fees', [l['rate'] for l in rec['lines']] == [1350, 80], rec['lines'])
check('.eml supplier, date, route', 'Solid Example' in rec['supplier'] and rec['quoteDate'] == '2026-12-15' and rec['origin'] == 'Example Works' and rec['destination'] == 'Example Mill', {k: rec.get(k) for k in ('supplier', 'quoteDate', 'origin', 'destination')})
t = time.time()
try:
    Q.read(b'From: a@b.c\nSubject: x\n\n', 'empty.eml')
except Exception as exc:  # noqa: BLE001
    check('an empty e-mail says so', len(str(exc)) > 5, exc)
check('... at once', time.time() - t < 3)

# ── invoices whose charges are sentences
import invoice_prose      # noqa: E402
import invoice_scanner as sc      # noqa: E402
CH = [(['Transportation charges for delivery of economiser 8,500 kg to site as', 'per your PO no. PO-26-1187'], 3915.0), (['Labour charges for lashing, 6 workers x 1 day'], 850.0),
      (['Waiting time for lorry at site from 9.00am to 4.00pm (7 hours', 'less 3 hours free)'], 640.5)]


def invoice(last, numbers, heading, sup='TESTING LOGISTICS SDN BHD'):
    import pymupdf
    doc = pymupdf.open()
    p = doc.new_page()
    right = lambda y, s: p.insert_text((550 - pymupdf.get_text_length(s, fontsize=9), y), s, fontsize=9)
    p.insert_text((50, 45), sup, fontsize=14)
    p.insert_text((250, 90), 'INVOICE', fontsize=13)
    for y, s in ((115, 'Invoice No : EX-26-00118'), (129, 'Date : 10/12/2026'), (143, 'Terms : 30 days')):
        p.insert_text((380, y), s, fontsize=9)
    p.insert_text((50, 115), 'To: BOILERMECH SDN BHD', fontsize=9)
    if heading:
        p.insert_text((80, 175), 'Description', fontsize=9)
        right(175, 'Amount (RM)')
    else:
        p.insert_text((50, 175), 'We hereby bill you for the following:', fontsize=9)
    y = 192
    for i, (ls, a) in enumerate(CH, 1):
        if numbers:
            p.insert_text((50, y), '%d.' % i, fontsize=9)
        for j, l in enumerate(ls):
            p.insert_text((80, y), l, fontsize=9)
            if j == (len(ls) - 1 if last else 0):
                right(y, format(a, ',.2f'))
            y += 12
        y += 8
    p.insert_text((380, y + 10), 'Total', fontsize=9)
    right(y + 10, format(sum(a for _, a in CH), ',.2f'))
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


for last in (True, False):
    for numbers in (True, False):
        for heading in (True, False):
            v = sc.scan_pdf(invoice(last, numbers, heading), '', True)['invoices'][0]
            got = [(f['description'], f['netRM']) for f in v['fees']]
            check('sentence invoice last=%s numbers=%s heading=%s' % (last, numbers, heading), got == [(' '.join(l), a) for l, a in CH] and not any('asPrinted' in f for f in v['fees']), got)
check('a new supplier that only resembles a known one keeps its own name', 'TESTING LOGISTICS' in v['supplier'], v['supplier'])


class C:
    def __init__(self, t, x0, x1):
        self.t, self.x0, self.x1 = t, x0, x1


class R:
    exact = True

    def __init__(self, y, *cells):
        self.y, self.h, self.cells = y, 10, [C(*c) for c in cells]

    @property
    def text(self):
        return ' '.join(c.t for c in self.cells)


check('a table with quantities is left to its columns', invoice_prose.charges([R(10, ('Description', 50, 100), ('Qty', 300, 320), ('Amount', 500, 550)), R(22, ('Haulage', 50, 90), ('2', 300, 305), ('900.00', 520, 550)), R(40, ('Total', 400, 420), ('900.00', 520, 550))]) is None)
check('amounts that fit no charge change nothing', invoice_prose.charges([R(10, ('Description', 50, 100), ('Amount', 500, 550)), R(22, ('Haulage to site', 50, 90)), R(34, ('and back', 50, 90))]) is None)
check('nothing on the page', invoice_prose.charges([]) is None)

# ── the pages take .eml, and the new files are English only
for f in ('web/quotation_workbench.js', 'web/supplier_workflow.js', 'web/trip_requests.js'):
    check(f + ' accepts .eml', '.eml' in open(os.path.join(ROOT, f), encoding='utf-8').read())
for f in ('backend/eml_files.py', 'backend/invoice_prose.py', 'backend/quote_prose.py', 'backend/quote_text_read.py'):
    check(f + ' is in English', not any('\u4e00' <= c <= '\u9fff' for c in open(os.path.join(ROOT, f), encoding='utf-8').read()))

print('1D06: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
