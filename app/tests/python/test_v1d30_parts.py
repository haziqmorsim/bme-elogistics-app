"""1D30 · a job takes a whole quotation, one price for each kind of fee; the invoice, the work order and the matching know the fees inside.
And the fees of an import invoice before "Import customs clearance" are at arrival too. Synthetic only."""
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


import fee_codes  # noqa: E402
import whole_parts as wp  # noqa: E402

PARTS = [{'d': 'THC', 'a': 900, 'r': 450, 'q': 2, 'u': 'CONT'}, {'d': 'Seal fee', 'a': 50, 'r': 25, 'q': 2, 'u': 'CONT'}, {'d': 'B/L fee', 'a': 180, 'r': 180, 'q': 1, 'u': 'BL'}]
bid = lambda **k: {'rate': '1,130.00', 'qty': '1', 'uom': 'LOT', 'quote': {'src': 'qr', 'per': 'LOT', 'parts': PARTS}, **k}
G = wp.of(bid())
check('the fees inside, their rate and how many', [(p['description'], p['rate'], p['qty'], p['amount']) for p in G] == [('THC', 450, 2, 900), ('Seal fee', 25, 2, 50), ('B/L fee', 180, 1, 180)], G)
check('changed by hand since: one price again', wp.of(bid(rate='1,000.00')) == [])
check('two of it, another unit, not from a quotation, not applicable: nothing', not any(wp.of(b) for b in (bid(qty='2'), bid(uom='TRIP'), bid(quote={'src': 'hand', 'per': 'LOT', 'parts': PARTS}), bid(notApplicable=True), None, {})))
old = {'rate': '1,420.00', 'qty': '1', 'uom': 'LOT', 'quote': {'src': 'qr', 'per': 'LOT', 'vehicle': 'THC 1,370.00 · Seal fee 50.00'}}
check('a job made before: read from its words', [(p['description'], p['amount']) for p in wp.of(old)] == [('THC', 1370.0), ('Seal fee', 50.0)], wp.of(old))
check('words that are not a list of fees', wp.of({**old, 'quote': {**old['quote'], 'vehicle': '40HC · CIF'}}) == [])
odd = wp.of({'rate': '100.01', 'qty': '1', 'uom': 'LOT', 'quote': {'src': 'qr', 'per': 'LOT', 'parts': [{'d': 'X', 'a': 100.01, 'r': 33.33, 'q': 3, 'u': 'CBM'}]}})
check('a rate that does not come to the amount is not printed', odd[0]['rate'] == 100.01 and odd[0]['qty'] == 1, odd)
check('back to the row of the job', wp.base('r1~2') == 'r1' and wp.base('r1') == 'r1' and wp.base(None) == '')

doc = {'sections': [{'id': 's', 'name': 'Export', 'rows': [{'id': 'r1', 'name': 'Port & handling', 'bids': {'A': bid()}}, {'id': 'r2', 'name': 'Haulage', 'bids': {'A': {'rate': '800', 'qty': '2', 'uom': 'TRIP'}}}]}], 'suppliers': [{'id': 'A', 'name': 'Comet Example'}]}
try:
    import invoice_verification as iv
    import workorders as wo
    rows = iv.quote_rows(doc, 'A')
    check('the invoice is compared with the fees, the sum steps back', [(r['id'], bool(r.get('group'))) for r in rows] == [('r1~1', False), ('r1~2', False), ('r1~3', False), ('r1', True), ('r2', False)], rows)
    items, left = wo.quote_supplier_lines(doc, 'A')
    check('the work order lists the fees and comes to the same', [i['description'] for i in items] == ['THC', 'Seal fee', 'B/L fee', 'Haulage'] and abs(sum(i['rate'] * i['qty'] for i in items) - 2730) < .005, items)
except ImportError as e:
    print('skipped:', e)

fee = lambda n: {'description': n, 'amount': 100}
L = [fee(x) for x in ('Ocean freight', 'THC', 'D/O fee', 'Import customs clearance', 'Haulage')]
D = {'origin': 'Shanghai, China', 'dest': 'Boilermech, Subang', 'fees': L}
check('it is an import', fee_codes.direction(D) == 'import', fee_codes.direction(D))
check('the THC before "Import customs" is at arrival', fee_codes._dest_start(L, D) is None)
E = [fee(x) for x in ('Export customs', 'THC', 'Ocean freight', 'Import customs clearance', 'THC')]
check('both ends on one invoice: the arrival part still starts there', fee_codes._dest_start(E, {**D, 'fees': E}) == 3, fee_codes._dest_start(E, {**D, 'fees': E}))
print(f'v1d30 parts: {P} passed, {F} failed')
sys.exit(1 if F else 0)
