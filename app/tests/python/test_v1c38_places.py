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
check('Peninsula ↔ Borneo: no road, no made-up distance', r.get('noRoad') and r['km'] is None, r)
check('same place is 0 km', PL.route(KL, KL)['km'] == 0)
PL._get_json = lambda url, timeout=6: {'features': [
    {'properties': {'name': 'Example Palm Oil Mill', 'osm_value': 'works', 'city': 'Example Town', 'state': 'Pahang', 'countrycode': 'MY'}, 'geometry': {'coordinates': [102.5, 3.5]}},
    {'properties': {'name': 'Elsewhere', 'countrycode': 'ID'}, 'geometry': {'coordinates': [104.0, 1.1]}}]}
s = PL.search('example mill')
check('online places: name, area, position, kind', s['places'] == [{'name': 'Example Palm Oil Mill', 'area': 'Example Town, Pahang', 'lat': 3.5, 'lon': 102.5, 'kind': 'i', 'country': 'MY'}], s)
check('too short a search is not sent', PL.search('ab') == {'places': []})

import trip_requests as T
g = T._geo({'name': 'Subang Jaya', 'lat': 3.04, 'lon': 101.58, 'area': 'Selangor, Malaysia', 'kind': 't'}, 'Subang Jaya')
check('picked place kept', g and g['lat'] == 3.04)
check('place dropped when the text was changed', T._geo({'name': 'Subang Jaya', 'lat': 3.04, 'lon': 101.58}, 'Somewhere else') is None)
check('route kept without the map line', T._road({'km': 329.8, 'lorryMin': 308, 'line': [[1, 2]] * 50, 'source': 'x'}) == {'km': 329.8, 'straightKm': None, 'carMin': None, 'lorryMin': 308.0, 'estimated': False, 'noRoad': False, 'source': 'x'})
src = (ROOT / 'server.py').read_text(encoding='utf-8')
check('place routes need Quotation access', "if url in ('/api/places/search','/api/places/route'):" in src and "access.allowed(self._current_user(),'quotation','view')" in src.split("if url in ('/api/places/search','/api/places/route'):")[1][:400])
print(f'V1C38 PLACES TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
