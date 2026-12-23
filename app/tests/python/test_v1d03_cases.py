"""1D03 · "What if …" — papers that are not an ordinary one-page invoice in ringgit: two pages, brought forward, US dollars, ringgit
and sen in two columns, a statement or a receipt among the invoices, a deposit, lines free of charge, a copy with a line twice or
two amounts that changed places. Every document is made up here; no key, no network, no Tesseract needed."""
import json
import os
import re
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

import invoice_layout as L  # noqa: E402
import invoice_scanner as sc  # noqa: E402
import page_cells as C  # noqa: E402


def page(d, rows, y=50):
    """rows: lists of (x, text) — or (x, text, 'r') for a figure that ends at x."""
    p = d.new_page(width=595, height=842)
    for r in rows:
        for c in r:
            x = c[0] - (pymupdf.get_text_length(c[1], fontname='helv', fontsize=9) if len(c) > 2 else 0)
            p.insert_text((x, y), c[1], fontsize=9)
        y += 14


def pdf(*pages):
    d = pymupdf.open()
    for r in pages:
        page(d, r)
    return d.tobytes()


def head(title='INVOICE', label='Invoice No', no='SI-26-0713'):
    return [[(45, 'SAMPLE FORWARDING SDN BHD')], [(45, '(Co. Reg. No: 201201036779 (425527-T))')], [(45, 'Lot 12, Jalan Contoh 4, 47000 Example Town. Tel: 03-8667 4394')], [(400, title)],
            [(45, 'Bill To: BOILERMECH SDN BHD'), (350, label), (450, ': ' + no)], [(45, 'LOT 1, EXAMPLE INDUSTRIAL PARK'), (350, 'Date'), (450, ': 12/12/2026')], []]


def table(rows, money='RM', first=1):
    out = [[(45, 'No'), (75, 'Description'), (330, 'Qty'), (400, 'Unit Price'), (500, 'Amount (%s)' % money)]]
    for n, (d, q, p, a) in enumerate(rows, first):
        out.append([(45, str(n)), (75, d), (330, q), (440, p, 'r'), (548, a, 'r')])
    return out


tot = lambda *r: [[(400, a), (548, b, 'r')] for a, b in r]
TWO = [('Ocean Freight 40HC', '2', '120.00', '240.00'), ('Documentation Fee', '1', '50.00', '50.00')]


def scan(*pages):
    r = sc.scan_pdf(pdf(*pages), '', True)
    inv = r.get('invoices') or []
    return inv, r


def nets(i):
    return [f.get('netRM') for f in i.get('fees') or []]


said = lambda i: ' | '.join(str(w) for w in i.get('ocrWarnings') or [])

# ── more than one page ──────────────────────────────────────────────────────────────────────────────────────
inv, r = scan(head() + table(TWO) + tot(('Carried Forward', '290.00')) + [[(45, 'Page 1 of 2')]],
              head() + table([], first=3) + tot(('Brought Forward', '290.00')) + [[(45, '3'), (75, 'Trucking to Example Port'), (330, '1'), (440, '650.00', 'r'), (548, '650.00', 'r')]] + tot(('TOTAL', '940.00')))
check('brought forward is no charge', len(inv) == 1 and nets(inv[0]) == [240.0, 50.0, 650.0] and inv[0]['summary']['netRM'] == 940.0 and inv[0]['tableCheck']['validated'], [(i['invoiceRef'], nets(i), i['summary']) for i in inv])
NEXT = [[(45, '3'), (75, 'Trucking to Example Port'), (330, '1'), (440, '650.00', 'r'), (548, '650.00', 'r')]]
inv, r = scan(head() + table(TWO) + [[(45, 'continued on next page')]], NEXT + tot(('Sub Total', '940.00'), ('SST 8%', '75.20'), ('TOTAL', '1,015.20')) + [[(45, 'E. & O. E.')]])
check('the next page without a number of its own belongs to the invoice when the two add up', len(inv) == 1 and nets(inv[0]) == [240.0, 50.0, 650.0] and inv[0]['summary']['grossRM'] == 1015.2 and inv[0]['pages'] == [1, 2] and not r.get('otherPages'),
      ([(i['invoiceRef'], nets(i), i['summary']) for i in inv], r.get('otherPages')))
check('… and no line still says that it does not add up', not any('do not add up' in str(w) for f in inv[0]['fees'] for w in f.get('warnings') or []), [f.get('warnings') for f in inv[0]['fees']])
inv, r = scan(head() + table(TWO), NEXT + tot(('TOTAL', '777.00')))
check('one that does not add up is not added, but said', len(inv) >= 1 and nets(inv[0]) == [240.0, 50.0] and 'Page 2 has no invoice number and lists charges of RM 650.00' in said(inv[0]), (said(inv[0]), [nets(i) for i in inv]))
inv, r = scan(head() + table(TWO), head() + tot(('Sub Total', '290.00'), ('SST 8%', '23.20'), ('TOTAL', '313.20')))
check('the totals alone on the last page', len(inv) == 1 and (inv[0]['summary']['netRM'], inv[0]['summary']['sstRM'], inv[0]['summary']['grossRM']) == (290.0, 23.2, 313.2), inv and inv[0]['summary'])
inv, r = scan(head() + table(TWO) + tot(('TOTAL', '290.00')), head('INVOICE', 'Invoice No', 'SI-26-0714') + table([('Handling', '1', '80.00', '80.00')]) + tot(('TOTAL', '80.00')))
check('two invoices stay two', [(i['invoiceRef'], nets(i)) for i in inv] == [('SI-26-0713', [240.0, 50.0]), ('SI-26-0714', [80.0])], [(i['invoiceRef'], nets(i)) for i in inv])

# ── money that is not ringgit ───────────────────────────────────────────────────────────────────────────────
usd = head() + table([('Ocean Freight 40HC', '2', '1,200.00', '2,400.00'), ('Documentation Fee', '1', '50.00', '50.00')], 'USD')
inv, r = scan(usd + tot(('TOTAL USD', '2,450.00')))
check('US dollars never pass for ringgit', nets(inv[0]) == [None, None] and inv[0]['summary']['netRM'] is None and 'This invoice is in USD (total USD 2,450.00)' in said(inv[0]) and not inv[0]['tableCheck']['validated'], (nets(inv[0]), said(inv[0])))
check('… what is printed is said on each line', all('printed USD' in ' '.join(f['warnings']) for f in inv[0]['fees']), [f['warnings'] for f in inv[0]['fees']])
inv, r = scan(usd + tot(('TOTAL USD', '2,450.00'), ('Exchange Rate', '4.4500'), ('TOTAL RM', '10,902.50')))
check('with its rate the invoice is turned into ringgit', nets(inv[0]) == [10680.0, 222.5] and inv[0]['summary']['netRM'] == 10902.5 and [f['exRate'] for f in inv[0]['fees']] == [4.45, 4.45] and [f['unitPrice'] for f in inv[0]['fees']] == [1200.0, 50.0], (nets(inv[0]), inv[0]['summary']))
inv, r = scan(usd + [[(45, 'Page 1 of 2')]], head() + table([('Trucking', '1', '100.00', '100.00')], 'USD', 3) + tot(('TOTAL USD', '2,550.00'), ('Exchange Rate', '4.4500'), ('TOTAL RM', '11,347.50')))
check('the rate stands on the second page', len(inv) == 1 and nets(inv[0]) == [10680.0, 222.5, 445.0] and inv[0]['summary']['netRM'] == 11347.5, [(nets(i), i['summary']) for i in inv])
inv, r = scan(head() + [[(45, 'No'), (75, 'Description'), (300, 'USD'), (360, 'Ex. Rate'), (500, 'Amount (RM)')], [(45, '1'), (75, 'Ocean Freight 40HC'), (320, '1,200.00', 'r'), (390, '4.4500', 'r'), (548, '5,340.00', 'r')]] + tot(('TOTAL (RM)', '5,340.00')))
check('a price in dollars beside an amount in ringgit is a ringgit invoice', nets(inv[0]) == [5340.0] and not inv[0].get('foreign'), (nets(inv[0]), inv[0].get('foreign')))
R = C.from_text('''SAMPLE FORWARDING SDN BHD
INVOICE
Invoice No : SI-26-0713    Date : 12/12/2026
No    Particulars    Qty    RM    Sen
1    Storage Charges    1    35    00
2    Lorry 10 Ton to Example Town    1    1,515    00
3    Customs Clearance (Import K1)    1    165    20
Amount Due    1,715    20''')
x = L.read(R)
check('ringgit and sen in two columns', x['proved'] and [f['net'] for f in x['rows']] == [35.0, 1515.0, 165.2] and x['gross'] == 1715.2, ([f['net'] for f in x['rows']], x['gross']))
x = L.read(C.from_text('\n'.join(' '.join(['1;515' if w == '1,515' else w for w in ln.split(' ')]) for ln in '\n'.join(r_.wide.replace('   ', '    ') for r_ in R).split('\n'))))
check('… the comma of 1,515 read as a semicolon', x['proved'] and [f['net'] for f in x['rows']] == [35.0, 1515.0, 165.2], [f['net'] for f in x['rows']])

# ── papers that are no invoice ──────────────────────────────────────────────────────────────────────────────
st = head('STATEMENT OF ACCOUNT', 'Account No', 'C-1001') + [[(45, 'Date'), (120, 'Invoice No'), (250, 'Description'), (400, 'Debit'), (500, 'Balance')], [(45, '01/11/2026'), (120, 'SI-26-0600'), (250, 'Invoice'), (440, '1,200.00', 'r'), (548, '1,200.00', 'r')]] + tot(('Total Due', '1,200.00'))
for name, pg, kind in (('a statement of account', st, 'STATEMENT OF ACCOUNT'), ('an official receipt', head('OFFICIAL RECEIPT', 'Receipt No', 'OR-26-0713') + [[(45, 'Being payment of Invoice No SI-26-0713')], [(45, 'RM 290.00')]], 'OFFICIAL RECEIPT'),
                       ('a delivery order that names the invoice', head('DELIVERY ORDER', 'D/O No', 'DO-26-0713') + [[(350, 'Invoice No'), (450, ': SI-26-0713')], [(45, '1'), (75, 'Steel structure'), (330, '2 PKGS')]], 'DELIVERY ORDER'),
                       ('a quotation', head('QUOTATION', 'Quotation No', 'Q-26-0713') + table(TWO) + tot(('TOTAL', '290.00')), 'QUOTATION')):
    inv, r = scan(head() + table(TWO) + tot(('TOTAL', '290.00')), pg)
    check(name + ' beside an invoice', [(i['invoiceRef'], nets(i)) for i in inv] == [('SI-26-0713', [240.0, 50.0])] and [o['kind'] for o in r.get('otherPages') or []] == [kind], ([(i['invoiceRef'], nets(i)) for i in inv], r.get('otherPages')))
check('an invoice that names its quotation and delivery order is still one', sc.other_document_page('TAX INVOICE\nInvoice No : SI-1\nQuotation No : Q-1\nDelivery Order : DO-1\n1 Freight 100.00') == '')

# ── lines ───────────────────────────────────────────────────────────────────────────────────────────────────
one = lambda *rows, t=(): scan(head() + list(rows) + tot(*t))[0][0]
i = one(*table([('Haulage to Example Port', '1', '850.00', '850.00'), ('Documentation', '1', 'FOC', 'FOC'), ('Handling', '1', '50.00', '50.00')]), t=[('TOTAL', '900.00')])
check('a line free of charge is no charge and its words go to no other line', [(f['description'].lower(), f['netRM']) for f in i['fees']] == [('haulage to example port', 850.0), ('handling', 50.0)], [(f['description'], f['netRM']) for f in i['fees']])
i = one(*table([('Haulage to Example Port', '1', '850.00', '850.00'), ('Haulage to Example Port', '1', '850.00', '850.00')]), t=[('TOTAL', '1,700.00')])
check('the same charge twice is two charges', nets(i) == [850.0, 850.0], nets(i))
i = one(*table([('Handling Fee', '1', '100.00', '100.00')]), [(75, 'SST 8%'), (548, '8.00', 'r')], *table([('Forwarding Fee', '1', '200.00', '200.00')], first=2)[1:], [(75, 'SST 8%'), (548, '16.00', 'r')], t=[('TOTAL', '324.00')])
check('the tax printed under each line', [(f['netRM'], f.get('sstRM')) for f in i['fees']] == [(100.0, 8.0), (200.0, 16.0)] and i['summary']['grossRM'] == 324.0, ([(f['netRM'], f.get('sstRM')) for f in i['fees']], i['summary']))
i = one(*table([('Haulage to Example Port', '1', '850.00', '850.00')]), t=[('TOTAL', '850.00'), ('Less: Deposit Paid', '(260.00)'), ('Balance Due', '590.00')])
check('a deposit is neither a charge nor a discount', nets(i) == [850.0] and i['summary']['grossRM'] == 850.0 and 'Discount' not in said(i), (nets(i), i['summary'], said(i)))
i = scan(head() + table([('Haulage to Example Port', '1', '850.00', '850.00')]) + tot(('TOTAL', '850.00')) + [[(45, 'RINGGIT MALAYSIA EIGHT HUNDRED AND SIXTY ONLY')]])[0][0]
check('words that say another amount are said, and make no tax', (i['summary']['netRM'], i['summary'].get('sstRM') or 0, i['summary']['grossRM']) == (850.0, 0, 850.0) and 'amount in words says 860.00' in said(i), (i['summary'], said(i)))
i = one(*table([('Haulage to Example Port', '1', '850.00', '1,850.00'), ('Handling', '2', '25.00', '50.00')]), t=[('TOTAL', '1,900.00')])
check('a typed invoice whose price does not fit its amount is shown so', any('Quantity × unit price is not this amount' in w for w in i['fees'][0]['warnings']), i['fees'][0]['warnings'])

# ── a copy of the page with a mistake in it ─────────────────────────────────────────────────────────────────
T = '''SAMPLE FORWARDING SDN BHD
INVOICE
Invoice No : SI-26-0713    Date : 12/12/2026
Item    Description    Qty    Unit Price    Amount (RM)
%s
%s
Please make cheque payable to SAMPLE FORWARDING SDN BHD'''
ROWS = ['1    VGM Submission Fee    1    55.00    55.00', '2    Toll Charges    4    25.00    100.00', '3    Lorry 3 Ton to Example Site    1    695.00    695.00', '4    Port Charges    2    170.00    340.00']
rd = lambda rows, tail='TOTAL (RM)    1,190.00': L.read(C.from_text(T % ('\n'.join(rows), tail)))
sw = [ROWS[0].replace('55.00    55.00', '55.00    695.00'), ROWS[1], ROWS[2].replace('695.00    695.00', '695.00    55.00'), ROWS[3]]
x = rd(sw)
check('two amounts on each other\'s line', x['proved'] and [f['net'] for f in x['rows']] == [55.0, 100.0, 695.0, 340.0] and any('each other' in n for n in x['notes']), ([f['net'] for f in x['rows']], x['notes']))
x = rd(ROWS[:2] + [ROWS[1]] + ROWS[2:])
check('a line copied twice is counted once', x['proved'] and len(x['rows']) == 4 and any('read twice' in n for n in x['notes']), (len(x['rows']), x['notes']))
x = rd(ROWS[1:])
check('a line left out is never made up from the others', not x['proved'] and [f['net'] for f in x['rows']] == [100.0, 695.0, 340.0] and x.get('gaps') == [1], ([f['net'] for f in x['rows']], x['notes'], x.get('gaps')))
R3 = ['2    CFS Charges    2    50.00    100.00', '3    Mobile Crane 50 Ton    1    2,040.00    2,040.00', '4    Port Charges    2    170.00    340.00']
x = rd(R3, 'Total    2,820.00')
check('… not even when a row number times a price makes the difference', not x['proved'] and [f['net'] for f in x['rows']] == [100.0, 2040.0, 340.0], ([f['net'] for f in x['rows']], x['notes']))
x = rd(ROWS, 'TOTAL (RM)    1,140.00\nLess: Deposit Paid    (400.00)\nBalance Due    790.00')
check('a total misread, put right by the balance and the deposit', x['proved'] and x['gross'] == 1190.0 and len(x['rows']) == 4, (x['proved'], x['gross'], x['notes']))
x = rd(ROWS, 'Sub Total    1,190.00\nDiscount    (60.00)\nGrand Total    1,131.00\nRINGGIT MALAYSIA ONE THOUSAND ONE HUNDRED AND THIRTY ONLY')
check('a total misread, put right by the discount and the words', x['proved'] and (x['net'], x['gross'], x['disc']) == (1190.0, 1130.0, 60.0), (x['net'], x['gross'], x['disc'], x['notes']))
check('has the copy the whole page?', [L.has_last_total(C.from_text(T % ('\n'.join(ROWS), t))) for t in ('TOTAL (RM)    1,190.00', 'Sub Total    1,190.00')] == [True, False] and not L.has_last_total(C.from_text((T % ('\n'.join(ROWS), 'TOTAL    1,190.00')).rsplit('\n', 1)[0])))
for t, w in (('CI26?2053', 'CI26?2053'), ('INV-26113693 / December 17, 2026', 'INV-26113693'), ('SI 26 0713', 'SI 26 0713'), ('+: M82001', 'M82001'), ('i SB378697', 'SB378697'), ('€12610537', 'C12610537'), ('12/12/2026', ''), ('????', '')):
    check('a number as it stands: ' + t, L.as_number(t) == w, L.as_number(t))

print('1D03 cases:', P, 'passed,', F, 'failed')
sys.exit(1 if F else 0)
