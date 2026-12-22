"""1C38: road distance between From and To (backend/places.py) — the routing service is replaced by a stub here, so
the test does not go online. Synthetic positions only."""
import os, sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)

import places as PL
PL._cache_get = lambda k: None          # no database here
PL._cache_put = lambda k, v: None
JB, KL, KCH = (1.4927, 103.7414), (3.1390, 101.6869), (1.5535, 110.3593)
check('position from text', PL.point('3.1390, 101.6869') == KL)
for bad in ('', 'KL', '95,10'):
    try:
        PL.point(bad); check('bad position refused ' + bad, False)
    except ValueError:
        check('bad position refused ' + bad, True)
line = PL.straight_km(JB, KL)
check('straight line JB–KL about 293 km', 288 < line < 297, line)
check('polyline decoded', PL._decode_polyline('_p~iF~ps|U_ulLnnqC_mqNvxq`@') == [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]])
calls = []
def fake(url, timeout=6):
    calls.append(url)
    if 'routing.openstreetmap.de' in url:
        raise OSError('timed out')
    return {'code': 'Ok', 'routes': [{'distance': 329810.8, 'duration': 14198.2, 'geometry': '_p~iF~ps|U_ulLnnqC'}],
            'waypoints': [{'distance': 30.1}, {'distance': 5.2}]}
PL._get_json = fake
r = PL.route(JB, KL)
check('road distance from the routing service', r['km'] == 329.8 and not r['estimated'] and 'OSRM' in r['source'], r)
check('second service used when the first is down', len(calls) == 2 and 'project-osrm' in calls[1] and '103.74140,1.49270;101.68690,3.13900' in calls[1], calls)
check('lorry time longer than the car', r['carMin'] == 237 and r['lorryMin'] == round(14198.2 / 60 * 1.3), r)
check('a sane road is not flagged', 'check' not in r)
PL._get_json = lambda url, timeout=6: {'code': 'Ok', 'routes': [{'distance': 150000, 'duration': 6000, 'geometry': ''}]}
check('a road shorter than the straight line is flagged', 'check' in PL.route(JB, KL))
PL._get_json = lambda url, timeout=6: (_ for _ in ()).throw(OSError('offline'))
r = PL.route(JB, KL)
check('offline: an estimate, clearly marked', r['estimated'] and 340 < r['km'] < 380 and 'Estimated' in r['source'], r)
r = PL.route(KL, KCH)
legs = [l['mode'] for l in r.get('legs', [])]
check('1C39 · Peninsula → Kuching: road to the port, sea along the lanes, road from the port', r.get('mode') == 'road+sea' and legs == ['road', 'sea', 'road'], legs)
sea = next(l for l in r['legs'] if l['mode'] == 'sea')
check('the sea leg follows the Strait of Malacca and the Singapore Strait (not a straight line)', 1100 < sea['km'] < 1320 and len(sea['line']) > 6
      and any(abs(p[0] - 1.2) < 0.2 and 103.3 < p[1] < 104.6 for p in sea['line']), sea['km'])
check('the totals add up', abs(r['km'] - sum(l['km'] for l in r['legs'])) < 0.2 and r['seaKm'] == sea['km'] and r['seaHours'] > 40)
import sea_lanes
check('Singapore and Penang Island are reached by road', sea_lanes.landmass(1.35, 103.82) == sea_lanes.landmass(3.1, 101.6) == sea_lanes.landmass(5.41, 100.31))
check('Borneo is other land', sea_lanes.landmass(1.55, 110.36) != sea_lanes.landmass(3.1, 101.6) and sea_lanes.landmass(5.98, 116.07) == sea_lanes.landmass(1.55, 110.36))
check('the sea line does not cross big land', not any(sea_lanes.crosses_land(tuple(a), tuple(b), skip_km=12, min_area=1.0) for a, b in zip(sea['line'][1:-2], sea['line'][2:-1])))
ports = {p['name']: p for p in sea_lanes.ports()}
jk = sea_lanes.sea_route((ports['Westports (Port Klang)']['lat'], ports['Westports (Port Klang)']['lon']), (ports['Tanjung Priok (Jakarta)']['lat'], ports['Tanjung Priok (Jakarta)']['lon']))
check('Port Klang → Jakarta by sea about 1,300–1,450 km', 1250 < jk['km'] < 1460, jk['km'])
check('same place is 0 km', PL.route(KL, KL)['km'] == 0)
PL._get_json = lambda url, timeout=6: {'features': [
    {'properties': {'name': 'Example Palm Oil Mill', 'osm_value': 'works', 'city': 'Example Town', 'state': 'Pahang', 'countrycode': 'MY'}, 'geometry': {'coordinates': [102.5, 3.5]}},
    {'properties': {'name': 'Elsewhere', 'countrycode': 'ID'}, 'geometry': {'coordinates': [104.0, 1.1]}}]}
s = PL.search('example mill')
check('online places: name, area, position, kind — abroad too', s['places'][0] == {'name': 'Example Palm Oil Mill', 'area': 'Example Town, Pahang', 'lat': 3.5, 'lon': 102.5, 'kind': 'i', 'country': 'MY'} and s['places'][1]['country'] == 'ID', s)
check('too short a search is not sent', PL.search('ab') == {'places': []})

import trip_requests as T
g = T._geo({'name': 'Subang Jaya', 'lat': 3.04, 'lon': 101.58, 'area': 'Selangor, Malaysia', 'kind': 't'}, 'Subang Jaya')
check('picked place kept', g and g['lat'] == 3.04)
check('place dropped when the text was changed', T._geo({'name': 'Subang Jaya', 'lat': 3.04, 'lon': 101.58}, 'Somewhere else') is None)
check('route kept without the map line', T._road({'km': 329.8, 'lorryMin': 308, 'line': [[1, 2]] * 50, 'source': 'x'}) == {'km': 329.8, 'straightKm': None, 'carMin': None, 'lorryMin': 308.0, 'estimated': False, 'noRoad': False, 'source': 'x'})
src = (ROOT / 'server.py').read_text(encoding='utf-8')
check('place routes need Jobs or one of the pages that type a route (1C95)', "if url in ('/api/places/search','/api/places/route'):" in src and "access.allowed_any(self._current_user(),access.modules_for(url,'GET'))" in src.split("if url in ('/api/places/search','/api/places/route'):")[1][:400])
print(f'V1C38 PLACES TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
