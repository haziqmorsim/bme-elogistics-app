"""1D72 (asked): "improve quotation scanning, invoice scanning and fee mapping, everything has to be detected": two lists of fees beside each other, how many
and the price of one in the name of a fee, dots that lead to a price, a scan that reads "RM 50.00" as "RMS50.00", money that is no charge; the fees of an invoice
whose name stands on the line above; names of fees that were unknown. The reason something is sent back. Synthetic papers only."""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
import pymupdf                   # noqa: E402
import fee_map as M              # noqa: E402
import quote_rows as R           # noqa: E402
import quote_text_read as T      # noqa: E402

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:600])


def paper(head, rows, size=9):
    """a page: lines of words, then rows of (x, words)"""
    d = pymupdf.open()
    p, y = d.new_page(), 50
    for t in head:
        p.insert_text((50, y), t, fontsize=size)
        y += 15
    for r in rows:
        y += 15
        for x, t in r:
            p.insert_text((x, y), t, fontsize=size)
    return d.tobytes()


def fees(data):
    r = T.read(data, 'a.pdf')['record']
    return r, [(l['type'], float(l['rate'] or 0), l.get('uom'), float(l.get('qty') or 1)) for l in r['lines']]


TOP = ['ALPHA FORWARDING EXAMPLE SDN BHD', 'QUOTATION', 'Quotation No: AF-26-0417      Date: 28/12/2026', 'Valid until: 31/01/2027', 'From: Port Klang', 'To: Surabaya, Indonesia']
has = lambda L, name, rate, unit=None, qty=None: any(re.search(name, n, re.I) and abs(r - rate) < .005 and (unit is None or u == unit) and (qty is None or abs(q - qty) < .005) for n, r, u, q in L)      # noqa: E731

# ── two lists of fees beside each other ─────────────────────────────────────────────────────────────────────────────────
_, L = fees(paper(TOP, [[(50, 'Charge'), (190, 'Rate'), (310, 'Charge'), (450, 'Rate')], [(50, 'Ocean freight 40HC'), (190, 'RM 3,200.00/cntr'), (310, 'Seal fee'), (450, 'RM 25.00/cntr')],
                        [(50, 'B/L fee'), (190, 'RM 180.00/BL'), (310, 'VGM fee'), (450, 'RM 80.00/cntr')], [(50, 'THC'), (190, 'RM 520.00/cntr'), (310, 'Telex release'), (450, 'RM 150.00/BL')]]))
check('two lists of fees beside each other: all six are read', len(L) == 6 and has(L, 'seal', 25) and has(L, 'vgm', 80) and has(L, 'telex', 150) and has(L, 'ocean freight', 3200), L)

# ── how many and the price of one in the name ───────────────────────────────────────────────────────────────────────────
for name, fig, want in (('VGM fee - 3 x 40HC @ RM 80.00', 240, ('VGM fee', 3, 80, '40HC')), ('Haulage (2 x 20GP x RM 650.00)', 1300, ('Haulage', 2, 650, '20GP')),
                        ('Seal fee RM 25.00 x 2', 50, ('Seal fee', 2, 25, '')), ('Handling 12.50 cbm x 30', 375, ('Handling', 12.5, 30, '')), ('Storage 5 days @ RM 35.00', 175, ('Storage', 5, 35, ''))):
    m = R.many_at(name, fig)
    check(name, bool(m) and (m['name'], m['qty'], m['rate'], m['size']) == want, m)
check('a sum that is another one is left alone', R.many_at('VGM fee - 3 x 40HC @ RM 80.00', 260) is None and R.many_at('Lashing 2 x 40HC', 500) is None)
_, L = fees(paper(TOP, [[(50, 'Description'), (450, 'Amount (RM)')], [(50, 'Ocean freight - 3 x 40HC @ RM 3,200.00'), (450, '9,600.00')], [(50, 'VGM fee - 3 x 40HC @ RM 80.00'), (450, '240.00')],
                        [(50, 'Documentation fee'), (450, '150.00')], [(50, 'Total'), (450, '9,990.00')]]))
check('… and on a page: 80.00 each for three, not 240.00 each', has(L, 'vgm', 80, 'CONT', 3) and has(L, 'ocean freight', 3200, 'CONT', 3) and has(L, 'documentation', 150), L)

# ── dots that lead to the price, a price under the name ─────────────────────────────────────────────────────────────────
_, L = fees(paper(TOP, [[(50, 'Ocean freight 40HC ........................ RM 3,200.00 / container')], [(50, 'Seal fee ................................. RM 25.00 / container')], [(50, 'B/L fee .................................. RM 180.00 / BL')]]))
check('dots between the name and the price', len(L) == 3 and has(L, '^ocean freight', 3200, 'CONT') and has(L, '^seal fee$', 25, 'CONT') and has(L, r'^b/?l fee$', 180), L)
_, L = fees(paper(TOP, [[(50, '1. Ocean freight')], [(62, 'Rate: USD 900.00 per container')], [(50, '2. Terminal handling charge')], [(62, 'Rate: RM 520.00 per container')], [(50, '3. Documentation fee')], [(62, 'Rate: RM 150.00 per set')]]))
check('"Rate: …" belongs to the name above it', has(L, 'ocean freight', 900, 'CONT') and has(L, 'terminal handling', 520, 'CONT') and has(L, 'documentation', 150) and not any(n.lower().startswith('rate') for n, *_ in L), L)

# ── money that is no charge ─────────────────────────────────────────────────────────────────────────────────────────────
for t, ok in (('Our liability is limited to RM 50,000.00 per shipment.', True), ('Interest of 1.5% per month is charged on overdue accounts.', True), ('Claims are limited to USD 2.00 per kg.', True),
              ('Cargo insurance RM 325.00 per shipment', False), ('Ocean freight RM 3,200.00 per container. Interest 1.5% per month on overdue accounts.', False), ('Documentation fee RM 150.00', False)):
    check('no charge: ' + t, R.no_charge(t) is ok)
_, L = fees(paper(TOP + ['Ocean freight 40HC   RM 3,200.00 per container', 'Cargo insurance   RM 325.00 per shipment', 'Our liability is limited to RM 50,000.00 per shipment.'], []))
check('the liability is no fee, the insurance is', len(L) == 2 and has(L, 'insurance', 325) and not has(L, '.', 50000), L)

# ── a scan ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
W = R._width
row = lambda *cells: T.Row([{'t': t, 'x0': x, 'x1': x + W(w) * 9} for x, t, w in cells], page=1, y=100, ocr=True, src='text')      # noqa: E731
rows = [row((50, 'Ocean freight', 'Ocean freight'), (300, 'RM 3,200.00', 'RM 3,200.00')), row((50, 'THC', 'THC'), (300, 'RMS50.00', 'RM 50.00')), row((50, 'Haulage', 'Haulage'), (300, 'RMS5,451.76', 'RM 5,451.76')), row((50, 'Duty', 'Duty'), (300, 'RMS1,200.00', 'RM 51,200.00'))]
R.scan_slips(rows, {})
got = [re.sub(r'\s', '', r.cells[1]['t']) for r in rows]
check('"RMS50.00" is RM 550.00 or RM 50.00: the width of the words says which', got[0] == 'RM3,200.00' and got[2] == 'RM5,451.76' and got[3] == 'RM51,200.00', got)
rows = [row((50, 'THC', 'THC'), (200, 'RM 520.00', 'RM 520.00'), (300, 'per centr', 'per cntr')), row((50, 'CFS', 'CFS'), (200, 'RM 35.00/com', 'RM 35.00/cbm'))]
R.scan_slips(rows)
check('"centr" and "/com" in the place of a unit', rows[0].cells[2]['t'] == 'per cntr' and rows[1].cells[1]['t'].endswith('/cbm'), [c['t'] for r in rows for c in r.cells])

# ── the last day, without its year ──────────────────────────────────────────────────────────────────────────────────────
H = 'ALPHA FORWARDING EXAMPLE SDN BHD\nQUOTATION\nQuotation No: AF-1\nDate: 28/12/2026\nValidity: %s\nFrom: Port Klang\nTo: Surabaya\nOcean Freight 40HC   RM 3,200.00 per CONT\nDocumentation   RM 150.00 per SET\n'
for t, end in (('From 28 December 2026 to 11 January', '2027-01-11'), ('From 1 September 2026 to 31 October 20', '2026-10-31'), ('From 28/12/2026 to 31/01/2027', '2027-01-31')):
    r = T.read_text(H % t)['record']
    check('valid ' + t, r.get('validUntil') == end, r.get('validUntil'))

# ── the same name twice: the printed total says whether both count ──────────────────────────────────────────────────────
a, b = ({'type': 'Trucking', 'amount': 500, 'rate': 500, 'qty': 1, 'unit': 'TRIP', 'cond': '', 'alt': False, 'currency': 'MYR'} for _ in '12')
check('two rows with one name and one price, and a total that counts both', R.twice([a, b], [a], {'total': 1000}) == [a, b] and R.twice([a, b], [a], {'total': 500}) == [a] and R.twice([a, b], [a], {}) == [a])

# ── names of fees ───────────────────────────────────────────────────────────────────────────────────────────────────────
t1 = lambda n: (M.classify(n).types or [''])[0]                    # noqa: E731
for name, kind in (('T/R fee', 'TELEX'), ('TLX release', 'TELEX'), ('IMDG surcharge', 'DG_SURCHARGE'), ('Hazmat handling', 'DG_SURCHARGE'), ('F/L charges', 'FORKLIFT'), ('Reach stacker', 'FORKLIFT'), ('Re-delivery fee', 'REDELIVERY'),
                   ('Overtime charges', 'OVERTIME'), ('Bank charges', 'BANK_CHARGE'), ('Mobilisation', 'MOBILISATION'), ('Empty container return', 'EMPTY_RETURN'), ('Labelling', 'LABELLING'), ('No show fee', 'NO_SHOW')):
    check('known: ' + name, t1(name) == kind, M.classify(name).types)
check('a name that is known well does not change through the new ones', [t1(n) for n in ('Ocean freight', 'Terminal handling charge', 'Haulage', 'Documentation fee', 'Customs clearance')] == ['OCEAN_FREIGHT', 'THC', 'TRANSPORT', 'DOCUMENTATION', 'CUSTOMS_CLEARANCE'],
      [t1(n) for n in ('Ocean freight', 'Terminal handling charge', 'Haulage', 'Documentation fee', 'Customs clearance')])

# ── an invoice whose charge stands on two lines ─────────────────────────────────────────────────────────────────────────
import invoice_layout as IL              # noqa: E402
import invoice_qty_price as IQ           # noqa: E402
import invoice_verification as V         # noqa: E402
import page_cells as PC                  # noqa: E402

HEAD = 'ORION EXAMPLE SDN BHD\nINVOICE\nInvoice No : IV-10017        Date : 02/03/2026\n\n'
scan = lambda t: IL.read(PC.from_text(HEAD + t))                # noqa: E731


def words(rows):
    """a page of words [(x, y, text)] -> what is read on it"""
    d = pymupdf.open()
    p = d.new_page()
    for x, y, t in rows:
        p.insert_text((x, y), t, fontsize=9)
    return IL.read(PC.from_pdf(d.load_page(0)))


TOPW = [(50, 60, 'ORION EXAMPLE SDN BHD'), (50, 80, 'INVOICE'), (50, 95, 'Invoice No : IV-10017'), (300, 95, 'Date : 02/03/2026'), (50, 130, 'Description'), (330, 130, 'Qty'), (390, 130, 'Unit Price'), (490, 130, 'Amount (RM)')]
r = words(TOPW + [(50, 150, 'Ocean freight 40HC'), (330, 150, '1'), (390, 150, '3,200.00'), (490, 150, '3,200.00'), (50, 172, 'Seal fee'), (50, 183, 'as per our quotation'), (330, 183, '1'), (390, 183, '42.07'), (490, 183, '42.07'),
                  (50, 205, 'Documentation fee'), (50, 216, 'as per our quotation'), (330, 216, '1'), (390, 216, '150.00'), (490, 216, '150.00'), (390, 250, 'Total'), (490, 250, '3,392.07')])
got = [(f['desc'], f['net']) for f in r['rows']]
check('the name stands on the line above the price: it is the name of that charge, not of the one before', r['proved'] and len(got) == 3 and got[0][0].strip() == 'Ocean freight 40HC' and got[1][0].startswith('Seal fee') and got[2][0].startswith('Documentation fee'), got)
r = words(TOPW + [(50, 150, 'Ocean Freight'), (50, 161, 'as per quotation for the shipment above'), (330, 161, '3'), (390, 161, '4,731.12'), (490, 161, '14,193.36'), (50, 183, 'Documentation fee'), (330, 183, '1'), (390, 183, '65.00'),
                  (490, 183, '65.00'), (390, 220, 'Total'), (490, 220, '14,258.36')])
check('a name that could be a heading, over the first price', r['proved'] and [f['desc'] for f in r['rows']] == ['Ocean Freight as per quotation for the shipment above', 'Documentation fee'], [f['desc'] for f in r['rows']])
r = words(TOPW + [(50, 150, 'Ocean Freight'), (50, 166, 'Basic rate 40HC'), (330, 166, '1'), (390, 166, '900.00'), (490, 166, '900.00'), (50, 182, 'Bunker surcharge'), (330, 182, '1'), (390, 182, '80.00'), (490, 182, '80.00'), (390, 220, 'Total'), (490, 220, '980.00')])
check('… and a real heading stays one', [f['desc'] for f in r['rows']] == ['Basic rate 40HC', 'Bunker surcharge'], [f['desc'] for f in r['rows']])
r = scan('''Description                  Amount (RM)
Customs clearance              350.00
Transportation charges         900.00
SST 6% on our services          75.00

Total                        1,325.00''')
check('"SST 6% on our services" is the tax', r and r['proved'] and [f['desc'] for f in r['rows']] == ['Customs clearance', 'Transportation charges'] and r['tax'] == 75, r and ([f['desc'] for f in r['rows']], r['tax']))
check('a fee that only names the tax is no tax', not IL._TAX_ON.match('SST submission fee on behalf') and not IL._TAX_ON.match('Service charge on weekends') and bool(IL._TAX_ON.match('SST @ 6% on transport')))

# 3 x 235.00 = 705.00 is printed: it is not made into another quantity and price
f = {'description': 'Lift on / lift off', 'quantity': 3, 'unitPrice': 235.0, 'netRM': 705.0, 'uom': 'UNIT'}
inv = {'invoices': [{'fees': [dict(f)], 'text': 'Lift on / lift off 3 235.00 3 765.00 3,000.00 705.00'}]}
IQ.fix(inv)
check('a quantity and a price that are printed and come to the amount stay', (inv['invoices'][0]['fees'][0]['quantity'], inv['invoices'][0]['fees'][0]['unitPrice']) == (3, 235.0), inv['invoices'][0]['fees'][0])

# ── a charge of an invoice beside the fee of the job ────────────────────────────────────────────────────────────────────
for a, b in (('T/R fee', 'Telex release'), ('OT charges', 'Overtime'), ('Mob & demob', 'Mobilisation and demobilisation'), ('TT charges', 'Bank charges'), ('F/L charges', 'Forklift'), ('Empty return', 'Return of empty container'), ('Hazmat surcharge', 'DG surcharge')):
    check('one charge under two names: %s = %s' % (a, b), V.match_score(a, b) >= .8, V.match_score(a, b))
for a, b in (('Re-delivery charges', 'Transport charges'), ('Overtime charges', 'Waiting charges'), ('Bank charges', 'Handling charges'), ('Container deposit', 'Container damage'), ('Return trip', 'Empty return'), ('Mobilisation', 'Demobilisation'), ('De-mob charges', 'Mob charges')):
    check('two charges stay two: %s, %s' % (a, b), V.match_score(a, b) < .7, V.match_score(a, b))
check('an inspection of a quoted survey is offered, not taken', .5 <= V.match_score('Inspection fee', 'Survey fee') < .7, V.match_score('Inspection fee', 'Survey fee'))

# ── the price of a whole kind of fee, typed over in the job after the supplier came down ─────────────────────────────────
import whole_parts as WP                 # noqa: E402
import workorders as WO                  # noqa: E402


def lump(price, *parts):
    return {'rate': str(price), 'qty': '1', 'uom': 'LOT', 'fx': '1', 'quote': {'src': 'qr', 'per': 'LOT', 'parts': [{'d': d, 'a': round(r * q, 2), 'r': r, 'q': q, 'u': u} for d, r, q, u in parts]}}


FREIGHT, BL, CUSTOMS = ('Ocean freight 40HC', 2550, 2, 'CONT'), ('B/L fee', 180, 1, 'BL'), ('Customs clearance', 350, 1, 'SET')
g = WP.of(lump(4900, FREIGHT))
check('one fee in it: 5,100.00 lowered to 4,900.00 is 2 x 2,450.00', [(p['description'], p['qty'], p['rate'], p['amount'], p['uom']) for p in g] == [('Ocean freight 40HC', 2, 2450, 4900, 'CONT')], g)
g = WP.of(lump(4900.01, FREIGHT))
check('… a price that does not part in two stays one sum', [(p['qty'], p['rate'], p['amount']) for p in g] == [(1, 4900.01, 4900.01)], g)
check('two fees in it: nobody knows which one came down, the names stay', WP.of(lump(500, BL, CUSTOMS)) == [] and WP.names(lump(500, BL, CUSTOMS)) == ['B/L fee', 'Customs clearance'] and WP.names(lump(530, BL, CUSTOMS)) == [])
JOB = {'id': 'q', 'meta': {}, 'selectedSupplierId': 's', 'suppliers': [{'id': 's', 'name': 'Beta Shipping Example Sdn Bhd'}],
       'sections': [{'name': 'From the quotations', 'rows': [{'id': 'r1', 'name': 'Freight & surcharges', 'bids': {'s': lump(4900, FREIGHT)}}, {'id': 'r2', 'name': 'Customs & documents', 'bids': {'s': lump(500, BL, CUSTOMS)}}]}]}
L = WO.quote_supplier_lines(JOB, 's')[0]
check('the work order says it as the supplier does', [(x['description'], x['qty'], x['rate']) for x in L] == [('Ocean freight 40HC', 2, 2450), ('Customs & documents\nIncluding B/L fee, Customs clearance', 1, 500)], L)


def checked(*fees):
    return {x['description']: [f for f in x['flags'] if f in ('UNMATCHED_FEE', 'PRICE_VARIANCE')] for x in V.preview({'fees': [{'description': d, 'quantity': q, 'uom': u, 'unitPrice': r, 'netRM': round(r * q, 2)} for d, r, q, u in fees]}, JOB, 's')}


got = checked(('Ocean freight 40HC', 2450, 2, 'CONT'), BL, ('Customs clearance', 320, 1, 'SET'), ('Port storage charge', 350, 1, 'LOT'))
check('the invoice is checked against it: not "no quote"', got == {'Ocean freight 40HC': [], 'B/L fee': [], 'Customs clearance': [], 'Port storage charge': ['UNMATCHED_FEE']}, got)
got = checked(('Ocean freight 40HC', 2550, 2, 'CONT'), BL, CUSTOMS)
check('… and the old prices on the invoice are seen', got == {'Ocean freight 40HC': ['PRICE_VARIANCE'], 'B/L fee': ['PRICE_VARIANCE'], 'Customs clearance': ['PRICE_VARIANCE']}, got)

# the browser gives the same answers
import json                              # noqa: E402
import subprocess                        # noqa: E402
NAMES = ['T/R fee', 'TLX release', 'OT charges', 'Mob & demob', 'TT charges', 'F/L charges', "PCS 20'", 'EIC 40HC', 'Re-delivery charges', 'Hazmat surcharge', 'Plug-in fee', 'Rigging', 'Relabelling', 'Customs bond', 'Tally fee', 'EIR',
         'Free time extension', 'Return trip', 'Extra movement', 'eManifest', 'No show fee', 'Container repair', 'Container deposit', 'Inspection fee', 'Supervision', 'Empty run', 'H/C', 'Ocean freight', 'THC', 'Customs clearance']
js = ("global.window=globalThis;for(const f of ['bm_places_data.js','fee_names.js','fee_types.js'])require(%s+'/'+f);console.log(JSON.stringify(%s.map(n=>BMFeeTypes.classify(n).types)))"
      % (json.dumps(os.path.abspath(os.path.join(ROOT, 'web'))), json.dumps(NAMES)))
try:
    out = json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)
    want = [list(M.classify(n).types) for n in NAMES]
    pairs = [(a, b) for a in NAMES[:24] + ['Mobilisation', 'Demobilisation', 'De-mob', 'Mobilisation & demobilisation'] for b in ('Mobilisation', 'Demobilisation', 'Overtime', 'Empty return', 'Telex release', 'DG surcharge', 'Inspection fee', 'Return trip')]
    js2 = js.split('console.log(')[0] + 'console.log(JSON.stringify(%s.map(p=>BMFeeTypes.sameFee(p[0],p[1]))))' % json.dumps(pairs)
    two = json.loads(subprocess.run(['node', '-e', js2], capture_output=True, text=True, check=True).stdout)
    py = [M.same_fee(a, b) for a, b in pairs]
    check('… also of two names beside each other', all((x == 'same') == (y == 'same') and (x or '') != '' or not y or x == 'extra' or x is None and not y for x, y in zip(two, py)), [(p, x, y) for p, x, y in zip(pairs, two, py) if (x == 'same') != (y == 'same')])
    check('the browser and the server say the same', out == want, [(n, a, b) for n, a, b in zip(NAMES, out, want) if a != b])
    check('… and every one of them is known', all(want), [n for n, w in zip(NAMES, want) if not w])
except FileNotFoundError:
    pass                                 # no node here

# ── the reason something is sent back: a line for each thing in the box, one sentence in the e-mail ─────────────────────
import workflow_notify as WN             # noqa: E402
src = open(os.path.join(ROOT, 'backend', 'workflow_notify.py'), encoding='utf-8').read()
check('the e-mail has the reasons in one line', "replace('\\n', '; ')" in src and hasattr(WN, 're'))
import assistant_guide                   # noqa: E402,F401
guide = open(os.path.join(ROOT, 'backend', 'assistant_guide.py'), encoding='utf-8').read()
check('the help names the button as it is', 'Send Back for Revision' not in guide and '**Send back**' in guide and '**Send it again**' in guide)

print('1D72 (reading): %d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
