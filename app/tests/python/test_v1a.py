"""V1A: Packing List in the left navigation — why a packing list has more m³ / packages than another one
(exact split), proven repacks, standard sizes, the page and its endpoints. Offline, nothing is saved."""
import os
import re
import sys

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


import packing_insight as pi
import packing_list

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fixtures')
xa = open(os.path.join(HERE, 'v165a_packing_a.xls'), 'rb').read()
xb = open(os.path.join(HERE, 'v165a_packing_b.xlsx'), 'rb').read()

# ── component names: the same component written differently is one component
k = packing_list.item_key
check('item key: plural / spacing', k('SK 34 REFRACTORY TILE') == k('SK34 REFRACTORY TILES'), (k('SK 34 REFRACTORY TILE'), k('SK34 REFRACTORY TILES')))
check('item key: drum serial ignored', k('STEAM DRUM S/NO BMWT 0001') == k('STEAM DRUM C/W') == 'STEAM DRUM')
check('item key: steel member code', k('V/WUX-01 = 400X200I = 6453') == k('V/WUX-01 = 400X200I = 6460') == 'V/WUX-01')

# ── two lists uploaded together: the second is explained against the first
r = packing_list.analyze([('a.xls', xa), ('b.xlsx', xb)])
B = r['insight']['BMWT 0002']['bridge']
check('benchmark: the other uploaded list', B['ref'] == 'BMWT 0001', B['ref'])
check('bridge: total difference', abs(B['dCbm'] - (100.22 - 41.148)) < 0.02 and B['dN'] == 1, (B['dCbm'], B['dN']))
parts = B['parts']
check('bridge: parts add up exactly', abs(sum(p['dCbm'] for p in parts.values()) - B['dCbm']) < 0.02 and sum(p['dN'] for p in parts.values()) == B['dN'], parts)
check('bridge: new component = added scope', parts['added']['dCbm'] == 49.5 and parts['added']['dN'] == 1, parts.get('added'))
check('bridge: same component in a bigger crate', abs(parts['bigger']['dCbm'] - 9.57) < 0.02 and parts['bigger']['dN'] == 0, parts.get('bigger'))
check('bridge: rows biggest first', [x['kind'] for x in B['rows']] == ['added', 'bigger'], [x['kind'] for x in B['rows']])
check('bridge: by component group', {c['cat'] for c in B['byCategory']} == {'Duct / chimney / transition', 'Steam drum'}, B['byCategory'])
A = r['insight']['BMWT 0002']['actions']
rs = [a for a in A if a['type'] == 'resize']
check('solution: repack the steam drum like before (proven)', len(rs) == 1 and rs[0]['proven'] and abs(rs[0]['save'] - 9.57) < 0.02 and '6.7 × 1.8 × 2.1' in rs[0]['what'], rs)
rv = [a for a in A if a['type'] == 'review']
check('solution: mostly-air new component = review, no invented saving', len(rv) == 1 and rv[0]['save'] == 0 and not rv[0]['proven'] and rv[0]['cbm'] == 49.5, rv)
check('solution: sheet errors listed', sum(a['type'] == 'sheet' for a in A) == 4, [a['what'] for a in A])
check('solution: ordered proven → review → sheet', [a['type'] for a in A][:2] == ['resize', 'review'] and [a['id'] for a in A] == list(range(len(A))))
check('plan against the other uploaded list', set(r['plans']) == {'BMWT 0001', 'BMWT 0002'})
S = {s['key']: s for s in r['insight']['BMWT 0002']['standards']}
check('standard size: tightest steam drum crate', S['STEAM DRUM']['best']['list'] == 'BMWT 0001' and S['STEAM DRUM']['range'] == [25.33, 34.9], S.get('STEAM DRUM'))
check('standard size: only components on 2+ lists', 'MAIN TRANSITION - OUTLET' not in S and all(s['lists'] >= 2 for s in S.values()))

# ── benchmark choice
cur = {'label': 'X', 'packages': r['lists'][1]['packages']}
h1 = {'label': 'H1', 'packages': r['lists'][0]['packages']}
heavy = {'label': 'H2', 'packages': [dict(p, kg=p['kg'] * 5, kgEach=p['kgEach'] * 5) for p in r['lists'][0]['packages']]}
check('benchmark: similar weight preferred', pi.choose_benchmark(cur, [heavy, h1])['label'] == 'H1')
check('benchmark: the one asked for', pi.choose_benchmark(cur, [heavy, h1], 'H2')['label'] == 'H2')
check('benchmark: none without history', pi.choose_benchmark(cur, []) is None and 'bridge' not in pi.insight(cur, []))

# ── same list twice: nothing to explain
same = pi.bridge(h1, dict(h1, label='copy'))
check('bridge: identical lists', same['dCbm'] == 0 and same['dN'] == 0 and same['rows'] == [], same)

# ── "G-111 TO / G-113 (3 CASES)": the package number range on two rows
rows = [['PACKING LIST'], ['PKG NO', 'ITEM', 'BRAND', 'DESCRIPTION', 'QTY', 'UOM', 'WEIGHT (KG)', 'L', 'W', 'H', 'TOTAL VOLUME'],
        ['G-111 TO', 1, 'X', 'COMMON RED BRICKS', 1950, 'PCS', None, None, None, None, None],
        ['G-113', None, None, '(650PCS/CASE)', None, None, 1940, 1.25, 1.25, 1.15, 5.39],
        ['(3 CASES)']]
try:
    sh = packing_list.read_sheet('t', rows)
    p = sh['packages'][0] if sh and sh['packages'] else {}
    check('package range on two rows: id and count', p.get('id') == 'G-111 TO G-113' and p.get('n') == 3, p)
except Exception as exc:  # layout not recognised in this minimal sheet
    check('package range on two rows: id and count', False, exc)

# ── page, endpoints and the left navigation
srv = read('server.py')
for ep in ("'/api/quotation-board/packing-list/insight'", "'/api/quotation-board/packing-list/compare'", "'/api/quotation-board/packing-list/standards'"):
    check('endpoint ' + ep, ep in srv)
check('open accepts a benchmark', "analyze_saved(cur,saved,str(body.get('ref')" in srv)
nav = read('web/left_nav.js')
check('left navigation: Packing List in Workspace', "'packing'" in nav and "packing:'Packing List'" in nav and "packing:'packing'" in nav)   # 1C95: a right of its own
check('sign-in tabs: packing needs its own right (1C95)', "packing:'packing'" in read('web/auth_bootstrap.js'))
idx = read('web/index.html')
check('hub loads the packing view', re.search(r'packing_view\.js\?v=[1-9][A-Z]', idx) is not None and re.search(r'left_nav\.js\?v=\w+', idx) is not None)
pv = read('web/packing_view.js')
check('packing view: inside the workspace (one scroll bar), files load on first open', '<iframe' not in pv and ('packing_page.js?v=' in pv or ("'packing_page.js'" in pv and ("+'?v='+V" in pv or 'f+Q(f)' in pv))) and 'BMPackingPage.mount' in pv and "'#packing'" in pv)   # 1C87: or by its content
pg = read('web/quotation_packing_list.html')
check('page: styles scoped to .pk-app (no effect on the workspace page)', '.pk-app{--bg:' in read('web/packing_page.css') and ':root' not in read('web/packing_page.css') and 'id="pkApp"' in pg)
check('page: four tabs', all(f'data-tab="{t}"' in read('web/packing_page.js') for t in ('shipments', 'analysis', 'load', 'standards')))   # 1C80: Plan shipment is the second half of Containers ('load')
js = read('web/packing_page.js')
for f in ('/insight', '/compare', '/standards', '/open', '/history', '/analyze'):
    check('page uses ' + f, f"'{f}" in js)
check('page: chart, optimiser, CSV export', 'function optHtml(' in js and 'function chartHtml(' in js and 'function csv(' in js)
check('page: no browser dialogs', 'confirm(' not in js and 'alert(' not in js)
wb = read('web/quotation_workbench.html')
check('quotation editor no longer carries the packing dialog', 'packing_list.js' not in wb and 'BMPackingInstall' not in read('web/quotation_workbench.js'))
check('old packing dialog files removed', not os.path.exists('packing_list.js') and not os.path.exists('packing_list.css'))

print(f'V1A TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
