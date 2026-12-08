"""1C39 · Sea distances: one engine for trips, quotations and the fee records, and close to the real sailing distance.
Synthetic places only; no database needed."""
import json
import math
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APP / 'backend'))
import sea_lanes  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, detail)


P = {p['name']: p for p in sea_lanes.ports()}
pt = lambda name: (P[name]['lat'], P[name]['lon'])
route = lambda a, b: sea_lanes.sea_route(pt(a), pt(b))

# ── the open-water shortcuts load with the lanes ────────────────────────────────────────────────────────────────
edges = json.load(open(APP / 'backend' / 'data' / 'sea_edges.json', encoding='utf-8'))['edges']
check('shortcuts file has edges between known waypoints', len(edges) > 1000 and all(a in sea_lanes.W and b in sea_lanes.W for a, b in edges))
g = sea_lanes._load_graph()
check('the graph holds the lanes and the shortcuts', sum(len(v) for v in g.values()) // 2 >= len(edges))
check('every waypoint is on open water', not any(sea_lanes.on_land(lat, lon) for lon, lat in sea_lanes.W.values()))
ACROSS_REEFS = [{'BRUNEI_B', 'SCS_3'}, {'KK', 'SCS_3'}, {'MIRI', 'SCS_3'}, {'KK', 'HK'}, {'BRUNEI_B', 'HK'}, {'KK', 'SCS_4'}]
check('no shortcut across the Spratly reefs (Dangerous Ground)', not any(set(e) in ACROSS_REEFS for e in edges),
      [e for e in edges if set(e) in ACROSS_REEFS])

# ── sailing distances, nautical miles of the usual routes (rounded figures) ──────────────────────────────────────
SG = 'Port of Singapore (Pasir Panjang)'
for a, b, nm, tol in [('Westports (Port Klang)', SG, 205, .05), (SG, 'Hong Kong (Kwai Tsing)', 1460, .04),
                      (SG, 'Tanjung Priok (Jakarta)', 525, .05), (SG, 'Tanjung Perak (Surabaya)', 760, .05),
                      (SG, 'Busan Port', 2490, .04), (SG, 'Port Botany (Sydney)', 4310, .04),
                      (SG, 'Port of Los Angeles', 7670, .04), (SG, 'Port of Rotterdam', 8288, .04)]:
    r = route(a, b)
    nm_ours = r['km'] / 1.852
    check('%s → %s ≈ %d nm (±%d%%)' % (a, b, nm, tol * 100), abs(nm_ours / nm - 1) <= tol, round(nm_ours))

# never shorter than the straight line, never absurdly longer
for a, b in [('Westports (Port Klang)', 'Miri Port'), ('Westports (Port Klang)', 'Kuching Port (Senari)'),
             ('Westports (Port Klang)', 'Sepanggar Bay Container Port'), (SG, 'Kobe Port'), ('Penang Port (North Butterworth Container Terminal)', 'Port of Colombo')]:
    r = route(a, b)
    s = sea_lanes.km(pt(a), pt(b))
    check('%s → %s: at least the straight line, at most 1.6×' % (a, b), s * 0.999 <= r['km'] <= s * 1.6 + 60, (r['km'], round(s)))

# the short way to Jakarta: Durian, Berhala and Bangka Straits — not round Bangka
jk = route('Westports (Port Klang)', 'Tanjung Priok (Jakarta)')
check('Port Klang → Jakarta through the Bangka Strait', any(v.startswith('BANGKA_') for v in jk['via']) and 'GASPAR' not in jk['via'], jk['via'])
check('Port Klang → Jakarta about 1,230–1,330 km', 1230 < jk['km'] < 1330, jk['km'])

# the line drawn: long legs follow their great circle, and the line never crosses big land
la = route(SG, 'Port of Los Angeles')
check('a Pacific crossing is drawn as a curve (many points)', len(la['line']) > 25, len(la['line']))
check('the drawn line keeps longitudes continuous across 180°', all(abs(b[1] - a[1]) < 180 for a, b in zip(la['line'], la['line'][1:])))
for name, r in (('Jakarta', jk), ('Miri', route('Westports (Port Klang)', 'Miri Port'))):
    pts = r['line']
    check('%s: the line between the waypoints stays off big land' % name,
          not any(sea_lanes.crosses_land(tuple(a), tuple(b), skip_km=14, min_area=1.0) for a, b in zip(pts[1:-2], pts[2:-1])))

# ── the fee records use the same sea km as trips and quotations ──────────────────────────────────────────────────
text = (APP / 'web' / 'route_km_data.js').read_text(encoding='utf-8')
data = json.loads(re.search(r'window\.BM_ROUTE_KM=(\{.*\});?\s*$', text, re.S).group(1))
sys.path.insert(0, str(APP / 'tools'))
import update_route_sea  # noqa: E402
sea = {k: v for k, v in data['routes'].items() if v['mode'] == 'sea'}
check('every sea leg of the route survey has its port', set(k.split('>')[1] for k in sea) <= set(update_route_sea.PORT))
diff = []
for k, v in sea.items():
    a, b = k.split('>')
    r = route(update_route_sea.PORT[a], update_route_sea.PORT[b])
    if round(r['km'], 1) != v['km']:
        diff.append((k, v['km'], round(r['km'], 1)))
check('the survey sea km = the sea-lane engine (run tools/update_route_sea.py after changing the lanes)', not diff, diff)
check('the survey says where its sea km come from', all('sea-lane engine' in v['src'] for v in sea.values()))

# ── the server marks its route results, so a stored sea route of an older engine is worked out again ─────────────
src = (APP / 'backend' / 'places.py').read_text(encoding='utf-8')
check('route results carry the engine version', "out['engine'] = ENGINE" in src and re.search(r'^ENGINE = [34]\b', src, re.M))   # 1C64: 4 = far places on one continent by sea
check('the cache key changed with the engine (old sea routes are not reused)', "'route4:" in src and "'route3:" not in src and "'route2:" not in src)
import trip_requests as T  # noqa: E402
check('a trip keeps the engine version of its route', T._road({'km': 1583, 'mode': 'road+sea', 'engine': 3}).get('engine') == 3)

# ── which land a port is on (the coast of Natural Earth is coarse next to small islands) ────────────────────────
LM = sea_lanes.landmass
check('Westports is on the Peninsula (Pulau Indah has a bridge), not on the islets north of it', LM(*pt('Westports (Port Klang)')) == LM(3.1, 101.6))
check('Northport, PTP, Johor Port, Penang, Kuantan: the Peninsula', len({LM(*pt(n)) for n in ('Northport (Port Klang)', 'Port of Tanjung Pelepas',
      'Johor Port (Pasir Gudang)', 'Penang Port (North Butterworth Container Terminal)', 'Kuantan Port')} | {LM(3.1, 101.6)}) == 1)
check('Labuan is an island (by sea)', LM(*pt('Labuan Port')) != LM(*pt('Kota Kinabalu Port')))
check('Kyushu and Shikoku reach Honshu by road', LM(33.6, 130.4) == LM(34.67, 135.2) == LM(34.07, 134.55))
check('Yangshan reaches Shanghai over the Donghai Bridge', LM(*pt('Shanghai (Yangshan)')) == LM(31.23, 121.47))
check('a coast point is judged by the nearest coast line, not the nearest corner', sea_lanes._seg_km(0.0, 0.5, (0.0, -1.0), (1.0, 1.0)) < 0.3)

# ── the company's own leg says the same km everywhere ───────────────────────────────────────────────────────────
import places as PL  # noqa: E402
PL._cache_get = lambda k: None          # no database here
PL._cache_put = lambda k, v: None
PL._get_json = lambda url, timeout=6: {'code': 'Ok', 'routes': [{'distance': 44000, 'duration': 2400, 'geometry': ''}], 'waypoints': []}
BM, WP = (3.03, 101.584), (2.9488, 101.3082)
r = PL.route(BM, WP)
check('BoilerMech → Westports: the route survey km (as the fee records), not another measurement', r['km'] == 45.1 and 'route survey' in r['source'] and not r['estimated'], r)
check('its driving time follows the survey km', r['lorryMin'] == round(2400 / 60 * PL.LORRY * 45.1 / 44.0), r)
check('the other way round too', PL.route(WP, BM)['km'] == 45.1)
check('other places are measured as usual', PL.route((3.05, 101.6), WP)['km'] == 44.0)
check('a known leg is never flagged as a detour', 'check' not in r)
mass = sea_lanes.landmass(*BM)
check('by sea from BoilerMech: Westports (the port of the fee records) before Northport', sea_lanes.nearest_ports(BM, mass, n=1)[0][0]['name'] == 'Westports (Port Klang)')
k = PL.route(BM, pt('Kuching Port (Senari)'))
check('BoilerMech → Kuching: 45.1 km road + the same sea km as the fee records', k['legs'][0]['km'] == 45.1 and k['portFrom'] == 'Westports (Port Klang)'
      and k['seaKm'] == data['routes']['PK>S_KUCHING']['km'], (k['legs'][0]['km'], k['portFrom'], k['seaKm']))

print('V1C39 SEA ROUTE TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
