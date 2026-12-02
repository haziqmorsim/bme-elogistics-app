"""1C23: quotation historical cost — places matched by the real company, however the name is written."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import cost_history as c   # noqa: E402
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', info)


check('spelling slips are the same place', c.place_score('ISPOC INTERGRATED SUSTAINABLE PALM OIL COMPLEX · JOHOR', 'ISPOC INTEGRATED SUSTAINABLE PALM O8L · JOHOR') == 1.0)
check('BOILERMERCH / BSB / Boilermech, Subang are one place', c.place_score('BSB · SUBANG', 'BOILERMERCH SDN BHD · SUBANG') == 1.0 and c.place_score('Boilermech, Subang', 'BSB') == 1.0)
check('two companies in the same town are not the same route', c.place_score('CATHAY ENGINEERING SDN BHD · KLANG', 'JULIK ENGINEERING SDN BHD · KLANG') == 0.0)
check('Refracon (Kampung Baru Subang) is not Boilermech Subang', c.place_score('BOILERMERCH SDN BHD · SUBANG', 'REFRACON SDN BHD · SHAH ALAM') == 0.0)
check('Westport / Northport / Port Klang are one port', c.place_score('Westport', 'PORT KLANG, MALAYSIA') == 1.0)
check('Sibu is not Bintulu', c.place_score('Sibu', 'BINTULU, SARAWAK') == 0.0)
check('an unknown place still uses the old word matching', c.place_score('Kluang Johor', 'Kluang') > 0)
check('last price: the same route key however the destination is written',
      c._last_route('ISPOC- INTEGRATED SUSTAINABLE PALM OIL COMPLEX · KOTA TINGGI, JOHOR') == c._last_route('ISPOC INTERGRATED SUSTAINABLE PALM OIL COMPLEX · JOHOR'))
check('strict place follows the same rule', c.strict_place('BSB', 'Boilermech, Subang') and not c.strict_place('CATHAY · KLANG', 'JULIK · KLANG'))
def rec(i, origin, dest, rate):
    return {'id': i, 'basis': 'ACTUAL', 'description': 'Transportation 40ft trailer', 'code': '07A', 'service': 'Transport', 'origin': origin, 'dest': dest,
            'uom': 'TRIP', 'quantity': 1, 'netRM': rate, 'grossRM': rate, 'invoiceDate': '2026-10-0' + i, 'supplier': 'Test Haulage Sdn Bhd',
            'invoiceRef': 'A' + i, 'shipment': 'ST9999', 'auditStatus': 'Verified', 'status': 'Verified', 'container': '40FT'}
rows = c.normalise_sources(journey=[rec('1', 'BOILERMERCH SDN BHD · SUBANG', 'ISPOC INTERGRATED SUSTAINABLE PALM OIL COMPLEX · JOHOR', 2500.0),
                                    rec('2', 'JULIK ENGINEERING SDN BHD · KLANG', 'ISPOC INTEGRATED SUSTAINABLE PALM O8L · JOHOR', 2600.0)])
try:
    out = c.search(rows, fee='Transportation 40ft', origin='BSB Subang', destination='ISPOC Kota Tinggi', equipment='40FT', uom='TRIP', locks=('route',))
    got = sorted({str(r.get('ref')) for r in out.get('results', [])})
    check('history search: Boilermech → ISPOC finds the Boilermech trip only', got == ['A1'], out.get('results', out)[:2] if isinstance(out.get('results'), list) else str(out)[:300])
except Exception as exc:  # noqa: BLE001
    check('history search runs', False, repr(exc))
print(f'V1C23 HISTORY PLACE TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
