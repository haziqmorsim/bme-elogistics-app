"""V1C·8 (round 8): what must stay true.

  · READING CHECK — every sheet is counted twice (the reader, and a second walk row by row) and the two counts are laid
    side by side: rows with a weight and a size that did not become a package, item lines that were lost, package
    numbers that are missing, sums that do not add up. A typing slip on the sheet is named with its cell.
  · a line with "-" as quantity and unit continues the item above; "1/1" beside "(SHORT/ LONG)" is two pieces.
  · paint and chemicals are two categories; a list saved under the old joint name is sorted anew.
  · the lists are called by their names — never "this list".
  · a mixed case named after another of its item lines is the SAME case; goods that travel inside another package on
    one list are not "not shipped" on it; the quantity of a component counts its own goods only.
  · a saved list can be corrected by hand (name, customer, serial no., date, boiler model); its plan and the standards
    that point at it follow a new name.
  · the Analysis page is a summary plus titled, numbered parts: reading check, product comparison (horizontal bars),
    AI optimiser, category comparison, supplier comparison, container fit, all packages.
  · the quotation dashboard compares the suppliers fee by fee with horizontal bars.

Synthetic data only — no customer or supplier document is used here.
"""
import copy
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import openpyxl                      # noqa: E402

import packing_diff as pd            # noqa: E402
import packing_history as ph         # noqa: E402
import packing_list as pl            # noqa: E402
import packing_sections as ps        # noqa: E402
import packing_store as pst          # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, info)


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


def pkg(pid, desc, L, W, H, kg, items=None, n=1, sec='', ptype='CASE', pickup='YARD A'):
    return {'id': pid, 'n': n, 'desc': desc, 'cat': 'Other', 'key': pl.item_key(desc), 'kgEach': kg / n, 'kg': kg, 'L': L, 'W': W, 'H': H, 'cbmEach': L * W * H,
            'cbm': L * W * H * n, 'sheet': 'PACKING LIST', 'items': [{'desc': d, 'qty': q, 'uom': u} for d, q, u in (items or [])], 'pickup': pickup,
            'sec': sec or ps.section_of(desc), 'secRaw': '', 'ptype': ptype}


HEAD = ['NO. OF PACKAGES', 'NO', 'ITEMS CODE', 'DESCRIPTIONS', 'QTY', 'UOM', 'GROSS WEIGHT (KG)', 'L', 'W', 'H', 'TOTAL (M3)', 'PICK-UP POINT', 'TOTAL WEIGHT']


def book(rows, title='PB8100'):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title
    for row in [['PACKING LIST'], ['SERIAL NO : ' + title], ['CAPACITY : 35 MTON'], HEAD] + rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def vol(l, w, h, n=1):
    return round(l * w * h * n, 3)


# ── 1. the reading check on a sheet that is right ────────────────────────────────────────────────────────
good = [
    ['S-1', 1, 'X', 'STEAM DRUM', 1, 'UNIT', 11000, 6.7, 1.9, 2.1, vol(6.7, 1.9, 2.1), 'YARD A', 11000],
    [None, 2, None, 'DRUM INTERNALS', 1, 'SET'],
    ['S-2', 1, 'X', 'AUTOBLOWDOWN VALVE - 1/2"', 1, 'PCS', 300, 1.0, 0.8, 0.6, vol(1.0, 0.8, 0.6), 'YARD A', 300],
    [None, '-', None, '3PC BODY C/W ACTUATOR C/W 5/2WAY', '-', '-'],
    [None, '-', None, 'SOLENOID VALVE', '-', '-'],
    [None, 2, None, 'PIPE DRAFT S.S SCH40 1/2"(SHORT/ LONG)', '1/1', 'PCS'],
    [None, 3, None, 'NEEDLE VALVE SS 1/4"', '4', 'PCS'],
    ['S-3 TO', 1, 'X', 'COMMON RED BRICKS', 1950, 'PCS', 1940, 1.18, 1.16, 1.51, vol(1.18, 1.16, 1.51, 3), 'YARD B', 5820],
    ['S-5', None, None, '(650PCS/CASE)', None, 'X', 3],
    ['(3 CASES)'],
    [None, None, None, None, None, None, 11000 + 300 + 5820, None, None, None, round(vol(6.7, 1.9, 2.1) + vol(1.0, 0.8, 0.6) + vol(1.18, 1.16, 1.51, 3), 3), None, 17120],
]
G = pl.analyze([('PB8100.xlsx', book(good))])['lists'][0]
R = G['reading'][0]
ck = {c['key']: c for c in R['checks']}
check('a list carries its reading check, sheet by sheet', len(G['reading']) == 1 and R['sheet'] == 'PB8100' and R['source'] == 'excel')
check('rows, packages and item lines are counted', R['lines'] == 3 and R['packages'] == 5 and R['rows'] == 10 and R['unmeasured'] == 0, R)
check('every check passes on a sheet that is right', R['readOk'] and R['sheetOk'] and all(c['ok'] for c in R['checks']), [c for c in R['checks'] if not c['ok']])
check('the checks say what was counted', set(ck) >= {'rows', 'items', 'numbers', 'arith', 'volume', 'weight'} and '3 rows → 5 packages' in ck['rows']['text']
      and 'S-1 … S-5' in ck['numbers']['text'] and 'none missing' in ck['numbers']['text'], {k: c['text'] for k, c in ck.items()})
valve = next(p for p in G['packages'] if p['id'] == 'S-2')
check('a line with "-" as quantity and unit continues the item above', [i['desc'] for i in valve['items']][0] == 'AUTOBLOWDOWN VALVE - 1/2"' and len(valve['items']) == 3
      and 'SOLENOID VALVE' in valve['items'][0]['more'] and '3PC BODY' in valve['items'][0]['more'], valve['items'])
check('"1/1" beside "(SHORT/ LONG)" is one of each', valve['items'][1]['qty'] == 2 and valve['items'][2]['qty'] == 4, valve['items'][1:])
check('the item count agrees with the rows that carry a quantity', R['qtyRows'] == R['items'] == 6 and R['continued'] == 2 and R['noQtyCount'] == 0 and ck['items']['ok']
      and '2 more lines' in ck['items']['note'], (R['qtyRows'], R['items'], R['continued'], ck['items']))
check('the columns that were found are named', R['columns'][:3] == ['description', 'quantity', 'weight'] and 'pick-up point' in R['columns'] and R['absent'] == [], (R['columns'], R['absent']))
check('_qty_cell: only with a pair named in brackets', pl._qty_cell('1/1', 'PIPE (SHORT/ LONG)') == 2 and pl._qty_cell('1/2', 'PIPE 1/2 INCH') is None and pl._qty_cell('7', 'x') == 7)

# ── 2. …and on a sheet that is not ───────────────────────────────────────────────────────────────────────
bad = copy.deepcopy(good)
bad[7][12] = 1940                                   # the TOTAL WEIGHT cell of the three cases carries one case only
bad[10][6] = bad[10][12] = 11000 + 300 + 1940       # …and the grand total was added up from it
bad.insert(7, ['S-7', 1, 'X', 'VG STRUCTURE / VIBRATING GRATE'])      # a package with no weight and no size (and S-6 is not on the sheet)
bad.insert(8, [None, 1, None, 'MOTOR 5.5HP', 1, 'UNIT'])
B = pl.analyze([('PB8200.xlsx', book(bad, 'PB8200'))])['lists'][0]
RB = B['reading'][0]
cb = {c['key']: c for c in RB['checks']}
iss = {i['kind']: i for i in B['issues']}
check('reading is still complete, the sheet does not agree with itself', RB['readOk'] is True and RB['sheetOk'] is False and cb['rows']['ok'] and cb['items']['ok'] and not cb['weight']['ok'], cb)
check('the wrong weight total is traced to the wrong cell — a typing slip, not a reading problem', 'typing slip' in cb['weight']['note'] and 'S-3 TO S-5' in cb['weight']['note'], cb['weight'])
check('the cell is named, with what to type', iss['weight']['cell'] == 'M14' and iss['weight']['fix'] == '5,820' and 'Counted here: 5,820 kg' in iss['weight']['text'], iss['weight'])
check('the total row is named by its cell too, and marked as explained', iss['total']['cell'] == 'G' + str(iss['total']['row']) and iss['total']['explained'] is True, iss['total'])
check('a missing package number is told', not cb['numbers']['ok'] and 'S-6' in cb['numbers']['note'], cb['numbers'])
check('the package without a size is listed, not counted', RB['unmeasured'] == 1 and [u['id'] for u in B['unmeasured']] == ['S-7'] and B['unmeasured'][0]['items'][0]['desc'] == 'MOTOR 5.5HP'
      and abs(B['totals']['kg'] - 17120) < 1, (RB['unmeasured'], B['unmeasured'], B['totals']))
# a row with a weight and a size far from any package number: never silently dropped
lost = copy.deepcopy(good)
lost.insert(10, [None, None, None, None])
lost.insert(11, [None, None, None, None])
lost.insert(12, [None, None, None, None])
lost.insert(13, [None, None, None, 'LOOSE CRATE WITHOUT A NUMBER', 1, 'PCS', 500, 1.0, 1.0, 1.0, 1.0, 'YARD A', 500])
RL = pl.analyze([('PB8300.xlsx', book(lost, 'PB8300'))])['lists'][0]['reading'][0]
cl = {c['key']: c for c in RL['checks']}
check('a row with weight and size that is not a package fails the reading check and is listed', RL['readOk'] is False and not cl['rows']['ok'] and len(RL['skipped']) == 1
      and 'LOOSE CRATE' in RL['skipped'][0]['text'] and str(RL['skipped'][0]['row']) in cl['rows']['note'], (cl['rows'], RL['skipped']))
check('column letters', [pl._col(i) for i in (0, 12, 25, 26, 27, 701, 702)] == ['A', 'M', 'Z', 'AA', 'AB', 'ZZ', 'AAA'])
kept = ph.clean_list(dict(B, reading=[{'rows': RB['rows'], 'items': RB['items'], 'packages': RB['packages'], 'readOk': RB['readOk'], 'sheetOk': RB['sheetOk'], 'source': RB['source']}]))
check('a saved list keeps how completely it was read', kept['info']['reading'] == {'rows': RB['rows'], 'items': RB['items'], 'packages': RB['packages'], 'readOk': True, 'sheetOk': False, 'source': 'excel'}
      and ph.clean_list(kept)['info']['reading'] == kept['info']['reading'], kept['info'].get('reading'))

# a heading far down the sheet (a logo and an address block above it), and a description that looks like a column name
wb = openpyxl.Workbook()
ws = wb.active
ws.title = 'FAR'
for row in [['BOILERMECH SDN BHD']] + [[None]] * 20 + [['PACKING LIST'], ['END USER : TEST MILL SDN BHD'], ['SERIAL NO : PB9000'], ['CAPACITY : 45 MTON'], [None], HEAD,
            ['S-1', 1, 'X', 'VOLUME DAMPER', 1, 'UNIT', 300, 1.0, 0.8, 0.6, 0.48, 'YARD A', 300], ['S-2', 1, 'X', 'STEAM DRUM PB1234', 1, 'UNIT', 11000, 6.7, 1.9, 2.1, vol(6.7, 1.9, 2.1), 'YARD A', 11000]]:
    ws.append(row)
buf = io.BytesIO()
wb.save(buf)
far = pl.analyze([('far.xlsx', buf.getvalue())])['lists'][0]
check('the table heading is found 27 rows down, with what stands above it', far['label'] == 'PB9000' and far['info'].get('endUser') == 'TEST MILL SDN BHD' and far['info'].get('model') == '45T'
      and far['totals']['packages'] == 2 and far['reading'][0]['readOk'], (far['label'], far['info']))
check('"VOLUME DAMPER" is a description, not the volume column', [p['desc'] for p in far['packages']] == ['VOLUME DAMPER', 'STEAM DRUM PB1234'] and abs(far['totals']['cbm'] - 0.48 - vol(6.7, 1.9, 2.1)) < 0.01)
wb = openpyxl.Workbook()
wb.active.append(['PACKING LIST'])
wb.active.append(['ITEM', 'WT', 'SIZE'])
wb.active.append(['S-1', 300, '1x1x1'])
buf = io.BytesIO()
wb.save(buf)
try:
    pl.analyze([('nohead.xlsx', buf.getvalue())])
    msg = ''
except ValueError as exc:
    msg = str(exc)
check('a sheet without the column names says which names it needs', 'no table heading found in its first 40 rows' in msg and 'DESCRIPTION' in msg and 'L / W / H' in msg, msg)
try:
    pl.analyze([('noid.xlsx', book([['1', 1, 'X', 'THING', 1, 'UNIT', 300, 1, 1, 1, 1, 'Y', 300]]))])
    msg = ''
except ValueError as exc:
    msg = str(exc)
check('a sheet without package numbers says how they must look', 'no package numbers were found under it' in msg and 'G-1' in msg, msg)

# ── 3. paint and chemicals are two categories ────────────────────────────────────────────────────────────
check('paint is PAINT, chemicals are CHEMICALS', ps.section_of('PAINT PARATHEM HR 600') == 'PAINT' and ps.section_of('THINNER 5L') == 'PAINT'
      and ps.section_of('CHEMICAL TEK R-1301 @ 25KG/PAIL') == 'CHEMICALS' and 'PAINT & CHEMICALS' not in ps.ORDER and ps.ORDER.index('PAINT') + 1 == ps.ORDER.index('CHEMICALS'))
oldrows = [dict(pkg('T-1', 'PAINT PARATHEM HR 600', 1, 1, 1, 300), sec='PAINT & CHEMICALS'), dict(pkg('T-2', 'CHEMICAL TEK R-1301 @ 25KG/PAIL', 1, 1, 1, 300), sec='PAINT & CHEMICALS')]
check('a list saved under the joint name is sorted anew when it is read', [s['sec'] for s in ps.sections(copy.deepcopy(oldrows))] == ['PAINT', 'CHEMICALS']
      and [p['sec'] for p in ph.upgrade(copy.deepcopy(oldrows))] == ['', ''] and ps.section_of('x', override='PAINT & CHEMICALS') != 'PAINT & CHEMICALS')

# ── 4. the same goods, found although the packages are named differently ─────────────────────────────────
mixed_a = [('WATER COLUMN MS', 2, 'PCS'), ('BAFFLE PLATE B1A MS', 2, 'PCS'), ('BAFFLE PLATE B1B MS', 25, 'PCS'), ('CONDENSATE CHAMBER MS', 2, 'PCS'), ('AIR HEADER MS', 1, 'PCS')]
mixed_b = [('IS TUBE SUPPORT SS 304 FLAT BAR', 21, 'PCS'), ('BAFFLE PLATE B1A MS', 2, 'PCS'), ('BAFFLE PLATE B1B MS', 25, 'PCS'), ('CONDENSATE CHAMBER MS', 2, 'PCS'), ('WATER COLUMN MS', 2, 'PCS')]
cur = {'label': 'PB90 · 1st shipment', 'info': {}, 'packages': [
    pkg('G-1', 'STEAM DRUM C/W INTERNALS', 6.7, 1.9, 2.1, 11000, [('STEAM DRUM', 1, 'UNIT')], sec='STEAM DRUM', ptype='PACKAGE'),
    pkg('G-2', 'WATER COLUMN MS', 2.8, 1.5, 0.9, 2800, mixed_a, sec='VALVES & MOUNTINGS'),
    pkg('G-3', 'MS CHIMNEY C/W', 9.0, 2.2, 2.2, 6000, [('MS CHIMNEY C/W', 1, 'UNIT'), ('CHEMICAL TEK R-1301 @ 25KG/PAIL', 50, 'KG'), ('CHEMICAL TEK C-1110 @ 20KG/PAIL', 80, 'KG'),
                                                 ('BOLT & NUT M16 X 65', 400, 'SETS')], sec='CHIMNEY', ptype='PACKAGE'),
    pkg('G-4', 'COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 1.2, 1.15, 1.5, 1800, [('COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 256, 'PCS')], sec='REFRACTORY')]}
ref = {'label': 'BMWT 0080', 'info': {}, 'packages': [
    pkg('T-1', 'STEAM DRUM C/W INTERNALS', 6.7, 1.9, 2.1, 11000, [('STEAM DRUM', 1, 'UNIT')], sec='STEAM DRUM', ptype='PACKAGE'),
    pkg('T-2', 'IS TUBE SUPPORT SS 304 FLAT BAR', 2.8, 1.55, 0.92, 3000, mixed_b, sec='VALVES & MOUNTINGS'),
    pkg('T-3', 'MS CHIMNEY C/W', 9.0, 2.2, 2.2, 5800, [('MS CHIMNEY C/W', 1, 'UNIT')], sec='CHIMNEY', ptype='PACKAGE'),
    pkg('T-4', 'CHEMICAL TEK R-1301 @ 25KG/PAIL', 1.2, 1.1, 1.05, 400, [('CHEMICAL TEK R-1301 @ 25KG/PAIL', 50, 'KG'), ('CHEMICAL TEK C-1110 @ 20KG/PAIL', 80, 'KG')], sec='CHEMICALS'),
    pkg('T-5', 'COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 1.2, 1.15, 1.5, 2100, [('COMMON RED BRICK (650PCS/CRATE)', 300, 'PCS')], sec='REFRACTORY')]}
D = pd.explain(copy.deepcopy(cur), copy.deepcopy(ref))
rows = {r['sec']: r for r in D['rows']}
parts = {p['label']: p for r in D['rows'] for p in r['parts']}
vm = rows['VALVES & MOUNTINGS']['parts']
check('a mixed case named after another of its lines is the same case', len(vm) == 1 and vm[0]['ref'] and vm[0]['cur'] and vm[0]['kind'] not in ('new', 'gone')
      and vm[0]['cur']['packages'][0]['id'] == 'G-2' and vm[0]['ref']['packages'][0]['id'] == 'T-2', [(p['label'], p['kind']) for p in vm])
chem = rows['CHEMICALS']['parts'][0]
check('goods that travel inside another package are not "not shipped"', chem['kind'] == 'inside' and chem['inside']['pkg'] == 'G-3' and chem['inside']['list'] == 'PB90 · 1st shipment'
      and 'inside G-3' in chem['why'] and chem['amount'] == 0 and abs(chem['pack'] - chem['dCbm']) < 1e-9, chem)
check('…the category is a packing matter, not scope', rows['CHEMICALS']['kind'] == 'packing' and abs(rows['CHEMICALS']['scope']) < 1e-9 and abs(rows['CHEMICALS']['packing'] - chem['dCbm']) < 0.01
      and 'inside G-3' in rows['CHEMICALS']['why'], rows['CHEMICALS'])
check('the split still adds up exactly', abs(D['scope'] + D['packing'] + D['pending'] - D['dCbm']) < 0.02, (D['scope'], D['packing'], D['pending'], D['dCbm']))
Dr = pd.explain(copy.deepcopy(ref), copy.deepcopy(cur))
chem_r = next(p for r in Dr['rows'] for p in r['parts'] if 'CHEMICAL' in p['label'])
check('seen from the other list: a package of its own', chem_r['kind'] == 'own' and chem_r['inside']['pkg'] == 'G-3' and 'a package of its own on BMWT 0080' in chem_r['why'] and chem_r['pack'] > 0, chem_r)
check('a big thing is never "inside" a small case that lists some of its guests', pd._host({'cbm': 43.56, 'lines': pd._lines(cur['packages'][2])}, pd._item_index(ref['packages'])) is None)
chim = parts['CHIMNEY']
check('the quantity of a component counts its own goods, not what is packed with it', chim['qty'] == {'uom': 'UNITS', 'ref': 1.0, 'cur': 1.0, 'd': 0.0}
      and chim['cur']['units'] == [{'uom': 'UNITS', 'qty': 1.0}], (chim['qty'], chim['cur']['units']))
brick = next(p for k, p in parts.items() if 'BRICK' in k.upper())
check('300 before, 256 now', brick['qty'] == {'uom': 'PCS', 'ref': 300.0, 'cur': 256.0, 'd': -44.0}, brick['qty'])
texts = json.dumps(D) + json.dumps(Dr)
check('the lists are called by their names — never "this list"', 'this list' not in texts.lower() and 'PB90 · 1st shipment' in D['headline'], [m for m in re.findall(r'.{30}this list.{20}', texts, re.I)][:3])
check('SK 34 and SK34 are one name', pd._loose_name('SK 34 REFRACTORY TILE (99PCS/CRATE)') == pd._loose_name('SK34 REFRACTORY TILES (SIZE: 400MM X 300MM X 75MM)'))
bare_ref = {'label': 'OLD', 'info': {}, 'packages': [dict(p, items=[]) for p in copy.deepcopy(ref['packages'])]}
Db = pd.explain(copy.deepcopy(cur), bare_ref)
check('without item lines nothing is called "inside"', Db['rowsOnly'] is True and not [p for r in Db['rows'] for p in r['parts'] if p['kind'] in ('inside', 'own')])

# ── 5. a saved list is corrected by hand ─────────────────────────────────────────────────────────────────
tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, 'v1c8.sqlite')
real = (ph.db, pst.db)
ph.db = pst.db = types.SimpleNamespace(connect=lambda p, timeout=30: sqlite3.connect(dbp))
ph._ready = pst._ready = False
try:
    a = ph.save({'label': 'BMWT 0080', 'file': 'a.xlsx', 'info': {'capacity': '35 MTON', 'endUser': 'MILL A', 'serial': 'BMWT 0080'}, 'packages': copy.deepcopy(ref['packages'])})
    b = ph.save({'label': 'PB90 · 1st shipment', 'file': 'b.xlsx', 'info': {'capacity': '35 MTON'}, 'packages': copy.deepcopy(cur['packages'])})
    pst.put('plan', pst.plan_key('BMWT 0080'), {'moves': [], 'note': 'kept'})
    pst.put('standard', 'STEAM DRUM', {'list': 'BMWT 0080'})
    pst.put('standard', 'RED BRICK', {'list': 'PB90 · 1st shipment'})
    r = ph.edit(a['id'], {'label': 'BMWT 0080 · Sabah', 'endUser': 'MILL B', 'serial': '', 'date': '14/02/2025', 'capacity': '4535SAT VG'})
    lib = {h['label']: h for h in ph.list_saved(with_packages=True)}
    e = lib.get('BMWT 0080 · Sabah')
    check('name, customer, date and model change; an empty field is cleared', r['changed'] and r['was'] == 'BMWT 0080' and e is not None and 'BMWT 0080' not in lib and e['info']['endUser'] == 'MILL B'
          and 'serial' not in e['info'] and e['info']['date'] == '14/02/2025' and e['model'] == pl.model_key('4535SAT VG') == '45T 35BAR SAT VG', (r, e and e['info']))
    check('packages, sizes and weights are untouched', e['totals'] == a['totals'] and len(e['packages']) == len(ref['packages']) and e['packages'][0]['items'][0]['desc'] == 'STEAM DRUM')
    check('the plan and the standards follow the new name', r['moved'] == 2 and pst.get('plan', pst.plan_key('BMWT 0080 · Sabah'))['value']['note'] == 'kept' and pst.get('plan', pst.plan_key('BMWT 0080')) is None
          and pst.get('standard', 'STEAM DRUM')['value']['list'] == 'BMWT 0080 · Sabah' and pst.get('standard', 'RED BRICK')['value']['list'] == 'PB90 · 1st shipment', r)
    errs = []
    for rid, f in ((a['id'], {'label': 'PB90 · 1st shipment'}), (a['id'], {'label': 'x'}), ('nope', {'label': 'ZZ'}), (a['id'], None)):
        try:
            ph.edit(rid, f)
        except ph.HistoryError as exc:
            errs.append(str(exc))
    check('a name another list has, a name too short, an unknown list and no fields are refused', len(errs) == 4 and 'already the name of another saved list' in errs[0], errs)
    try:
        ph.edit('0' * 8 + '-0000-0000-0000-' + '0' * 12, {'label': 'ZZ'})
        check('a list that does not exist is a 404', False)
    except KeyError:
        check('a list that does not exist is a 404', True)
    check('nothing to change is said so', ph.edit(a['id'], {'endUser': 'MILL B'})['changed'] is False)
    check('only the capacity: the model follows, the name stays', ph.edit(b['id'], {'capacity': '45 MTON'})['model'] == '45T'
          and {h['label'] for h in ph.list_saved()} == {'BMWT 0080 · Sabah', 'PB90 · 1st shipment'})
finally:
    ph.db, pst.db = real
    ph._ready = pst._ready = False
srv = read('server.py')
check('server: the edit route, 404 for an unknown list', "packing-list/history/([a-fA-F0-9-]{36})/edit" in srv and 'packing_history.edit(em.group(1),req.get(\'fields\')' in srv and 'except KeyError as exc:return self.respond(404' in srv)

# ── 6. the pages ─────────────────────────────────────────────────────────────────────────────────────────
page, css, board = read('web/packing_page.js'), read('web/packing_page.css'), read('web/packing_board.js')
check('no "this list" left on the page', not re.search(r'this list', page, re.I), re.findall(r'.{40}[Tt]his list.{20}', page)[:3])
check('the For-management waterfall and the AI-review notes are gone from Analysis', 'function bossHtml(' not in page and "'find'" not in page[page.index('function analysisHtml('):page.index('function keyHtml(')]
      and 'pk-bossfall' not in page and 'AI review' not in page)
a0, a1 = page.index('function analysisHtml('), page.index('function keyHtml(')
body = page[a0:a1]
order = [m for m in re.findall(r"\['(read|chart|opt|dx|sup|fit|pkgs)','([^']+)'", body)]
check('every part has a title, in this order', order == [('read', 'Reading check'), ('chart', 'Product comparison'), ('opt', 'AI optimiser'), ('dx', 'Category comparison'), ('sup', 'Supplier comparison'),
                                                         ('fit', 'Container fit'), ('pkgs', 'All packages')], order)
check('a bar of parts to jump with, numbered like the parts', 'class="pk-secnav"' in body and 'data-secgo="${p[0]}"' in body and 'data-secgo="sum"' in body and '<i>${i+2}</i>' in body and 'sect(i+2,' in body
      and '.pk-secnav{' in css and 'position:sticky' in css[css.index('.pk-secnav{'):css.index('.pk-secnav{') + 400])
check('reading check on the page: both kinds of check, cells, what to type', all(k in page for k in ('function readData(x)', 'function readHtml(x,I,RD)', "c.kind==='reading'", 'pk-rdchecks', 'In Excel: type', 'i.cell')))
check('a saved list sends how it was read', 'reading:x.reading.map(slimRd)' in page and 'nx.reading=x.reading' in page)
check('product chart: horizontal bars, four measures, by product or by category', all(k in page for k in ('function chartHtml(x,I)', 'function chartRows(x,I)', "data-chm", "data-chl", 'pk-hbar', "['qty','Quantity']", "['prod','By product']"))
      and '.pk-hbar.ref i{background:var(--s1)}' in css and '.pk-hbar.cur i{background:var(--s4)}' in css and 'pk-hleg' in page)
check('the chart names both lists in its legend', '<i class="ref"></i>${esc(refL)}' in page and '<i class="cur"></i>${esc(curL)}' in page)
check('optimiser: the split, the steps with problem and fix, the result, apply in 3D', all(k in page for k in ('function optData(x,I)', 'function optHtml(x,I,O)', 'Where the problem is', '<span class="pb">Problem</span>',
                                                                                                       '<span class="fx">Fix</span>', 'data-optapply', 'data-opt="${esc(s.id)}"', 'board().propose(x,ins())')))
check('a list with something to correct opens its reading check by itself', "if(source==='upload'&&(d.lists||[]).some(l=>readData(l).todo))folds.add('read');" in page)
check('…and it only lists what is proven', 'a.proven&&a.save>0' in page[page.index('function optData('):page.index('function optHtml(')] and 'no saving is claimed' in page)
check('the board answers without being opened, and applies everything at once', 'function propose(list,insight)' in board and 'finally{S=keep}' in board and 'function applyAll()' in board
      and 'window.BMPackBoard={sync,pause,focus,propose,applyAll,' in board)
check('"inside another package" has its own words', "inside:['Packed inside another package'" in page and "own:['A package of its own'" in page)
check('saved shipments: Edit in place', all(k in page for k in ('data-edit="${esc(h.id)}"', 'data-editform=', 'async function saveEdit(form)', "api('/history/'+id+'/edit'", 'data-editcancel', 'name="capacity"', 'name="endUser"'))
      and '.pk-editform{' in css)
check('uploaded cards say how they were read', 'pk-uprd' in page and 'readData(l)' in page)
check('“Save to library” everywhere', 'Save to shipments' not in page and 'Save to shipments' not in board)

# ── 7. the quotation dashboard is a horizontal bar chart ─────────────────────────────────────────────────
qd, qc = read('web/quote_dashboard.js'), read('web/quote_dashboard.css')
check('bars, one row per fee, one bar per supplier, its name in front', all(k in qd for k in ('function bars(f,shown,scale,top,opt)', "class:'qd-hrow'", "'qd-hbar'", "class:'who'", "'qd-hsec'")) and '.qd-hbar{' in qc)
check('no line chart left', all(k not in qd for k in ('qd-line', 'qd-cross', 'function marker(', 'logTicks', "svg('path'")))
check('three scales, the default is every fee on its own', "scale:'own'" in qd and all(k in qd for k in ("['own','Each fee on its own scale'", "['rm','One RM scale'", "['pct','% above the lowest'")))
check('the table is still there, and labels are never written as HTML', 'qd-table' in qd and 'innerHTML' not in qd)

# ── 8. shipped state ─────────────────────────────────────────────────────────────────────────────────────
readme = read('../docs/CHANGELOG_zh.txt')
check('README explains round 8', '1C8' in readme and '第 8 版' in readme)
print(f'V1C8 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
