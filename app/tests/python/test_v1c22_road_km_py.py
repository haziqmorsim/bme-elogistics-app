import re
"""V1C22: road km stored per route — validation, typed distances win, RM per km only for road legs. Synthetic."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c22road.sqlite')
import road_km as R  # noqa: E402

P = Q = 0


def check(name, ok, info=''):
    global P, Q
    if ok:
        P += 1
    else:
        Q += 1
        print('FAIL', name, info)


check('pair key ignores (ADDRESS NOT PRINTED)', R.pair_key('Alpha Mill (ADDRESS NOT PRINTED)', 'beta town') == 'ALPHA MILL>BETA TOWN')
check('no pair for the same place', R.pair_key('X Town', 'x town') == '' and R.pair_key('', 'B') == '')
check('road legs are 02x / 07x', R.is_road_fee({'code': '02G', 'origin': 'A', 'dest': 'B'}) and R.is_road_fee({'code': '07D', 'origin': 'A', 'dest': 'B'})
      and not R.is_road_fee({'code': '05A', 'origin': 'A', 'dest': 'B'}))
for bad in ({'origin': 'A', 'dest': 'A', 'km': 5}, {'origin': 'A', 'dest': 'B', 'km': -1}, {'origin': 'A', 'dest': 'B', 'km': 9999},
            {'origin': 'A', 'dest': 'B', 'status': 'ok'}, {'origin': 'A', 'dest': 'B', 'status': 'weird', 'km': 3}, 'text'):
    try:
        R.clean_route(bad)
        check('refused %r' % (bad,), False)
    except ValueError:
        check('refused %r' % (bad,), True)
r = R.clean_route({'origin': 'A', 'dest': 'B', 'status': 'no_road'})
check('no road needs no km', r['km'] is None and r['status'] == 'no_road')

import db_backend as db  # noqa: E402
path = os.environ['BM_TEST_SQLITE']
with db.connect(path, timeout=5) as conn:
    R.save(conn, [{'origin': 'Alpha', 'dest': 'Beta', 'km': 40.04, 'status': 'ok', 'originPoint': [3, 101]}], 'tester')
    got = R.load(conn)
check('saved and loaded', got['ALPHA>BETA']['km'] == 40.04 and got['ALPHA>BETA']['confirmed'] == 0, got)
with db.connect(path, timeout=5) as conn:
    R.save(conn, [{'origin': 'Alpha', 'dest': 'Beta', 'km': 47, 'status': 'manual'}], 'tester')
    R.save(conn, [{'origin': 'Alpha', 'dest': 'Beta', 'km': 39, 'status': 'ok'}], 'robot')
    got = R.load(conn)
check('a typed distance is not replaced by an estimate', got['ALPHA>BETA']['km'] == 47 and got['ALPHA>BETA']['confirmed'] == 1, got)
recs = [{'id': 1, 'code': '02G', 'origin': 'Alpha', 'dest': 'Beta', 'netRM': 940, 'projectNo': 'PX1'},
        {'id': 2, 'code': '05A', 'origin': 'Alpha', 'dest': 'Beta', 'netRM': 5000},
        {'id': 3, 'code': '07A', 'origin': 'Gamma', 'dest': 'Delta', 'netRM': 300},
        {'id': 4, 'code': '02G', 'origin': 'Alpha', 'dest': 'Beta', 'netRM': 100, '_archived': True}]
fees = R.land_fees(recs, got)
check('only live road fees listed', [f['id'] for f in fees] == [1, 3], fees)
check('RM per km', fees[0]['km'] == 47 and fees[0]['rmPerKm'] == 20.0 and fees[0]['kmConfirmed'])
check('unknown km stays empty', fees[1]['km'] is None and fees[1]['rmPerKm'] is None and fees[1]['kmStatus'] == 'pending')
with db.connect(path, timeout=5) as conn:
    R.forget(conn, 'Alpha', 'Beta')
    check('forget', 'ALPHA>BETA' not in R.load(conn))
leg = R.road_leg({'code': '02D', 'origin': 'Factory X', 'dest': 'Far Port', 'sourceFrom': 'Near Port', 'sourceTo': 'Far Port'})
check('origin trucking: factory to the port of loading', leg == ('Factory X', 'Near Port'), leg)
leg = R.road_leg({'code': '07A', 'origin': 'Factory X', 'dest': 'Site Y', 'sourceFrom': 'Near Port', 'sourceTo': 'Arrival Port'})
check('delivery: port of discharge to the site', leg == ('Arrival Port', 'Site Y'), leg)
leg = R.road_leg({'code': '02B', 'origin': 'Factory X', 'dest': 'Site Y', 'sourceFrom': 'Factory X', 'sourceTo': 'Site Y'})
check('domestic delivery keeps its own route', leg == ('Factory X', 'Site Y'), leg)
f = R.land_fees([{'id': 9, 'code': '02D', 'origin': 'Factory X', 'dest': 'Far Port', 'sourceFrom': 'Near Port', 'netRM': 10}], {})[0]
check('listed with the road leg and the shipment route', f['origin'] == 'Factory X' and f['dest'] == 'Near Port' and f['shipmentRoute'] == 'Factory X → Far Port')
src = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
check('server routes (the all-fees page was removed)', "url=='/api/road-km/fees'" not in src and "url in ('/api/road-km','/api/road-km/forget')" in src)
check('typed km needs journey edit', "Journey edit permission required to type a distance" in src)
page = open(os.path.join(ROOT, 'web/index.html'), encoding='utf-8').read()
check('fee card shows the km saved with the fee, else the surveyed route', 'window.BMRoadKm.cell' not in page and re.search(r'road_km\.js\?v=1C(2[2-9]|[3-9]\d)', page) and '/road_km.html' not in page
      and 'BMRouteTable.feeKmHtml(r)' in page)   # 1C23: else the surveyed route (Google Maps), never a guess (1C39: through feeKm)
check('road km page removed', not os.path.exists(os.path.join(ROOT, 'road_km.html')))
api = open(os.path.join(ROOT, 'backend/invoice_api.py'), encoding='utf-8').read()
check('import keeps the road km with the fee', "record['anchors']={'distanceKm':rec['roadKm']" in api and "road km must be between 0 and 6000" in api)
wb = open(os.path.join(ROOT, 'web/invoice_workbench.js'), encoding='utf-8').read()
check('Invoice Intelligence works the km out from origin and destination', 'function autoRoadKm' in wb and 'roadKmField(f,i,j,scan' in wb and 'BMRoadKm.lookup(o,d)' in wb)
print(f'V1C22 ROAD KM TESTS: {P} passed, {Q} failed')
sys.exit(1 if Q else 0)
