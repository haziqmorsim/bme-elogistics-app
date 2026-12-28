"""1D29 · quotations and invoices as suppliers print them and as a scan gives them back: forms without colons, "Fee @ price/unit" lists, a % tax
column, figures without a heading, prices in the name, a letter read as a digit. No AI is asked. Synthetic only."""
import os
import sys
os.environ['BM_AI_OFF'] = '1'
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'backend'), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')]
import ai_quote_read  # noqa: E402
import invoice_qty_price  # noqa: E402
import journey_suggest  # noqa: E402
import quote_text_read as Q  # noqa: E402

ok = bad = 0


def check(name, got, want):
    global ok, bad
    if got == want:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '\n   got ', got, '\n   want', want)


def doc(txt, ocr=False):
    lines = []
    for i, l in enumerate(txt.strip('\n').split('\n')):
        cells = []
        for c in l.split(' | '):
            t, x = c.rsplit('@', 1) if c.rsplit('@', 1)[-1].isdigit() else (c, 40)
            cells.append({'t': t.strip(), 'x0': int(x), 'x1': int(x) + len(t.strip()) * 5})
        lines.append({'y': 50 + 14 * i, 'cells': cells})
    return {'pages': [{'lines': lines, 'ocr': ocr}]}


def read(txt, ocr=False):
    raw = Q.reading(doc(txt, ocr))
    if ocr:
        Q.by_amount(raw)
    return ai_quote_read.reconcile(ai_quote_read.record_from(raw))


def fees(r):
    return [(l.get('type'), l.get('rate'), l.get('qty')) for l in r['lines']]


for ocr in (False, True):
    w = 'scan: ' if ocr else 'text: '
    # a form without colons, two labels on a line; a list of "Fee @ price/unit"
    r = read('''Maple Transport Enterprise@37
FREIGHT QUOTATION@266
To@39 | Boilermech Sdn Bhd@130 | Quotation Ref@298 | SQ2606-852@390
Origin@39 | Port Klang@130 | Validity@298 | 25-12-2026 - 24-01-2027@390
Destination@39 | Manila, Philippines@130 | Payment@299 | 30 days@390
Volume@39 | 4 x 20ft@130
- Ocean Freight @ 4,523.93/cntr@49
- Documentation Fee @ 165/set@50
- Depot Gate Charge @ 41.36/cntr@49
- Handling Charges @ 100.71/shipment@50
£. € 0. E.@49
Rates exclude duty and taxes, demurrage and detention.@49''', ocr)
    check(w + 'the route of a form without colons', (r.get('origin'), r.get('destination')), ('Port Klang', 'Manila, Philippines'))
    check(w + 'the later day of a validity', r.get('validUntil'), '2027-01-24')
    check(w + 'a list of fees at a price', fees(r), [('Ocean Freight', 4523.93, 4.0), ('Documentation Fee', 165.0, None), ('Depot Gate Charge', 41.36, 4.0), ('Handling Charges', 100.71, None)])
    # RM 45.00 is a price, not the size of a container
    r = read('''ALEX LOGISTICS SDN BHD@38
From@39 | Shanghai, China@129 | Valid till@299 | 26.02.2027@389
To@39 | Port Klang@129 | Payment@299 | 30 days@389
CHARGES@39 | CURRENCY@279 | RATE@358 | BASIS@439 | TOTAL@522
TERMINAL HANDLING CHARGE (THC)@39 | MYR@279 | 393.19@374 | Per Container@439 | 393.19@529
SEAL FEE@39 | MYR@280 | 45.00@379 | per cntr@439 | 45.00@534
PORT CHARGES@40 | MYR@280 | 120.00@376 | per cntr@439 | 120.00@531''', ocr)
    check(w + 'a price of 45.00 in a table', fees(r), [('TERMINAL HANDLING CHARGE (THC)', 393.19, None), ('SEAL FEE', 45.0, None), ('PORT CHARGES', 120.0, None)])
    check(w + 'from and to', (r.get('origin'), r.get('destination')), ('Shanghai, China', 'Port Klang'))
    # a column of the tax rate is no price
    r = read('''ALEX LOGISTICS SDN BHD@38
Item@40 | Particulars@75 | Qty@330 | UNIT@390 | Unit Price@470 | SST %@560 | SST Amt@640 | Total (MYR)@734
1@40 | Haulage to port@75 | 2@330 | CONT@390 | 450.00@470 | 6%@560 | 54.00@640 | 954.00@734
2@40 | Documentation Fee@75 | 1@330 | SET@390 | 120.00@470 | 6%@560 | 7.20@640 | 127.20@734
Total (MYR)@600 | 1,081.20@734''', ocr)
    check(w + 'a tax rate column', [x[:2] for x in fees(r)], [('Haulage to port', 450.0), ('Documentation Fee', 120.0)])
    check(w + 'dates are no fees', fees(read('X LOGISTICS SDN BHD@38\nDated : 20 Dec 26@40\nHaulage@40 | RM 850.00@300 | per trip@380\nPermit@40 | RM 60.00@300 | per set@380', ocr)),
          [('Haulage', 850.0, None), ('Permit', 60.0, None)])

# only a scan: a digit too many after RM, a price cut in two, "per bi", a speck before the price, "11" read as "1]", the "=" of the exchange rate lost
r = read('''BLUE HERON AGENCIES SDN. BHD.@41
We are pleased to quote you for 3 x 20ft from Hamburg, Germany to Port Klang, Malaysia as follows:@41
No@41 | Description@70 | Qty@301 | UOM@351 | Unit Price@431 | Amount (RM)@504
2@41 | Terminal Handling Charge (THC)@70 | 3@301 | CONT@350 | RM5570.00@444 | 1,710.00@527
9@40 | Seal Fee@70 | 3@300 | Per Container@350 | RM559.10@448 | 177.30@533
1]@41 | Delivery Order Fee@70 | 1@301 | BL@350 | RM300.00@444 | 300.00@532
Exchange rate: USD 1@40 | RM 4.7@125
Grand Total@400 | 2,187.30@525''', True)
check('scan: a digit too many behind RM', fees(r), [('Terminal Handling Charge (THC)', 570.0, 3.0), ('Seal Fee', 59.1, 3.0), ('Delivery Order Fee', 300.0, None)])
check('scan: it comes to the printed total', (r.get('check') or {}).get('ok'), True)
r = read('''ALEX LOGISTICS SDN BHD@41
We are pleased to quote you for 1 x 20ft from NINGBO to PORT KLANG as follows:@41
Ocean Freight@41 | 3470.00 /container@261
Delivery Order Fee@41 | 290.00 per bi@261
Port Charges@39 | \u00a2 114.21 ctr@261
Handling Charges@41 | 295.00 per shipment@261''', True)
check('scan: per bi, a speck before a price', fees(r), [('Ocean Freight', 3470.0, None), ('Delivery Order Fee', 290.0, None), ('Port Charges', 114.21, None), ('Handling Charges', 295.0, None)])
r = read('X LOGISTICS SDN BHD@41\nHaulage to port@49 | RM1, 219.79@299 | /trip@375 | x 3@459 | 3,659.37@517\nPermit@49 | RM60.00@299 | /set@375 | x 1@459 | 60.00@517', True)
check('scan: a price cut in two', fees(r)[0][:2], ('Haulage to port', 1219.79))

# a fee nobody read is shown; a date is none
rec = {'lines': [{'type': 'Haulage', 'rate': 850.0}]}
check('left over: a fee without a currency', [x['amount'] for x in Q.left_over('Haulage 850.00 per trip\nPort Charges 114.21 xx', rec)], ['RM 114.21'])
check('left over: a date', Q.left_over('Port of Loading : Port Klang Valid till : 17.01.2027', rec), [])

# invoices: the quantity and the price in the name, or in each other's place
doc_ = {'invoices': [{'fees': [{'description': 'DELIVERY ORDER FEE (4 x RM 500.00)', 'rawText': 'DELIVERY ORDER FEE (4 x RM 500.00) 2,000.00', 'netRM': 2000.0}]}]}
invoice_qty_price.fix(doc_)
f = doc_['invoices'][0]['fees'][0]
check('quantity and price in the name', (float(f.get('quantity') or 0), float(f.get('unitPrice') or 0)), (4.0, 500.0))

# an S read as a 1 in the invoice number: put right only when the earlier invoices of the supplier all say so
old = [{'supplier': 'NOVA LOGISTICS', 'invoiceRef': 'SI22960001'}, {'supplier': 'NOVA LOGISTICS', 'invoiceRef': 'SI22960002'}]
for ref, want in (('S122967294', 'SI22967294'), ('SI22967294', 'SI22967294'), ('S12296', 'S12296'), ('8122967294', '8122967294'), ('AB22967294', 'AB22967294')):
    check('invoice number ' + ref, journey_suggest.ref_like_before(ref, 'Nova Logistics', old), want)
check('one earlier invoice proves nothing', journey_suggest.ref_like_before('S122967294', 'Nova Logistics', old[:1]), 'S122967294')

print(f'test_v1d29_reading: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
