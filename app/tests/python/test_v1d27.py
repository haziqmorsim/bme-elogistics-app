"""1D27 · a quotation in another currency: what the managers are told, and the fees that are usual in a Local job."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
import quote_changes as Q   # noqa: E402

P = F = 0


def check(name, ok, x=None):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, x)


fee = lambda t, r, u, **k: {'type': t, 'rate': r, 'uom': u, **k}   # noqa: E731
old = [fee('Ocean freight 40HC', 2000, 'CONT', currency='USD', fx=4.4), fee('B/L fee', 40, 'BL', currency='USD', fx=4.4)]
new = [fee('Ocean freight 40HC', 2100, 'CONT', currency='USD', fx=4.4), fee('B/L fee', 180, 'BL')]
c = Q.diff(old, new)
check('USD with USD, not with RM', [x['dir'] for x in c] == ['up', 'other'] and c[1]['pct'] is None, c)
t = Q.lines_text(c)
check('each price in its own currency', 'USD 2,000.00 → USD 2,100.00' in t[0] and 'USD 40.00 → RM 180.00' in t[1], t)
check('totals in RM', Q.totals({'lines': old}, {'lines': new}, {})[0] == {'load': '40HC', 'was': 8976.0, 'now': 9420.0}, Q.totals({'lines': old}, {'lines': new}, {}))
bare = [dict(old[0], fx=None), old[1]]
check('without the rate there is no total', Q.totals({'lines': bare}, {'lines': new}, {})[0]['was'] is None, Q.totals({'lines': bare}, {'lines': new}, {}))
check('RM quotations as before', set(Q.diff([fee('THC', 1, 'CONT')], [fee('THC', 2, 'CONT')])[0]) == {'type', 'unit', 'route', 'section', 'old', 'new', 'diff', 'pct', 'dir'})
import quote_records as R   # noqa: E402
trip = {'trips': 2, 'lorries': [{'type': '10T lorry', 'qty': 1}]}
rec = lambda i, **k: {'id': i, 'supplier': i, 'lines': [fee('10T lorry', 500, 'TRIP', **k)]}   # noqa: E731
got = {x['supplier']: x['total'] for x in R.compare(trip, [rec('A', currency='USD', fx=4.0), rec('B', currency='USD'), rec('C')])['suppliers']}
check('a request compares in RM', got == {'A': 4000.0, 'B': 0, 'C': 1000.0}, got)
print(f'test_v1d27: {P} passed, {F} failed')
sys.exit(1 if F else 0)
