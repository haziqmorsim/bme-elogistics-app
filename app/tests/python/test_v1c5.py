"""V1C·5 (round 5): the packing list in categories, the AI difference check, the packing record and standards, item
sizes, the saved decisions, and a packing list read from PDF.

Everything here is generated in the test (no customer document is embedded): two small made-up packing lists in the
layout of the real sheets, written as a workbook and — when reportlab and a PDF reader are available — as a PDF.
The database part runs on a throw-away SQLite file."""
import io
import os
import re
import sqlite3
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
P = F = 0


def check(name, cond, info=''):
    global P, F
    if cond:
        P += 1
    else:
        F += 1
        print('FAIL', name, info)


def read(f):
    return open(f, encoding='utf-8').read()


import openpyxl
import packing_list as pl
import packing_sections as ps
import packing_geometry as pg
import packing_hardware as hw
import packing_diff as pd
import packing_methods as pm
import packing_insight as pi

HEAD = ['NO. OF PACKAGES', 'NO', 'ITEMS CODE', 'DESCRIPTION', 'QTY', 'UOM', 'WEIGHT (KGS)', 'L', 'W', 'H', 'TOTAL VOLUME', 'PICK-UP POINT']


def vol(l, w, h, n=1):
    return round(l * w * h * n, 4)


def rows_new():
    """The current list: a drum, a tube bundle under its heading, a package without a size, a range of brick cases,
    a hollow chimney with its bolts, a pipe bundle, a small pump case, and a dust collector the old list did not have."""
    r = [
        ['A-1', 1, '-', 'STEAM DRUM C/W', 1, 'UNIT', 11000, 6.7, 1.95, 2.1, vol(6.7, 1.95, 2.1), 'YARD A'],
        ['(1 PACKAGE)', 2, '-', 'BASE PLATE,MANHOLE COVER & CLAMPING DOG', 2, 'SETS'],
        [],
        [],
        [None, None, None, '2" DIA TUBE NO. BMWT 7101'],
        ['A-2', 1, '-', "2'' BOILER TUBE REF BB-1", 36, 'LGHS', 2200, 7.9, 0.9, 0.85, vol(7.9, 0.9, 0.85), 'YARD A'],
        ['(1 PACKAGE)', 2, '-', "2'' BOILER TUBE REF BB-2", 36, 'LGHS'],
        [],
        ['A-3', 1, '-', 'VG STRUCTURE / VIBRATING GRATE', 1, 'UNIT'],
        ['(1 PACKAGE)', 2, '-', 'MOTOR ELEKTRIM SQ 5.5HP 6P', 1, 'UNIT'],
        [],
        ['A-4 TO', 1, '-', 'COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 1950, 'PCS', 1940, 1.18, 1.16, 1.51, vol(1.18, 1.16, 1.51, 3), 'YARD B'],
        ['A-6', None, None, '(650PCS/CASE)', None, 'X', 3],
        ['(3 CASES)', None, None, None, None, None, 5820],
        [],
        ['A-7', 1, '-', 'MS CHIMNEY C/W', 1, 'UNIT', 1200, 1.8, 1.85, 1.84, vol(1.8, 1.85, 1.84), 'YARD A'],
        ['(1 CASE)', 2, '-', 'BOLT & NUT MS - M12 X 35', 1000, 'SET'],
        [],
        ['A-8', 1, '-', 'PIPE SCH40 2" X 6M', 10, 'LGTHS', 900, 6.1, 0.5, 0.4, vol(6.1, 0.5, 0.4), 'YARD A'],
        ['(1 PACKAGE)', 2, '-', 'ANGLE MS 50 X 50 X 6 X 6M', 8, 'LGTHS'],
        [],
        ['A-9', 1, '-', 'EBARA PUMP 3D 50-160', 1, 'UNIT', 150, 0.87, 0.74, 0.77, vol(0.87, 0.74, 0.77), 'YARD A'],
        ['(1 CASE)'],
        [],
        ['A-10', 1, '-', 'DUST COLLECTOR MAIN TRANSITION', 1, 'UNIT', 3000, 6.0, 4.0, 4.0, 96.0, 'YARD C'],
        ['(1 PACKAGE)'],
    ]
    return r


def rows_old():
    """The earlier list: the drum packed smaller, the tubes bigger, the grate WITH its size, a gas duct, no chimney."""
    return [
        ['B-1', 1, '-', 'STEAM DRUM C/W', 1, 'UNIT', 10960, 6.7, 1.8, 2.1, vol(6.7, 1.8, 2.1), 'YARD A'],
        ['(1 PACKAGE)', 2, '-', 'BASE PLATE,MANHOLE COVER & CLAMPING DOG', 2, 'SETS'],
        [],
        [],
        [None, None, None, '2" DIA TUBE NO. BMWT 7001'],
        ['B-2', 1, '-', "2'' BOILER TUBE REF BB-1", 36, 'LGHS', 2250, 7.9, 1.0, 1.0, vol(7.9, 1.0, 1.0), 'YARD A'],
        ['(1 PACKAGE)', 2, '-', "2'' BOILER TUBE REF BB-2", 36, 'LGHS'],
        [],
        ['B-3', 1, '-', 'VG STRUCTURE / VIBRATING GRATE', 1, 'UNIT', 15400, 7.5, 3.55, 2.7, vol(7.5, 3.55, 2.7), 'YARD A'],
        ['(1 PACKAGE)', 2, '-', 'MOTOR ELEKTRIM SQ 5.5HP 6P', 1, 'UNIT'],
        [],
        ['B-4 TO', 1, '-', 'COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 1950, 'PCS', 1940, 1.18, 1.16, 1.51, vol(1.18, 1.16, 1.51, 3), 'YARD B'],
        ['B-6', None, None, '(650PCS/CASE)', None, 'X', 3],
        ['(3 CASES)', None, None, None, None, None, 5820],
        [],
        ['B-7', 1, '-', 'GAS DUCT GD-002 ELBOW', 1, 'UNIT', 1600, 4.0, 2.0, 2.0, 16.0, 'YARD A'],
        ['(1 PACKAGE)'],
        [],
        ['B-8', 1, '-', 'PIPE SCH40 2" X 6M', 10, 'LGTHS', 900, 6.1, 0.5, 0.4, vol(6.1, 0.5, 0.4), 'YARD A'],
        ['(1 PACKAGE)', 2, '-', 'ANGLE MS 50 X 50 X 6 X 6M', 8, 'LGTHS'],
        [],
        ['B-9', 1, '-', 'EBARA PUMP 3D 50-160', 1, 'UNIT', 150, 0.87, 0.74, 0.77, vol(0.87, 0.74, 0.77), 'YARD A'],
        ['(1 CASE)'],
    ]


def totals(rows):
    kg = cbm = 0.0
    for r in rows:
        if len(r) > 10 and isinstance(r[6], (int, float)) and isinstance(r[10], (int, float)):
            n = 3 if str(r[0]).endswith('TO') else 1
            kg += r[6] * n
            cbm += r[10]
    return round(kg), round(cbm, 4)


def book(serial, rows, total=True):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'PACKING LIST'
    for row in (['BOILERTEST SDN. BHD'], ['PACKING LIST'], ['END USER: TEST MILL SDN BHD', None, None, None, 'SERIAL NO.: ' + serial],
                [None, None, None, None, 'CAPACITY: 3535SAT VG'], HEAD):
        ws.append(row)
    for row in rows:
        ws.append(row)
    if total:
        kg, cbm = totals(rows)
        ws.append([])
        ws.append([None, None, None, 'SHIPPING MARK'])
        ws.append([None, None, None, None, None, None, kg, None, None, None, cbm])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


NEW = pl.read_file(book('PB7101', rows_new()), 'new.xlsx')['sheets'][0]
OLD = pl.read_file(book('PB7001', rows_old()), 'old.xlsx')['sheets'][0]
pk = {p['id']: p for p in NEW['packages']}

# ── the reader: blocks, headings, ranges, a package without a size ────────────────────────────────
check('packages and totals', len(NEW['packages']) == 7 and NEW['totals']['packages'] == 9 and abs(NEW['totals']['cbm'] - totals(rows_new())[1]) < 1e-3, NEW['totals'])
check('grand total row read and equal to the packages', NEW['grand'] and abs(NEW['grand']['cbm'] - NEW['totals']['cbm']) < 1e-3 and not [i for i in NEW['issues'] if i['kind'] == 'total'], NEW['issues'])
check('a range of identical cases is one row with n', pk['A-4 TO A-6']['n'] == 3 and abs(pk['A-4 TO A-6']['cbm'] - vol(1.18, 1.16, 1.51, 3)) < 1e-3 and pk['A-4 TO A-6']['ptype'] == 'CASE', pk.get('A-4 TO A-6'))
check('pieces per case from "(650PCS/CASE)"', pk['A-4 TO A-6']['per'] == {'qty': 650, 'uom': 'PCS', 'pack': 'CASE'}, pk['A-4 TO A-6'].get('per'))
check('items stay inside their own package', [i['desc'] for i in pk['A-1']['items']] == ['STEAM DRUM C/W', 'BASE PLATE,MANHOLE COVER & CLAMPING DOG']
      and [(i['desc'], i['qty'], i['uom']) for i in pk['A-2']['items']] == [("2'' BOILER TUBE REF BB-1", 36.0, 'LGHS'), ("2'' BOILER TUBE REF BB-2", 36.0, 'LGHS')], pk['A-2']['items'])
check('heading above a package is its section heading', pk['A-2']['secRaw'] == '2" DIA TUBE NO. BMWT 7101' and pk['A-1']['secRaw'] == '', (pk['A-2']['secRaw'], pk['A-1']['secRaw']))
um = NEW['unmeasured']
check('a package without weight and size is listed, never counted', [u['id'] for u in um] == ['A-3'] and len(um[0]['items']) == 2 and 'A-3' not in pk
      and any(i['kind'] == 'nosize' for i in NEW['issues']), (um, NEW['issues']))
check('its items never slide into the package above', len(pk['A-2']['items']) == 2)
check('package type from "(1 CASE)"', pk['A-7']['ptype'] == 'CASE' and pk['A-1']['ptype'] == 'PACKAGE')
check('a DO number typed as a number reads without ".0"', pl._txt(24384.0) == '24384' and pl._txt(1.5) == '1.5' and pl._txt(None) == '')
check('an Excel date serial in the packing note is shown as its date', pl._note(45447.0) == '6/4/2024' and pl._note('OK-9/2/23') == 'OK-9/2/23' and pl._cell_date(45447.0, True) == '2024-04-06')

# ── categories, in the order of the sheet ─────────────────────────────────────────────────────────
S = {p['id']: p['sec'] for p in NEW['packages']}
check('every package has its category', S == {'A-1': 'STEAM DRUM', 'A-2': '2" DIA TUBE', 'A-4 TO A-6': 'REFRACTORY', 'A-7': 'CHIMNEY', 'A-8': 'PIPES', 'A-9': 'PUMPS',
                                              'A-10': 'DUST COLLECTOR'}, S)
check('unmeasured package is categorised too', um[0]['sec'] == 'VIBRATING GRATE', um[0].get('sec'))
order = [s['sec'] for s in ps.sections(NEW['packages'])]
check('categories come in sheet order', order == sorted(order, key=ps.order_key) and order[0] == 'STEAM DRUM' and order[-1] == 'DUST COLLECTOR', order)
check('big equipment is matched before small parts', ps.section_of('GAS DUCT GD-002-1 ELBOW 90 DEGREE') == 'GAS DUCT' and ps.section_of('AUGER CONVEYOR C/W SPROCKET') == 'ASH CONVEYORS'
      and ps.section_of('ELBOW SGP 1"') == 'FITTINGS, BOLTS & NUTS', (ps.section_of('GAS DUCT GD-002-1 ELBOW 90 DEGREE'), ps.section_of('AUGER CONVEYOR C/W SPROCKET'), ps.section_of('ELBOW SGP 1"')))
check('tube bundles are only compared with the same tube references', pl.like_key(pk['A-2']) == pl.like_key(OLD['packages'][1]) and pl.like_key(pk['A-2']) != pl.like_key(pk['A-1']))

# ── item sizes: only what the description or a standard says ─────────────────────────────────────
g = pg.infer
check('boiler tube: nominal diameter, bent, length from the package', g("2'' BOILER TUBE REF BB-9", 'LGHS') == {'k': 'tube', 'd': 0.0508, 'l': None, 'src': 'nominal', 'what': 'boiler tube', 'bent': True})
check('pipe: NPS outside diameter and typed length', g('PIPE SCH40 2" X 6M', 'LGTHS')['d'] == 0.0603 and g('PIPE SCH40 2" X 6M', 'LGTHS')['l'] == 6.0 and g('PIPE SCH40 2" X 6M')['src'] == 'desc')
check('bricks: three sizes in mm', (g('SK34 FIREBRICKS (SIZE: 230MM X 114MM X 75MM)', 'PCS')['a'], g('SK34 FIREBRICKS (SIZE: 230MM X 114MM X 75MM)', 'PCS')['c']) == (0.23, 0.075))
check('I-beam and channel with their length', g('V/WUX-01 = 400X200I = 6453', 'LGHS') == {'k': 'beam', 'sec': 'I', 'h': 0.4, 'b': 0.2, 'l': 6.453, 'src': 'desc'}
      and g("ITEM MARKED 'D' 200X80C = 849", 'LGHS')['l'] == 0.849 and g('100X50C X 1414MM FOR PLATFORM', 'LGTHS')['sec'] == 'C')
check('plates cut from flat bar', g('BRICK HOOK MS 3T X 25 X 100 FLAT BAR', 'PCS')['c'] == 0.003 and g('LOOSE PAD LP1 = 18THK 300X70', 'PCS')['a'] == 0.3)
check('rolled chimney plate is a hollow shell', g('Ø1800 CHIMNEY PLATE 9 THK X 6FEET', 'PCS')['k'] == 'shell' and abs(g('Ø1800 CHIMNEY PLATE 9 THK X 6FEET', 'PCS')['l'] - 1.8288) < 1e-4)
check('a size on the row below the name counts', g('ROCKWOOL SLAB S960 100KG/M3', 'BALES', 24, 'SIZE : 1200*600*50MM')['k'] == 'box')
check('a fabricated part has no made-up size', g('BOILER CASING DRP-12', 'PCS') == {'k': 'unknown'} and g('GAS DUCT FLANGE F4', 'NO') == {'k': 'unknown'} and g('MOTOR 5.5HP', 'UNIT') == {'k': 'unknown'})
b = hw.estimate('BOLT & NUT MS - M12 X 35', 'SET')
check('bolts: a volume from the standard size, packed loose', b['k'] == 'bulk' and 1.2e-5 < b['v'] < 2.4e-5 and b['src'] == 'nominal' and b['what'] == 'bolts & nuts', b)
check('imperial and anchor bolts', hw.estimate('BOLT & NUT MS - 5/8"X4"', 'SET')['v'] > b['v'] and hw.estimate('ANCHOR BOLT/NUT 1"X450', 'SET')['v'] > 5e-4)
f4 = hw.estimate('FLANGE #300 SORF (N)-4"', 'PCS')
check('flange: a disc from ASME B16.5', f4 == {'k': 'tube', 'd': 0.254, 'l': 0.0318, 'src': 'nominal', 'what': 'flange', 'stand': True}, f4)
check('a rating is never read as a size', hw.estimate('RED BUSH #3000-1/2" X 3/8" NPT', 'PCS')['v'] < 1e-4 and hw.estimate('ELBOW #3000 1/2”NPT', 'PCS')['v'] < 1e-4)
check('cable by the metre', 0.004 < hw.estimate('ARMOULD CABLE XLPE- 150MMX4C', 'METER')['v'] < 0.006)
check('names that are not standard parts stay unknown', hw.estimate('UNDERGRATE HOPPER FLANGE', 'LGHS') is None and hw.estimate('SUBMERGED ASH CONVEYOR SPRING C/W JACK BOLT', 'SET') is None
      and hw.estimate('BALL VALVE 1PC SS 1/2"(SCREW)', 'PCS') is None)
import copy
D = copy.deepcopy(NEW['packages'])
pg.describe(D, {})
dk = {p['id']: p for p in D}
check('one unit crated on its own is drawn to its crate', dk['A-1']['items'][0]['g'].get('main') and dk['A-1']['items'][0]['g']['k'] == 'tube' and dk['A-1']['items'][0]['g']['src'] == 'est')
check('a chimney is a hollow shell as big as its case', dk['A-7']['items'][0]['g']['k'] == 'shell' and dk['A-7']['items'][0]['g'].get('main') and dk['A-7']['items'][1]['g']['k'] == 'bulk')
mixed = {'L': 1.8, 'W': 1.1, 'H': 1.2, 'n': 1, 'sec': 'VALVES & MOUNTINGS', 'items': [{'desc': 'SAFETY VALVE 300', 'qty': 1, 'uom': 'PCS'}] + [{'desc': 'GLOBE VALVE %d' % i, 'qty': 2, 'uom': 'PCS'} for i in range(6)]}
pg.describe([mixed], {})
check('the first line of a mixed case is NOT the unit', not mixed['items'][0]['g'].get('main') and mixed['items'][0]['g']['k'] == 'unknown')
check('pieces per package of a range', dk['A-4 TO A-6']['items'][0]['each'] == 650.0)
fill = pg.package_fill(dk['A-4 TO A-6'])
check('bricks: fill from their real size', fill['unknownLines'] == 0 and 0.4 < fill['fill'] < 0.5, fill)
lib = {pg.size_key({'desc': 'EBARA PUMP 3D 50-160'}): {'k': 'box', 'a': 0.8, 'b': 0.5, 'c': 0.6}}
D2 = copy.deepcopy(NEW['packages'])
pg.describe(D2, lib)
check('a saved size is used and marked as saved', {p['id']: p for p in D2}['A-9']['items'][0]['g'] == {'k': 'box', 'a': 0.8, 'b': 0.5, 'c': 0.6, 'src': 'lib'})

# ── AI difference check: category by category ────────────────────────────────────────────────────
cur = {'label': 'PB7101', 'packages': NEW['packages'], 'unmeasured': NEW['unmeasured']}
ref = {'label': 'PB7001', 'packages': OLD['packages']}
X = pd.explain(cur, ref)
rows = {r['sec']: r for r in X['rows']}
check('headline says how much bigger, in plain words', X['headline'].startswith('PB7101 is ') and 'bigger than PB7001' in X['headline'] and 'packages' in X['headline'], X['headline'])
check('categories in sheet order on both lists', [r['sec'] for r in X['rows']] == sorted(rows, key=ps.order_key) and 'GAS DUCT' in rows and 'CHIMNEY' in rows, list(rows))
check('the split adds up: scope + packing + not measured = difference', abs(X['scope'] + X['packing'] + X['pending'] - X['dCbm']) < 0.02, (X['scope'], X['packing'], X['pending'], X['dCbm']))
check('new scope', rows['DUST COLLECTOR']['kind'] == 'new' and rows['DUST COLLECTOR']['dCbm'] == 96.0 and rows['CHIMNEY']['kind'] == 'new')
check('scope not shipped', rows['GAS DUCT']['kind'] == 'gone' and rows['GAS DUCT']['dCbm'] == -16.0)
check('packed bigger / smaller with the sizes', rows['STEAM DRUM']['kind'] == 'packing' and rows['STEAM DRUM']['dCbm'] > 0 and '6.7 × 1.95 × 2.1 m against 6.7 × 1.8 × 2.1 m' in rows['STEAM DRUM']['parts'][0]['why']
      and rows['2" DIA TUBE']['dCbm'] < 0 and rows['2" DIA TUBE']['parts'][0]['kind'] == 'smaller', (rows['STEAM DRUM']['parts'][0], rows['2" DIA TUBE']['parts'][0]))
check('same packing is called the same', rows['REFRACTORY']['kind'] == 'same' and rows['PIPES']['kind'] == 'same' and rows['PUMPS']['why'] == 'Packed the same.')
check('a package waiting for its size is not "not shipped"', rows['VIBRATING GRATE']['kind'] == 'missing' and rows['VIBRATING GRATE']['parts'][0]['kind'] == 'missing'
      and abs(X['pending'] + vol(7.5, 3.55, 2.7)) < 0.01 and X['missing'][0]['id'] == 'A-3' and abs(X['missing'][0]['expect'] - 71.89) < 0.01, (rows['VIBRATING GRATE'], X['missing']))
check('expected total once it is measured', abs(X['expected'] - (X['cur']['cbm'] + 71.89)) < 0.1, X['expected'])
kinds = [r['kind'] for r in X['reasons']]
check('reasons: the missing size first, told once, biggest first', kinds[0] == 'missing' and kinds.count('missing') == 1 and not any(r['sec'] == 'VIBRATING GRATE' and r['kind'] != 'missing' for r in X['reasons'])
      and X['reasons'][1]['sec'] == 'DUST COLLECTOR', X['reasons'])
check('every number can be traced to its packages', rows['STEAM DRUM']['parts'][0]['cur']['packages'][0]['id'] == 'A-1' and rows['STEAM DRUM']['parts'][0]['ref']['packages'][0]['id'] == 'B-1')
ins = pi.insight(dict(cur, info={}), [dict(ref, info={})], pl.reduction_plan(cur, [ref]))
check('the insight carries the difference check', ins.get('diff', {}).get('headline') == X['headline'])
dc = pi.deep_compare([dict(cur, info={}), dict(ref, info={})])
check('compare: the same lists category by category', [s['sec'] for s in dc['sections']] == sorted({p['sec'] for p in NEW['packages']} | {p['sec'] for p in OLD['packages']}, key=ps.order_key)
      and next(s for s in dc['sections'] if s['sec'] == 'CHIMNEY')['lists']['PB7001'] is None and not next(s for s in dc['sections'] if s['sec'] == 'CHIMNEY')['onAll'], dc['sections'][:3])

# ── the packing record and the chosen standard ───────────────────────────────────────────────────
third = {'label': 'PB6001', 'packages': copy.deepcopy(OLD['packages'])}
for p in third['packages']:
    if p['id'] == 'B-1':
        p.update(L=6.9, W=2.0, H=2.2, cbmEach=vol(6.9, 2.0, 2.2), cbm=vol(6.9, 2.0, 2.2))
C = {c['key']: c for c in pm.components([cur, ref, third])}
check('record: every component on two or more lists, tightest marked', C['STEAM DRUM']['tightest'] == 'PB7001' and len(C['STEAM DRUM']['lists']) == 3 and C['STEAM DRUM']['item'] == 'Steam Drum', C['STEAM DRUM'])
check('record in sheet order', [c['sec'] for c in pm.components([cur, ref, third])] == sorted([c['sec'] for c in C.values()], key=ps.order_key))
C2 = {c['key']: c for c in pm.components([cur, ref, third], {'STEAM DRUM': {'list': 'PB6001'}})}
check('a chosen standard is shown', C2['STEAM DRUM']['standard'] == 'PB6001' and C['STEAM DRUM']['standard'] == '')
plan = pl.reduction_plan(cur, [ref, third])
a0 = next(a for a in plan['actions'] if a['key'] == 'STEAM DRUM')
check('without a standard: measured against the tightest earlier packing', a0['ref']['label'] == 'PB7001' and a0['saving'] > 2 and not a0['pinned'], a0)
plan2 = pl.reduction_plan(cur, [ref, third], {'STEAM DRUM': {'list': 'PB6001'}})
check('with a standard: that list is the reference (and a looser standard asks for nothing)', not any(a['key'] == 'STEAM DRUM' for a in plan2['actions']), plan2['actions'])
M = pm.for_list(cur, [ref, third], {'STEAM DRUM': {'list': 'PB7001'}})
k1 = pl.like_key(pk['A-1'])
check('3D page: how the others packed the same thing', [e['list'] for e in M[k1]['lists']] == ['PB7001', 'PB6001'] and M[k1]['lists'][0]['packages'][0]['dims'] == '6.7 × 1.8 × 2.1' and M[k1]['standard'] == 'PB7001', M.get(k1))

# ── saved decisions (throw-away SQLite) ──────────────────────────────────────────────────────────
import packing_store as st
import packing_api as api
tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, 'v1c5.sqlite')
real_db = st.db
st.db = types.SimpleNamespace(connect=lambda p, timeout=30: sqlite3.connect(dbp))
st._ready = False
try:
    r = st.put('size', 'D:EBARA PUMP', {'k': 'box', 'a': 0.5, 'b': 0.8, 'c': 0.6})
    check('size saved, longest side first', r['value'] == {'k': 'box', 'a': 0.8, 'b': 0.6, 'c': 0.5} and st.get('size', 'D:EBARA PUMP')['value']['a'] == 0.8, r)
    st.put('size', 'D:EBARA PUMP', {'k': 'tube', 'd': 0.2, 'l': 1.0})
    check('saving again replaces', st.get_all('size') == {'D:EBARA PUMP': {'k': 'tube', 'd': 0.2, 'l': 1.0, 'stand': False}}, st.get_all('size'))
    bad = 0
    for v in ({'k': 'box', 'a': 0, 'b': 1, 'c': 1}, {'k': 'tube', 'd': 99, 'l': 1}, {'k': 'cone', 'd': 1}, None, {'k': 'box', 'a': 'x', 'b': 1, 'c': 1}):
        try:
            st.put('size', 'bad', v)
        except st.StoreError:
            bad += 1
    check('impossible sizes are refused', bad == 5, bad)
    st.put('standard', 'STEAM DRUM', {'list': 'PB7001'})
    check('standards read back for the plan', api.pinned() == {'STEAM DRUM': {'list': 'PB7001'}}, api.pinned())
    st.put('plan', st.plan_key('PB7101'), api.clean_plan({'dims': {'0': [6.7, 1.8, 2.1]}, 'nest': [{'g': 6, 'h': 4}], 'moves': [{'from': 5, 'item': 1, 'to': 4, 'qty': 3}], 'ticks': ['ad:air:A-1'], 'note': 'x'}))
    out = api.decorate({'lists': [{'label': 'PB7101', 'packages': copy.deepcopy(NEW['packages']), 'unmeasured': copy.deepcopy(NEW['unmeasured'])}]}, [ref, third], api.pinned())
    x = out['lists'][0]
    check('lists arrive with item sizes, fill, like-keys, methods and the saved plan', x['packages'][0]['items'][0]['g']['k'] == 'tube' and 'fill' in x['packages'][0] and x['packages'][0]['lk']
          and k1 in x['methods'] and x['plan']['dims'] == {'0': [6.7, 1.8, 2.1]} and x['plan']['nest'] == [{'g': 6, 'h': 4}] and out['savedSizes'] == 1, (x['plan'], out['savedSizes']))
    check('saved size reaches the item', next(p for p in x['packages'] if p['id'] == 'A-9')['items'][0]['g']['src'] in ('lib', 'est'))
    st.delete('plan', st.plan_key('PB7101'))
    check('a cleared plan is gone', st.get('plan', 'PB7101') is None)
finally:
    st.db = real_db
    st._ready = False
cp = api.clean_plan({'dims': {'0': [6.7, 1.8, 2.1], 'x': [1, 2, 3], '2': [0, 1, 1], '3': [1, 2]}, 'nest': [{'g': 1, 'h': 1}, {'g': 2, 'h': 3}, {'g': 'a', 'h': 2}],
                     'moves': [{'from': 1, 'item': 0, 'to': 1}, {'from': 1, 'item': 0, 'to': 2, 'qty': -5}, {'from': 1, 'item': 0, 'to': 2}],
                     'added': [{'to': 1, 'desc': 'X' * 500, 'qty': 2, 'g': {'k': 'box', 'a': 1, 'b': 1, 'c': 1}}, {'to': 1, 'desc': '', 'qty': 1}], 'ticks': ['a'] * 900, 'note': 'n' * 9000, 'evil': '<script>'})
check('a plan is bounded, plain data', set(cp) <= {'v', 'moves', 'nest', 'dims', 'removed', 'ticks', 'added', 'note', 'totals'} and cp['dims'] == {'0': [6.7, 1.8, 2.1]} and cp['nest'] == [{'g': 2, 'h': 3}]
      and len(cp['note']) <= 2000 and len(cp['ticks']) <= 400 and all(m['from'] != m['to'] for m in cp['moves']) and len(cp['added'][0]['desc']) <= 120, cp)
check('no plan stays no plan', api.clean_plan(None) is None)

# ── a packing list saved as PDF ──────────────────────────────────────────────────────────────────
import packing_pdf as pp
check('letters spread across a cell are one word', [w['t'] for w in pp._unspace([{'x0': 10 + 3 * i, 'x1': 12 + 3 * i, 'y0': 0, 'y1': 5, 't': c} for i, c in enumerate('TOTAL')])] == ['TOTAL']
      and [w['t'] for w in pp._unspace([{'x0': 10 + 26 * i, 'x1': 13 + 26 * i, 'y0': 0, 'y1': 5, 't': c} for i, c in enumerate('LWH')])] == ['L', 'W', 'H'])
ln = {'w': [{'x0': 100, 'x1': 118, 'y0': 0, 'y1': 6, 't': 'STEEL'}, {'x0': 120, 'x1': 150, 'y0': 0, 'y1': 6, 't': 'STRUCTURE'}, {'x0': 152, 'x1': 170, 'y0': 0, 'y1': 6, 't': 'FOOTI'},
            {'x0': 181, 'x1': 184, 'y0': 0, 'y1': 6, 't': '1'}, {'x0': 207, 'x1': 217, 'y0': 0, 'y1': 6, 't': 'SET'}]}
check('a long description running out of its column stays one cell', pp._cells(ln, [(100, 140), (176, 189), (202, 222)]) == ['STEEL STRUCTURE FOOTI', '1', 'SET'], pp._cells(ln, [(100, 140), (176, 189), (202, 222)]))
check('a heading centred over a narrow number column goes to that column', pp._cells({'w': [{'x0': 540, 'x1': 557, 'y0': 0, 'y1': 6, 't': 'TOTAL'}, {'x0': 560, 'x1': 572, 'y0': 0, 'y1': 6, 't': '(M³)'}]},
                                                                                     [(518.5, 530), (550, 562)]) == [None, 'TOTAL (M³)'])
check('row height is the spacing that occurs most often', abs(pp._pitch([[{'c': 100 + 7.3 * i} for i in range(40)] + [{'c': 400.0}, {'c': 403.65}]]) - 7.3) < 0.05)
check('PDF branch in the reader, PDF accepted by the page', "packing_pdf.sheets(blob, name)" in read('backend/packing_list.py') and '.pdf' in read('web/packing_page.js') and 'accept=".xls,.xlsx,.xlsm,.pdf' in read('web/packing_page.js'))
try:
    from reportlab.pdfgen import canvas
    try:
        import pymupdf as _fitz
    except ImportError:
        import fitz as _fitz
    HAVE_PDF = True
except Exception as exc:                                   # the reader itself is tested above; the round trip needs both libraries
    HAVE_PDF = False
    print('NOTE: PDF round trip skipped (' + str(exc)[:60] + ')')

COLS = [(30, 'l'), (88, 'c'), (100, 'l'), (150, 'l'), (372, 'c'), (396, 'c'), (432, 'c'), (468, 'c'), (498, 'c'), (528, 'c'), (566, 'c')]


def fmt(j, v):
    if v is None:
        return ''
    if j == 6 and isinstance(v, (int, float)):
        return f'{v:,.0f}'
    if j in (7, 8, 9, 10) and isinstance(v, (int, float)):
        return f'{v:.2f}'
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def pdf(serial, rows, total=True, per_page=14, wrap=None, wrong_total=None, drop_volume=False):
    """The same rows as book(), drawn the way a spreadsheet prints: two header lines repeated on every page, a wrapped
    description two lines high, the total row under the shipping mark."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(612, 842))

    def cell(j, text, y):
        if not text or (drop_volume and j == 10):
            return
        x, al = COLS[j]
        (c.drawString if al == 'l' else c.drawCentredString)(x, y, text)

    def header(first):
        c.setFont('Helvetica', 6)
        y = 800
        c.drawString(250, y, 'BOILERTEST SDN. BHD')
        c.drawString(270, y - 12, 'PACKING LIST')
        c.drawString(30, y - 26, 'END USER: TEST MILL SDN BHD')
        c.drawString(360, y - 26, 'SERIAL NO.: ' + serial)
        c.drawString(360, y - 34, 'CAPACITY: 3535SAT VG')
        c.drawString(30, y - 41, 'NO. OF')
        cell(10, 'TOTAL', y - 41)
        for j, t in enumerate(['', 'NO', 'ITEMS CODE', 'DESCRIPTION', '', '', 'WEIGHT', 'L', 'W', 'H', '']):
            cell(j, t, y - 46)
        c.drawString(30, y - 51, 'PACKAGES')
        cell(4, 'QTY', y - 51)
        cell(5, 'UOM', y - 51)
        cell(10, 'VOLUME', y - 51)
        cell(6, '(KGS)', y - 56)
        cell(8, '(M)', y - 56)
        return y - 66

    body = [list(r) for r in rows]
    if total:
        kg, cbm = totals(rows)
        body += [[], [None, None, None, 'SHIPPING MARK'], [None, None, None, None, None, None, kg, None, None, None, wrong_total if wrong_total else cbm]]
    y = header(True)
    n = 0
    for r in body:
        if n == per_page:
            c.drawCentredString(306, 30, 'Page 1 of 2')
            c.showPage()
            y = header(False)
            n = 0
        r = r + [None] * 12
        if wrap and r[3] == wrap[0]:
            cell(3, wrap[1], y + 1.8)                     # the description is two lines high …
            cell(3, wrap[2], y - 5.2)
            for j in (0, 1, 2, 4, 5, 6, 7, 8, 9, 10):     # … and the other cells sit half-way between them
                cell(j, fmt(j, r[j]), y - 1.7)
            y -= 17
            n += 2
            continue
        for j in range(11):
            cell(j, fmt(j, r[j]), y)
        y -= 10
        n += 1
    c.drawCentredString(306, 30, 'Page 2 of 2')
    c.showPage()
    c.save()
    return buf.getvalue()


if HAVE_PDF:
    wrap = ('BASE PLATE,MANHOLE COVER & CLAMPING DOG', 'BASE PLATE,MANHOLE COVER &', 'CLAMPING DOG')
    R = pl.read_file(pdf('PB7101', rows_new(), wrap=wrap), 'new.pdf')
    check('PDF: one table although the header is printed on both pages', len(R['sheets']) == 1, [s['sheet'] for s in R['sheets']])
    Z = R['sheets'][0]
    same = [(p['id'], p['n'], p['L'], p['W'], p['H'], p['kgEach'], [(i['desc'], i['qty'], i['uom']) for i in p['items']]) for p in Z['packages']] == \
           [(p['id'], p['n'], p['L'], p['W'], p['H'], p['kgEach'], [(i['desc'], i['qty'], i['uom']) for i in p['items']]) for p in NEW['packages']]
    check('PDF: the same packages, sizes, weights and items as the workbook', same, [(p['id'], p['n'], p['L'], p['W'], p['H'], [(i['desc'], i['qty']) for i in p['items']]) for p in Z['packages']])
    check('PDF: total and package count', Z['totals']['packages'] == 9 and abs(Z['totals']['cbm'] - NEW['totals']['cbm']) < 1e-3, Z['totals'])
    check('PDF: a description wrapped over two lines is one item', Z['packages'][0]['items'][1]['desc'] == wrap[0], Z['packages'][0]['items'])
    check('PDF: headings, ranges and the package without a size', {p['id']: p['secRaw'] for p in Z['packages']}['A-2'] == '2" DIA TUBE NO. BMWT 7101'
          and [u['id'] for u in Z['unmeasured']] == ['A-3'] and {p['id']: p['ptype'] for p in Z['packages']}['A-7'] == 'CASE', Z['unmeasured'])
    check('PDF: header facts', Z['info'].get('serial') == 'PB7101' and Z['info'].get('model') == '35T 35BAR SAT VG' and Z['info'].get('endUser') == 'TEST MILL SDN BHD', Z['info'])
    check('PDF: accepted because it adds up to its own total row', Z['info']['pdf'] == {'verified': True, 'how': 'total', 'packages': 9, 'cbm': Z['grand']['cbm']}, Z['info'].get('pdf'))
    check('PDF: no page footer or repeated header among the rows', not any('Page' in (i['desc'] + i['more']) or 'DESCRIPTION' in i['desc'] for p in Z['packages'] for i in p['items']))
    A = pl.analyze([('new.pdf', pdf('PB7101', rows_new(), wrap=wrap)), ('old.xlsx', book('PB7001', rows_old()))])
    note = A['lists'][0]['info']['pdf']['note']
    check('PDF: the page is told how it was checked', A['lists'][0]['label'] == 'PB7101' and note.startswith('Read from PDF and checked: 9 packages add up to the total printed on it') and not A['errors'], note)
    check('PDF list is explained like any other', A['insight']['PB7101']['diff']['ref']['label'] == 'PB7001')
    for name, kw, word in (('a total that does not match', {'wrong_total': 250.0}, 'add up to'), ('nothing to check against', {'total': False, 'drop_volume': True}, 'could not be checked')):
        try:
            pl.read_file(pdf('PB7101', rows_new(), **kw), 'x.pdf')
            check('PDF refused: ' + name, False, 'accepted')
        except ValueError as exc:
            check('PDF refused: ' + name, word in str(exc) and 'Excel' in str(exc), str(exc))
    V = pl.read_file(pdf('PB7101', rows_new(), total=False), 'x.pdf')['sheets'][0]
    check('PDF without a total row: accepted only because every volume equals L × W × H', V['info']['pdf']['how'] == 'rows' and V['totals']['packages'] == 9, V['info'].get('pdf'))
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.rect(50, 50, 400, 600)
    c.showPage()
    c.save()
    for name, blob, word in (('a scan (no text)', buf.getvalue(), 'scan'),):
        try:
            pl.read_file(blob, 'scan.pdf')
            check('PDF refused: ' + name, False, 'accepted')
        except ValueError as exc:
            check('PDF refused: ' + name, word in str(exc), str(exc))
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for i in range(60):
        c.drawString(50, 800 - i * 12, f'Line {i} of a letter about something else, not a packing list at all.')
    c.showPage()
    c.save()
    try:
        pl.read_file(buf.getvalue(), 'letter.pdf')
        check('PDF refused: no table', False, 'accepted')
    except ValueError as exc:
        check('PDF refused: no table', 'No packing list table' in str(exc), str(exc))

# ── the pages ────────────────────────────────────────────────────────────────────────────────────
page, board, view, css = read('web/packing_page.js'), read('web/packing_board.js'), read('web/packing_view.js'), read('web/packing_page.css')
check('3D packing is a page of the packing list', "'pack'" in page and 'data-tab="pack"' in page and 'BMPackBoard' in page and 'board().sync(host' in page)
check('the 3D files load before the page', all(f in view for f in ("'packing_fit.js'", "'packing_3d.js'", "'packing_board.js'", "'packing_page.js'")) and 's.async=false' in view
      and view.index("'packing_fit.js'") < view.index("'packing_page.js'"))
sp = read('web/quotation_packing_list.html')
check('the stand-alone page loads them too', all(f in sp for f in ('bm3d.js', 'packing_fit.js', 'packing_3d.js', 'packing_board.js', 'packing_page.js')) and sp.index('packing_board.js') < sp.index('packing_page.js'))
check('AI difference check on the Analysis page, benchmark select in it', 'AI difference check' in page and 'id="pkRef"' in page and page.count('id="pkRef"') == 1 and 'data-dxf' in page)
A2 = pi._align({'now': {'cbm': X['cur']['cbm']}, 'refTotals': {'cbm': X['ref']['cbm']}}, X)
check('For management uses the same split as the difference check', abs(A2['added']['cbm'] - A2['removed']['cbm'] - X['scope']) < 0.15 and abs(A2['likeForLike']['diff'] - X['packing']) < 0.15
      and abs(A2['pending']['cbm'] + X['pending']) < 0.06 and A2['pending']['ids'] == ['A-3'], (A2['added'], A2['removed'], A2['pending'], A2['likeForLike']))
F0 = next((f for f in ins['findings'] if f.get('kind') == 'summary'), {'detail': ''})
check('AI review says the same split', 'not measured yet' in F0['detail'] and f"{X['packing']:+,.0f} m³" in F0['detail'] and f"{X['scope']:+,.0f} m³" in F0['detail'], F0)
check('categories also on Compare and the record on Standards', 'Where the volume sits on each shipment' in page and 'How each component was packed' in page and 'data-pin=' in page and "api('/standard'" in page)
check('a package number opens the package in 3D', 'data-pack3d' in page and 'open3d' in page and 'focus(' in board)
check('the board: plan, drag, undo, save, export', all(s in board for s in ('ondragstart', 'tryNest', 'moveLine', "data-b=\"undo\"", "api('/plan'", "api('/size'", 'exportCsv', 'nestPlan')))
check('the board never calls a package with unknown items empty', 'room unknown' in board and "(r.room||[])[0]" in board)
check('AI suggestions are one short line each', 'Pack like before' in board and 'Use the room' in board and 'Ask the packer' in board and 'No size yet' in board)
check('3D styles for both themes', '.pkb-grid' in css and '.pk3-lab' in css and 'html[data-theme="dark"] .pkb-3d' in css and '.pk-dxtiles' in css)
srv = read('server.py')
check('server: decisions are saved through three small routes', all(r in srv for r in ("packing-list/standard", "packing-list/size", "packing-list/plan", "packing-list/methods")) and 'packing_api.decorate(' in srv)
tip = read('web/bm_v139_future.js')
check('the menu button label sits under the button, never over the logo', "el.id==='bmMenuToggle'" in tip and ':focus-visible' in tip)
readme = read('../docs/CHANGELOG_zh.txt')
check('README explains round 5', '3D' in readme and 'PDF' in readme and ('1C5' in readme or 'V1C·5' in readme))
tok = set(re.findall(r'packing_(?:page|fit|3d|board)\.(?:js|css)\?v=([0-9A-Za-z]+)', sp))
check('one cache token for the packing files', len(tok) == 1 and ("const V='" + next(iter(tok)) + "'") in view, (tok, re.findall(r"const V='[^']+'", view)))

print(f'V1C5 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
