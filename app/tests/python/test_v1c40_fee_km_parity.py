"""1C40 · The server's copy of the fee km / tonnes rules (backend/fee_km.py) says exactly what the browser's
(web/route_km_table.js) says, for every surveyed route and the odd cases. Synthetic records; needs node."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APP / 'backend'))
import fee_km  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:400])


node = shutil.which('node')
if not node:
    print('V1C40 FEE KM PARITY TESTS: 0 passed, 0 failed (node not installed — skipped)')
    sys.exit(0)
out = json.loads(subprocess.run([node, str(APP / 'tests' / 'javascript' / 'fee_km_parity_cases.js')], capture_output=True, text=True, check=True).stdout)
check('many cases from the browser', len(out) > 400, len(out))
diff_fee, diff_lorry, diff_cargo = [], [], []
for c in out:
    r = c['r']
    f = fee_km.fee_km(r) or {}
    mine = {'km': f.get('km'), 'total': f.get('total'), 'trips': f.get('trips'), 'scope': f.get('scope'), 'billed': bool(f.get('billed')),
            'label': f.get('label'), 'reason': f.get('reason')}
    js = c['fee']
    same = all((abs((mine[k] or 0) - (js[k] or 0)) < 1e-9 and (mine[k] is None) == (js[k] is None)) if k in ('km', 'total', 'trips') else mine[k] == js[k]
               for k in mine)
    if not same:
        diff_fee.append((r, js, mine))
    lt = fee_km.lorry_t(r)
    if (lt or None) != (c['lorry'] or None):
        diff_lorry.append((r, c['lorry'], lt))
    ct = fee_km.cargo_t(r)
    if (ct or None) != (c['cargo'] or None):
        diff_cargo.append((r, c['cargo'], ct))
check('fee km: the same km, trips, scope and label as the browser', not diff_fee, diff_fee[:2])
check('lorry tonnes: the same as the browser', not diff_lorry, diff_lorry[:2])
check('cargo tonnes: the same as the browser', not diff_cargo, diff_cargo[:2])
check('the cases include road, road + sea, delivery, billed km and unknown places',
      {c['fee']['scope'] for c in out if c['fee']} >= {'line', 'route'} and any(c['fee'] and c['fee']['billed'] for c in out)
      and any(c['fee'] and c['fee']['reason'] for c in out))

m = fee_km.measures({'origin': 'Boilermech', 'dest': 'BACRE Gebeng', 'code': '02B', 'netRM': 1730,
                     'anchors': {'vehicleRatedTonnage': '20T/40FT', 'transportMode': 'Road / lorry'}})
km = fee_km.route('Boilermech', 'BACRE Gebeng')['km']
check('measures: RM per km, per lorry tonne and per t·km of one trip',
      m['km'] == km and m['lorryT'] == 20 and m['perKm'] == round(1730 / km, 2) and m['perLorryT'] == round(1730 / 20, 2)
      and m['perTkm'] == round(1730 / (20 * km), 4), m)
print('V1C40 FEE KM PARITY TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
