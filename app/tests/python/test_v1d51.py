"""1D51: the server's half: a lorry is no container; two lorries are two prices, one lorry written two ways is one; more names of the known fees."""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
import fee_map  # noqa: E402
import quote_loads as QL  # noqa: E402
import same_price as SP  # noqa: E402

n = bad = 0


def check(name, ok, info=''):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print('FAIL', name, str(info)[:400])


for t, w in (('Low loader 30T 45ft', []), ('Lorry 20T 40ft', []), ("Lowbed 45'", []), ('Trucking 40HC (20T)', ['40HC']), ('Haulage 45ft', ['45HC']), ('Low loader 40ft container', ['40'])):
    check('container of ' + t, sorted(QL.boxes_of({'type': t})) == w, QL.boxes_of({'type': t}))
rec = {'mode': 'FCL', 'lines': [{'type': 'Ocean freight 40HC', 'rate': 2000, 'uom': 'CONT'}, {'type': 'Low loader 30T 45ft to port', 'rate': 3500, 'uom': 'TRIP'}]}
check('the paper is for a 40HC only', QL.loads(rec) == ['40HC'], QL.loads(rec))

G = {'40': ['Lorry 20T 40ft', '40ft trailer', '40 footer lorry'], '10': ['Lorry 10T', '10 ton lorry 24ft'], 'low': ['Low loader 45ft', 'Low loader 30T 45ft'], '3': ['3T lorry', 'Lorry 3 ton 14ft'],
     'f20': ['Ocean freight 20GP', 'O/F 20ft'], 'f40': ['Ocean freight 40HC', "Ocean freight 40' HC"], 'h20': ['Haulage 20ft', 'Haulage 20GP'], 'h40': ['Haulage 40HC', 'Container haulage 40HC']}


def entry(name):
    return dict(id=1, source='journey', fee=name, feeText=name, origin='Boilermech, Subang', dest='Taiping, Perak', uom='TRIP', qty=1, unitRate=100, net=100, supplier='X', date='2026-11-10', equipment=[])


for (g, A), (h, B) in itertools.product(G.items(), G.items()):
    for a, b in itertools.product(A, B):
        one = SP.why_not(SP.Ask(a, 'Boilermech, Subang', 'Taiping, Perak', '', 'TRIP'), entry(b)) == ''
        check('earlier price: %s / %s' % (a, b), one == (g == h), one)
        if not {g, h} == {'40', 'h40'}:      # the haulage of a 40HC is by a 40ft trailer
            check('fee map: %s / %s' % (a, b), (fee_map.same_fee(a, b) == 'same') == (g == h), fee_map.same_fee(a, b))
check('a row of a job for one lorry is a sum, not a fee', SP.kind_row('Delivery & haulage, Low loader 45ft') and not SP.kind_row('Delivery order') and SP.kind_row('Port and handling') == 'PORT & HANDLING')
for t, w in (('AFR', 'AMS'), ('ACI fee', 'AMS'), ('Advance filing surcharge', 'AMS'), ('PCS', 'CONGESTION'), ('CIS', 'IMBALANCE'), ('Processing fee', 'ADMIN')):
    check(t, fee_map.classify(t).primary == w, fee_map.classify(t).types)
check('20 pcs is no congestion', 'CONGESTION' not in fee_map.classify('Pallets 20 pcs').types)
print('test_v1d51: %d passed, %d failed' % (n - bad, bad))
sys.exit(1 if bad else 0)
