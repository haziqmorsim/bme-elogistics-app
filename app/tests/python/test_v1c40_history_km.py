"""1C40 · The quotation's history check measures every line by its km and lorry size (the same km as Journey and
Insights), compares lorry sizes as numbers, keeps one line per real charge, and lists the same fee on other routes
per km. Synthetic records only."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
import fee_km  # noqa: E402
import quotation_price_history as qh  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:400])


def row(i, origin, dest, net, size, date='2026-08-20', inv='INV-%d', do='DO %d', desc=None, src=None):
    return {'id': i, 'basis': 'ACTUAL', 'code': '02B', 'supplier': 'Example Haulage', 'invoiceDate': date, 'invoiceRef': inv % i if '%' in inv else inv,
            'origin': origin, 'dest': dest, 'netRM': net, 'service': 'Origin trucking',
            'description': desc or '%s to %s · Cargo / %s · %s' % (origin, dest, size, do % i if '%' in do else do),
            'anchors': {'vehicleRatedTonnage': size, 'vehicleType': 'Cargo', 'transportMode': 'Road / lorry'}, 'source': src or 'Excel register'}


BM, BACRE, CATHAY, DLS = 'BOILERMERCH SDN BHD · SUBANG', 'BACRE GEBENG SDN BHD · PAHANG', 'CATHAY ENGINEERING SDN BHD · KLANG', 'DARA LAM SOON OIL MILL · PAHANG'
rows = [row(1, BM, BACRE, 1700, '20T/40FT'), row(2, BM, BACRE, 900, '10T/20FT'),
        row(3, CATHAY, BACRE, 1750, '20T/40FT'), row(4, CATHAY, DLS, 1900, '20T/40FT'), row(5, CATHAY, DLS, 1100, '10T'),
        # the same charge as line 4, from the Excel register, worded differently
        row(6, CATHAY, DLS, 1900, '20T / 40FT', inv='INV-4', do='DO 26041', desc='%s to %s · Cargo / 20T / 40FT · DO 26041' % (CATHAY, DLS)),
        # a second trip on the same invoice, another delivery order: a real second line
        row(7, CATHAY, DLS, 1900, '20T/40FT', inv='INV-4', do='DO 26077')]
rows[3]['invoiceRef'] = 'INV-4'
rows[3]['description'] = '%s to %s · Cargo / 20T/40FT / 40.0FT · DO 26041' % (CATHAY, DLS)
rows[5]['isExcelSource'] = True                       # line 6 comes from the Excel register
rows[6]['isExcelSource'] = True

d = qh.query(rows, fee='Transportation 20T 40FT', origin='Boilermech Subang', destination='BACRE Gebeng', tonnage='20', uom='TRIP')
same = {int(r['id']): r for r in d['comparable'] + d['review']}
km_bm = fee_km.route(BM, BACRE)['km']
check('same route: the line has its km (the same as Journey and Insights)', same[1]['km'] == km_bm and same[1]['kmScope'] == 'line', same.get(1))
check('… RM per km of the trip, its lorry size and RM per tonne-km', same[1]['perKm'] == round(1700 / km_bm, 2) and same[1]['lorryT'] == 20
      and same[1]['perTkm'] == round(1700 / (20 * km_bm), 4), same.get(1))
check('“20T/40FT” is the 20 t lorry asked for (sizes compared as numbers)', same[1]['sameFeeSameRoute'], same.get(1))
check('a 10 t lorry on the same route is not the size asked for', 2 not in same or not same[2]['sameFeeSameRoute'], same.get(2))
others = {int(r['id']): r for r in d['otherRoutes']}
check('other routes: the same fee and lorry size, per km', set(others) == {3, 4, 7}, sorted(others))
km_c = fee_km.route(CATHAY, DLS)['km']
check('… each with its own km and RM per km', others[4]['km'] == km_c and others[4]['perKm'] == round(1900 / km_c, 2), others.get(4))
check('… one line per real charge (the Excel register copy of line 4 is left out, a second trip is kept)', 6 not in others and 7 in others)
check('… a 10 t lorry on another route is not listed for a 20 t quote', 5 not in others)
check('… the note says they are compared per km', 'compared per km' in d['note'] and d['otherRouteCount'] >= 3, d['note'])
d2 = qh.query(rows, fee='Container haulage 40ft container', origin='Boilermech Subang', destination='BACRE Gebeng', tonnage='', uom='TRIP')
same2 = {int(r['id']): r for r in d2['review']}
check('a lorry’s “40ft” from the fee name is its length, not a container type', 1 in same2 and same2[1]['sameFeeSameRoute']
      and (2 not in same2 or not same2[2]['sameFeeSameRoute']), (same2.get(1, {}).get('sameFeeSameRoute'), same2.get(2, {}).get('sameFeeSameRoute')))
check('numbers in sizes', qh._tonnes('20T/40FT') == 20 and qh._tonnes('05T/15-17FT') == 5 and qh._tonnes('20', True) == 20 and qh._tonnes('20') is None
      and qh._feet('40.0FT') == 40 and qh._feet('20T/40FT') == 40 and qh._feet('40', True) == 40)
check('the quotation’s own route km by the same rules (for typed Origin / Destination)', d['routeKm'] and d['routeKm']['km'] == fee_km.route('Boilermech Subang', 'BACRE Gebeng')['km'], d.get('routeKm'))
dsea = qh.query(rows, fee='Transportation 20T 40FT', origin='Boilermech Subang', destination='Miri', tonnage='20', uom='TRIP')
check('… a sea route with its legs (a lorry fee then takes the road leg)', [l['mode'] for l in dsea['routeKm']['legs']] == ['road', 'sea'], dsea.get('routeKm'))
# two alike trips of one source are two lines; each has its copy in the other source
twins = [row(11, CATHAY, BACRE, 1750, '20T/40FT', inv='INV-9', do=''), row(12, CATHAY, BACRE, 1750, '20T/40FT', inv='INV-9', do=''),
         row(13, CATHAY, BACRE, 1750, '20T/40FT', inv='INV-9', do=''), row(14, CATHAY, BACRE, 1750, '20T/40FT', inv='INV-9', do='')]
for r in twins[2:]:
    r['isExcelSource'] = True
d3 = qh.query(twins, fee='Transportation 20T 40FT', origin='Boilermech Subang', destination='Example Town', tonnage='20', uom='TRIP')
check('two alike trips stay two lines; their Excel copies are left out', len(d3['otherRoutes']) == 2, [r['id'] for r in d3['otherRoutes']])
print('V1C40 HISTORY KM TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
