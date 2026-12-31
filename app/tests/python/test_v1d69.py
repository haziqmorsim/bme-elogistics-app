"""1D69: a fee that costs as much as the others together stays; a discount is taken off; both ends of a route in one line;
a fee with the price of a lorry stays on a lorry quotation; a page of its own asks to sign in again. Synthetic data only."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
import pymupdf
import invoice_scanner as S
import invoice_verification as V
import quote_text_read as T

ok = bad = 0


def check(name, good, got=None):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '' if got is None else repr(got)[:300])


m = lambda v: f'{v:,.2f}'


def paper(head, cols, rows, foot, right):
    d = pymupdf.open()
    p = d.new_page()
    y = 50

    def put(x, t, r=False):
        t = str(t)
        p.insert_text((x - pymupdf.get_text_length(t, fontsize=9) if r else x, y), t, fontsize=9)
    for t in head:
        put(50, t)
        y += 13
    y += 12
    for x, h in cols:
        put(x, h, h in right)
    y += 16
    for r in rows:
        for (x, h), v in zip(cols, r):
            put(x, v, h in right)
        y += 15
    y += 8
    for a, b in foot:
        put(330, a)
        put(520, b, True)
        y += 14
    return d.tobytes()


HEAD = ['Alpha Forwarding Example Sdn Bhd', 'TAX INVOICE', 'Bill To : Boilermech Sdn Bhd', 'Invoice No : AF-7701', 'Date : 05/01/2027', 'Project : PB0967']
COL = [(50, 'Description'), (300, 'Qty'), (400, 'Rate'), (520, 'Amount')]
R = ('Qty', 'Rate', 'Amount', 'Unit Price')


def nets(blob):
    i = S.scan_pdf(blob)['invoices'][0]
    return [f['netRM'] for f in i['fees']], i


# 380 = 320 + 60: a real fee, not the total
g, i = nets(paper(HEAD, COL, [('Fumigation', 1, m(320), m(320)), ('Customs Clearance', 1, m(380), m(380)), ('EDI Fee', 1, m(60), m(60))], [('Sub Total', m(760)), ('Total (RM)', m(760))], R))
check('a fee worth the others together stays', g == [320, 380, 60], g)
check('and the invoice adds up', i['summary']['netRM'] == 760, i['summary'])
D = S.drop_tax_summary_rows
rows = [{'description': 'A FEE', 'netRM': 100.0}, {'description': 'X', 'netRM': 150.0}, {'description': 'B CHARGES', 'netRM': 50.0}]
check('only the last row can be a total', len(D(rows)) == 3)
check('a garbled total at the end still goes', len(D([rows[0], rows[2], {'description': 'PNEPY YS', 'netRM': 150.0}])) == 2)
check('not where the rows are proved', len(D([rows[0], rows[2], {'description': 'PNEPY YS', 'netRM': 150.0}], {'tableCheck': {'validated': True, 'total': 300.0}})) == 3)

# a discount: under the charges, or between them
COLT = [(50, 'Description'), (300, 'Qty'), (390, 'Unit Price'), (430, 'Tax'), (520, 'Amount')]
F = [('Ocean Freight', 1, m(1980), 'NT', m(1980)), ('THC', 1, m(540), 'NT', m(540))]
g, i = nets(paper(HEAD, COLT, F, [('Discount', '-' + m(100)), ('Total (RM)', m(2420))], R))
check('a discount under the charges is a row', g == [1980, 540, -100], g)
check('the total is what is asked for', i['summary']['netRM'] == 2420 and not any('Discount printed' in str(w) for w in i['warnings']), (i['summary'], i['warnings']))
g, i = nets(paper(HEAD, COL, [('Ocean Freight', 1, m(1980), m(1980)), ('THC', 1, m(540), m(540)), ('Discount', '', '', '-' + m(100))], [('Total (RM)', m(2420))], R))
check('a discount between them too', g == [1980, 540, -100], g)

L = [{'id': 'a', 'description': 'Ocean Freight', 'netRM': 1980}, {'id': 'b', 'description': 'THC', 'netRM': 540}, {'id': 'c', 'description': 'Discount', 'netRM': -100}]
A = [(x['id'], n, o) for x, n, o in V.after_reductions(L)]
check('it comes off the largest fee', A == [('a', 1880, 100), ('b', 540, 0)], A)
A = [(x['id'], n) for x, n, _ in V.after_reductions(L[:2] + [{'id': 'c', 'description': 'Rebate', 'netRM': -2000}])]
check('and then off the next', A == [('a', 0), ('b', 520)], A)
check('more taken off than charged: no', V.after_reductions(L[:2] + [{'id': 'c', 'description': 'Discount', 'netRM': -3000}]) is None)
check('nothing to take off: as before', [n for _, n, _ in V.after_reductions(L[:2])] == [1980, 540])
B = lambda line: 'Verify invoice NET and positive quantity before confirmation' in V._confirm_blockers({'lines': [line]}, line, [])
check('a discount can be approved', not B({'id': 'c', 'description': 'Discount', 'netRM': -100, 'quantity': 1, 'reason': 'Agreed with the supplier'}))
check('another negative fee cannot', B({'id': 'c', 'description': 'Ocean Freight', 'netRM': -100, 'quantity': 1, 'reason': 'Agreed with the supplier'}))

# where the cargo goes
for line, want in (('From Kuala Lumpur (KUL) To Hamburg, Germany (HAM)', ('Kuala Lumpur (KUL)', 'Hamburg, Germany (HAM)')),
                   ('Airport of Departure: Kuala Lumpur (KUL) Airport of Destination: Hamburg, Germany (HAM)', ('Kuala Lumpur (KUL)', 'Hamburg, Germany (HAM)')),
                   ('Route: Boilermech, Subang to Kulim, Kedah', ('Boilermech, Subang', 'Kulim, Kedah')),
                   ('From 1 Jan 2027 to 31 Jan 2027', ('', '')), ('To: Boilermech Sdn Bhd', ('', '')), ('Route: Subang - Kulim - Penang', ('', ''))):
    o = S.detect_shipping_context(['BETA SHIPPING EXAMPLE SDN BHD', 'TAX INVOICE', line, 'Terms: 30 days'])
    check(line, (o['origin'], o['dest']) == want, (o['origin'], o['dest']))

# a fee with the price of a lorry
Q = ['Sigma Lorry Example Sdn Bhd', 'QUOTATION', 'Quotation No: QT-77', 'Date: 28/12/2026', 'Project: PB0967', 'From: Boilermech, Subang', 'To: Kulim, Kedah']
b = paper(Q, [(50, 'Description'), (380, 'Unit'), (480, 'Rate')], [('Fumigation', 'per LOT', m(320)), ('Trucking 40ft trailer to Kulim', 'per TRIP', m(320)), ('Crane 50 ton', 'per DAY', m(320))], [], ('Rate',))
g = [l.get('rate') for l in T.read(b, 'q.pdf')['record']['lines']]
check('a fee with the price of a lorry stays', g == [320, 320, 320], g)

# a quotation over two pages: the sum brought forward is no fee; a discount with its per cent is one
def pages(blobs):
    d = pymupdf.open()
    for x in blobs:
        d.insert_pdf(pymupdf.open(stream=x))
    return d.tobytes()


A1 = paper(Q, COL, [('Ocean freight 40HC', 2, m(2000), m(4000)), ('THC', 2, m(700), m(1400)), ('Balance c/f', '', '', m(5400))], [], R)
A2 = paper(['Page 2'], COL, [('Balance b/f', '', '', m(5400)), ('B/L fee', 1, m(200), m(200))], [('Grand Total (RM)', m(5600))], R)
g = [l.get('rate') for l in T.read(pages([A1, A2]), 'q.pdf')['record']['lines']]
check('the sum brought forward is no fee', g == [2000, 700, 200], g)
for a in ('Less 5% discount', 'Less: Special Discount', 'Discount (5%)', 'Volume discount 5%', 'Rebate'):
    b = paper(Q, COL, [('Ocean freight 40HC', 2, m(2000), m(4000)), ('THC', 2, m(700), m(1400)), ('B/L fee', 1, m(200), m(200))], [('Sub Total', m(5600)), (a, '(' + m(280) + ')'), ('Total (RM)', m(5320))], R)
    r = T.read(b, 'q.pdf')['record']
    check(a, [l.get('rate') for l in r['lines']][3:] == [-280] and (r.get('check') or {}).get('ok'), [l.get('rate') for l in r['lines']])

# an invoice over three pages, the one in the middle with nothing on it but charges
P1 = paper(HEAD, COL, [('Ocean Freight', 2, m(2000), m(4000)), ('THC', 2, m(700), m(1400))], [], R)
P2 = paper([''], COL, [('Seal Fee', 2, m(45), m(90)), ('EDI Fee', 1, m(60), m(60))], [], R)
P3 = paper(HEAD, COL, [('B/L Fee', 1, m(200), m(200))], [('Sub Total', m(5750)), ('Total (RM)', m(5750))], R)
o = S.scan_pdf(pages([P1, P2, P3]))
g = [f['netRM'] for i in o['invoices'] for f in i['fees']]
check('the page in the middle belongs to the invoice', len(o['invoices']) == 1 and g == [4000, 1400, 90, 60, 200], g)
check('and nothing says that they do not add up', not any('does not match' in w or 'FAILED' in w for w in o['invoices'][0]['warnings']), o['invoices'][0]['warnings'])
P3b = paper(HEAD, COL, [('B/L Fee', 1, m(200), m(200))], [('Sub Total', m(5600)), ('Total (RM)', m(5600))], R)
g = [f['netRM'] for f in S.scan_pdf(pages([P1, P2, P3b]))['invoices'][0]['fees']]
check('a page that is not part of the total stays out', g == [4000, 1400, 200], g)

# a discount and SST: the tax is not made smaller by the discount
for a, tail, want in (('the discount before the tax', [('Discount', '(' + m(100) + ')'), ('SST 6%', m(144)), ('Total (RM)', m(2544))], (2400, 144, 2544)),
                      ('the discount after the tax', [('SST 6%', m(150)), ('Discount', '-' + m(100)), ('Total (RM)', m(2550))], (2400, 150, 2550))):
    g, i = nets(paper(HEAD, COL, [('Ocean Freight', 2, m(1000), m(2000)), ('Trucking Charge', 1, m(500), m(500))], [('Sub Total', m(2500))] + tail, R))
    s = i['summary']
    check(a, g == [2000, 500, -100] and (s['netRM'], s['sstRM'], s['grossRM']) == want, (g, s))
    al = V.line_sst_allocation({'sourceSummary': s, 'lines': [{'id': str(k), 'netRM': v, 'description': 'Discount' if v < 0 else 'Freight'} for k, v in enumerate(g)]})
    check(a + ': shared over the fees', round(sum(al.values()), 2) == want[1], al)

# how it is paid is no fee; a discount after the tax leaves the tax alone
def qr(rows, tail):
    r = T.read(paper(Q, COL, rows, tail, R), 'q.pdf')['record']
    return [l.get('rate') for l in r['lines']], r.get('check') or {}


F2 = [('Ocean freight 40HC', 2, m(1000), m(2000)), ('Trucking charge', 1, m(500), m(500))]
for a, b in (('Deposit 50%', 'Balance'), ('Down payment 50%', 'Final payment 50% upon delivery'), ('First payment', 'Balance payment')):
    g, k = qr(F2, [('Total (RM)', m(2500)), (a, m(1250)), (b, m(1250))])
    check(a + ' / ' + b + ' are no fees', g == [1000, 500] and k.get('ok'), (g, k))
g, k = qr(F2, [('Sub Total', m(2500)), ('SST 6%', m(150)), ('Discount', '-' + m(100)), ('Total (RM)', m(2550))])
check('a quotation with the discount after the tax', g == [1000, 500, -100] and k.get('ok') and k.get('mine') == 2550, (g, k))
g, k = qr(F2 + [('Container deposit', 1, m(300), m(300))], [('Total (RM)', m(2800))])
check('a container deposit stays a fee', g == [1000, 500, 300], g)

read = lambda p: open(APP / p, encoding='utf-8').read()
check('a page of its own knows who is signed in', 'if(!up)setTimeout(function(){if(!S.user)me()' in read('web/bm_session.js'))
check('the same words on both sides', V._REDUCTION.pattern.count('discount') == 1 and 'discount|disc|diskaun|rebate|rounding' in read('web/invoice_verification.js') and 'discount|disc|diskaun|rebate|rounding' in read('web/invoice_workbench.js'))

print(f'1D69: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
