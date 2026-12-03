"""V1C·20: the fee map — every name a fee goes by — and the history checks that use it.

Synthetic names written the way suppliers write them (typos and short forms included); synthetic history rows.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


import fee_map as fm   # noqa: E402

SAME = [
    ('Transport BSB to Soon Hoe Packing', 'Transportation charges'),
    ('Haulage', 'Hualage chargers'),
    ('Haulage charges on 40HC', 'Container haulage to Port Klang 40\'HC'),
    ('Transport', 'Trucking'), ('Transport', 'Lorry charges'), ('Transport', 'Delivery to site'),
    ('Transportation charges 10 ton lorry', 'Transport by 10 tonner lorry'),
    ('Ocean freight', 'O/F'), ('Ocean freight', 'Sea Frt'), ('Ocean freight', 'Seafreight'), ('Ocean freight', 'Transportation (sea)'),
    ('Ocean freight', 'Domestic freight - LCL'), ('THC', 'Terminal handling charges'), ('THC 40\'HC', 'T.H.C. 40HQ'),
    ('B/L fee', 'Bill of Lading'), ('BL FEE', 'B/L'), ('D/O fee', 'Delivery order'),
    ('EDI', 'Dagang Net'), ('EDI fee', 'EDI charges'), ('VGM', 'Verified gross mass'), ('VGM charges', 'SOLAS VGM fee'),
    ('Telex release', 'Surrender B/L fee'), ('SMK fee', 'SMK charges'),
    ('Forwarding charges', 'FWDG'), ('Forwarding chargers', 'Forwarding fees'), ('Documentation fees', 'DOC FEE'),
    ('Custom examination', 'Customs inspection'), ('Customs examination fee', 'Custom attendance fee'),
    ('Declaration fees', 'K1 declaration'), ('Custom clearance chargers', 'Customs brokerage'),
    ('CMC', 'Container maintanence cost'), ('LSF', 'LSS'), ('LSF / LSS', 'Low sulphur surcharge'),
    ('EBS', 'Emergency bunker surcharge'), ('EBS', 'BRS'), ('FAF', 'Fuel adjustment factor'), ('BAF', 'Bunker surcharge'),
    ('Depot gate charges', 'Depoh gate'), ('Seal charges', 'Container seal'), ('Lift on', 'L/O'), ('Lift off', 'LOLO'),
    ('Crane hire chargers', 'Crane'), ('Crane hire', 'Cranage'), ('Forklift', 'Fork lift'),
    ('Stuffing and unstuffing on 40HC', 'Stuffing 40\'HC'), ('Supply labour and stuffing', 'Stuffing'),
    ('Warehouse storage', 'Stroage fee'), ('Insurance', 'INS charges for OOG'),
    ('LCL handling chargers', 'LCL charges'), ('Local container handling chargers', 'LCHC'),
    ('Rate restoration surcharge', 'RR surcharge'), ('Overlength surcharge', 'Over length'),
    ('Low loader', 'Lowbed'), ('Fumigation', 'Fumigated'),
]
DIFFERENT = [
    ('THC', 'THC rate increase'), ('Haulage', 'Haulage recovery charges'), ('Transport', 'Transport adjustment factor'),
    ('B/L fee', 'B/L amendment'), ('Ocean freight', 'Freight rate surcharge'), ('Ocean freight', 'Air freight'),
    ('Container maintenance', 'Channel maintenance'), ('EBS', 'LSF'), ('BAF', 'FAF'), ('Seal', 'VGM'),
    ('Documentation fees', 'Forwarding charges'), ('EDI', 'SMK'), ('Custom examination', 'Custom clearance'),
    ('Lift on', 'Depot gate'), ('Crane hire', 'Forklift'), ('Storage', 'Stuffing'), ('Insurance', 'OOG surcharge'),
    ('THC 20\'GP', 'THC 40\'HC'), ('Transportation 10 ton lorry', 'Transportation 3 ton lorry'), ('Low loader', 'Trailer'),
    ('Documentation fee - origin', 'Documentation fees - destination'), ('DG surcharge', 'DG submission / LPK approval'),
]
for a, b in SAME:
    check(f'one fee: {a!r} = {b!r}', fm.same_fee(a, b) == 'same', (fm.classify(a), fm.classify(b)))
for a, b in DIFFERENT:
    check(f'different fees: {a!r} ≠ {b!r}', fm.same_fee(a, b) != 'same', (fm.classify(a), fm.classify(b)))
check('a bundle is only related: haulage + unloading at site', fm.same_fee("Hualage chargers from port to agent's warehouse 40'HC + unloading at site", 'Haulage 40HC') == 'related')
check('a combined B/L / SMK / Telex line is only related to the B/L fee', fm.same_fee('Bill of Lading/SMK/Telex', 'B/L fee') == 'related')
check('“BL Telex” is not the B/L fee', fm.same_fee('BL TELEX', 'BL fee') != 'same')

# places inside a fee name
f = fm.classify('Transport BSB to Soon Hoe Packing')
check('a place named “… Packing” is the destination, not a packing fee', f.types == ('TRANSPORT',) and f.origin == 'BSB' and f.destination == 'SOON HOE PACKING', f)
f = fm.classify('TRANSPORTATION CHARGES-1 TON - FROM NORTHPORT TO BOILERMECH, SUBANG DATED ON 08/10/2026')
check('“from … to …” with a date after it', f.types == ('TRANSPORT',) and f.origin == 'NORTHPORT' and f.destination.startswith('BOILERMECH') and '08' not in f.destination and '1T' in f.vehicle, f)
f = fm.classify('Example Engineering Sdn Bhd · Klang to Sample Oil Mill · Pahang · CARGO / 20T/40FT / 40.0FT · DO A1 0001')
check('an Excel land-transport row is transport with its route and lorry', f.types == ('TRANSPORT',) and 'KLANG' in f.origin and f.destination.startswith('SAMPLE OIL MILL') and '20T' in f.vehicle, f)
f = fm.classify('Ocean freight from PKLG to POD, Abidjan included EBS - high cube')
check('ocean freight with its ports', f.primary == 'OCEAN_FREIGHT' and f.origin == 'PORT KLANG' and 'ABIDJAN' in f.destination and 'HC' in f.containers, f)
check('“Direct loading to vessel” is sea freight, not a route', fm.classify('Direct loading to vessel').primary == 'OCEAN_FREIGHT')
check('“… at agent warehouse” is where, not a storage fee', fm.classify('Supply forklift rigger for unstuffing at agent warehouse - 40HC').types[:1] != ('STORAGE',)
      and 'STORAGE' not in fm.classify('Supply forklift rigger for unstuffing at agent warehouse - 40HC').types)
check('“BAF surcharge for mobile crane” is BAF', fm.classify('BAF surcharge for mobile crane').types == ('BAF',))
check('a label for the screen', fm.label('Hualage') == 'Land transport / haulage')
for q, v, want in (('BSB', 'Boilermech Sdn Bhd · Subang', True), ('Soon Hoe Packing', 'Soon Hoe Packing Sdn Bhd · Klang', True),
                   ('Soon Hoe Packing', 'Dara Lam Soon Oil Mill · Pahang', False), ('Port Klang', 'Westport', True), ('Northport', 'Port Klang', True),
                   ('Port Klang', 'Subang', False)):
    check(f'place {q!r} vs {v!r}', fm.place_match(q, v) == want)

# the Historical Price Check (quotation) with the map
import quotation_price_history as qh   # noqa: E402
base = {'basis': 'ACTUAL', 'netRM': 450.0, 'quantity': 1, 'uom': 'TRIP', 'invoiceDate': '2026-10-08', 'auditStatus': 'LINE_VERIFIED', 'supplier': 'ACME'}
rows = [
    dict(base, id=1, invoiceRef='A1', description='TRANSPORTATION CHARGES - 10 TON - FROM BOILERMECH SUBANG TO SOON HOE PACKING SDN BHD', origin='', dest='', tonnage='10T'),
    dict(base, id=2, invoiceRef='A2', description='Hualage chargers', origin='Boilermech · Subang', dest='Soon Hoe Packing Sdn Bhd · Klang', tonnage='10T', netRM=480.0),
    dict(base, id=3, invoiceRef='A3', description='Lorry transport', origin='Boilermech · Subang', dest='Dara Lam Soon Oil Mill · Pahang', tonnage='10T'),
    dict(base, id=4, invoiceRef='A4', description='Haulage recovery charges', origin='Boilermech · Subang', dest='Soon Hoe Packing', tonnage='10T'),
    dict(base, id=5, invoiceRef='A5', description='Transport + unloading at site', origin='Subang', dest='Soon Hoe Packing', tonnage='10T'),
    dict(base, id=6, invoiceRef='A6', description='THC', origin='Subang', dest='Soon Hoe Packing'),
    {'id': 7, 'basis': 'ACTUAL', 'code': '02B', 'service': 'Inland transport / delivery', 'invoiceRef': 'X7', 'invoiceDate': '2026-09-01', 'netRM': 500.0,
     'quantity': 1, 'uom': 'TRIP', 'supplier': 'ACME', 'auditStatus': 'SOURCE-DERIVED SERVICE', 'status': 'SOURCE-LINKED',
     'description': 'Boilermech Sdn Bhd · Subang to Soon Hoe Packing Sdn Bhd · Klang · CARGO / 10T/15-17FT · DO A1 0001',
     'origin': 'Boilermech Sdn Bhd · Subang', 'dest': 'Soon Hoe Packing Sdn Bhd · Klang'},
]
d = qh.query(rows, fee='Transport BSB to Soon Hoe Packing', origin='', destination='', uom='TRIP', tonnage='10')
ids = sorted(int(x['id']) for x in d['comparable'])
check('history: “Transport BSB to Soon Hoe Packing” finds the same transport under other names', ids == [1, 2], d['comparable'])
check('… the route comes from the fee name', d['route'] == {'origin': 'BSB', 'destination': 'SOON HOE PACKING', 'fromFeeName': True} and d['feeType'] == 'Land transport / haulage', d.get('route'))
rv = {int(x['id']): x for x in d['review']}
check('… another destination sharing a word is not this route (1C26: other lanes are not rates for it, only counted; 1C40: compared per km apart)', 3 not in rv and d.get('otherRouteCount', 0) >= 1 and 'other routes are not rates for this route' in d['note'], (rv.get(3), d.get('otherRouteCount')))
check('… a surcharge with the same word is left out', 4 not in rv and 4 not in ids)
check('… a bundle is shown for review only', 5 in rv and 'Related fee' in rv[5]['reason'])
check('… a different fee is left out', 6 not in rv and 6 not in ids)
check('… the Excel transport register row is found (for review: no fee-level verification)', 7 in rv and rv[7]['routeMatches'] and rv[7]['mappedAs'] == 'Land transport / haulage', rv.get(7))
x7 = rv.get(7) or {}
check('… shown as same fee and same route, with a guide rate per trip (not certified)', x7.get('sameFeeSameRoute') and x7.get('indicativeRate') == 500.0 and x7.get('indicativeUom') == 'TRIP' and x7.get('unitRate') is None, x7)
d3 = qh.query(rows, fee='Transport BSB to Soon Hoe Packing', origin='', destination='', uom='TRIP', tonnage='20')
check('… another lorry size is not a guide for this one', not any(x.get('sameFeeSameRoute') for x in d3['review'] if x['id'] == '7'))
check('… each row says how its name was recognised', all(x.get('mappedAs') for x in d['comparable'] + d['review']))
d2 = qh.query(rows, fee='Transport', origin='', destination='', uom='TRIP')
check('no route anywhere: the page is told to fill it in', not d2['comparable'] and 'Fill Origin and Destination' in d2['note'])
check('old rule kept: THC is not THC rate increase', not qh.name_match('THC', 'THC rate increase') and qh.name_match('CMC', 'Container Maintenance Chargers'))

src = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
check('a transport fee also looks in the Excel transport register (cached 10 min)', "transport=fee_map.classify(val('fee')).primary=='TRANSPORT'" in src and 'def _excel_land_rows(max_age=600)' in src)
js = open(os.path.join(ROOT, 'web/quotation_workbench.js'), encoding='utf-8').read()
check('the page shows how the fee was recognised and accepts a route in the fee name', 'Recognised as' in js and 'history-mapped' in js and '(?:TO|FROM)' in js)

print(f'V1C20 FEE MAP TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
