"""V1C·6 (round 6): what must stay true after the tester round.

  · nothing position:fixed is captured by a panel any more (full-screen quotation, dialogs, toasts);
  · a packing suggestion is made only when it is proven: the same contents, at the same weight or more, in a smaller
    size on an earlier shipment — never a density guess, never general advice;
  · more of the same goods is "what is shipped", not "packed worse";
  · equipment is not a container; wool is sized from its weight.

Synthetic data only — no customer or supplier document is used here.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import packing_diff as pd          # noqa: E402
import packing_geometry as pg      # noqa: E402
import packing_insight as pi       # noqa: E402
import packing_list as pl          # noqa: E402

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


def pkg(pid, desc, L, W, H, kg, items=None, n=1, sec='', ptype='CASE', pickup='YARD A', cat='Other'):
    cbm = L * W * H * n
    return {'id': pid, 'n': n, 'desc': desc, 'cat': cat, 'key': pl.item_key(desc), 'kgEach': kg / n, 'kg': kg, 'L': L, 'W': W, 'H': H, 'cbmEach': L * W * H, 'cbm': cbm,
            'items': [{'desc': d, 'qty': q, 'uom': u} for d, q, u in (items or [])], 'pickup': pickup, 'sec': sec, 'ptype': ptype}


# ── 1. nothing fixed is captured by a panel ───────────────────────────────────────────────────────────────────────
v1c = read('web/bm_v1c_design.css')
m = re.search(r'body \.workspace>section\.main>section:not\(\.hide\)\{animation:([^}]*)\}', v1c)
check('the view fade keeps nothing after it ends', bool(m) and 'both' not in m.group(1) and 'forwards' not in m.group(1), m and m.group(1))
k = re.search(r'@keyframes v1cIn\{([^@]*)\}\}', v1c)
check('the view fade moves nothing (no transform: it would capture position:fixed children)', bool(k) and 'transform' not in k.group(1), k and k.group(1))
check('the main panel has no backdrop filter', re.search(r'body \.workspace>section\.main\{[^}]*backdrop-filter:none!important', v1c) is not None)
v136 = read('web/bm_v136_design.css')
surf = re.search(r'html body aside#filterPanel\.filters,html body \.workspace>section\.main,[^{]*\{([^}]*)\}', v136)
check('page surfaces carry no backdrop blur', bool(surf) and 'backdrop-filter' not in surf.group(1), surf and surf.group(1)[:120])
pcss = read('web/packing_page.css')
tab = re.search(r'\.pk-tab\{[^}]*animation:([^;}]*)', pcss)
check('packing tabs fade without a kept transform', bool(tab) and 'both' not in tab.group(1) and re.search(r'@keyframes pkin\{from\{opacity:0\}to\{opacity:1\}\}', pcss) is not None, tab and tab.group(1))
qfs = read('web/quotation_fullscreen.css')
check('pinned headings stay above the supplier headings', 'thead th.sticky-fee.sticky-fee{z-index:40!important}' in qfs)
check('the section subtotal label is pinned', re.search(r'\.sheet-subtotal-row>td\.sticky-fee\.sticky-fee\{position:sticky!important;left:0!important', qfs) is not None)
qjs = read('web/quotation_workbench.js')
check('the page behind keeps its place after full screen', 'hostScrollBeforeFull=window.parent.scrollY' in qjs and 'window.parent.scrollTo(0,y)' in qjs)
# no stylesheet of the workspace animates a container with a transform that is kept ("both" / "forwards")
kept = []
for css in ('web/bm_v1c_design.css', 'web/packing_page.css', 'web/bm_v164_pages.css', 'web/bm_v1c_pages.css'):
    if not os.path.exists(os.path.join(ROOT, css)):
        continue
    text = read(css)
    frames = {n_: b for n_, b in re.findall(r'@keyframes\s+([\w-]+)\s*\{((?:[^{}]|\{[^{}]*\})*)\}', text)}
    for sel, body in re.findall(r'([^{}]+)\{([^{}]*animation:[^{}]*)\}', text):
        a = re.search(r'animation:([^;}]*)', body).group(1)
        name = next((w for w in a.split() if w in frames), None)
        if name and re.search(r'\b(both|forwards)\b', a) and 'transform' in frames[name] and re.search(r'section|\.pk-tab|\.pk-app|main', sel):
            kept.append((css, sel.strip()[:60], a))
check('no page container keeps an animated transform', not kept, kept)

# ── 2. "proven" means proven ─────────────────────────────────────────────────────────────────────────────────────
lines = [('HEADER H1', 6, 'PCS')]
ref = {'label': 'OLD 1', 'packages': [pkg('B-1', 'HEADERS', 6.1, 1.4, 1.1, 5200, lines)]}
same = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-1', 'HEADERS', 6.3, 1.7, 1.2, 5200, lines)]}, [ref])
st = [s for a in same['actions'] for s in a['steps']]
check('same contents, same weight, smaller before → one step', len(st) == 1 and st[0]['id'] == 'G-1' and st[0]['pkg'] == 'B-1' and abs(st[0]['save'] - (6.3 * 1.7 * 1.2 - 6.1 * 1.4 * 1.1)) < 0.01, st)
lighter = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-1', 'HEADERS', 6.3, 1.7, 1.2, 5800, lines)]}, [ref])
check('an earlier package that weighed less proves nothing', not lighter['actions'], lighter['actions'])
extra = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-1', 'HEADERS', 6.3, 1.7, 1.2, 5200, lines + [('STEEL DRUM 80L', 2, 'PCS'), ('WHITE BOARD', 1, 'PCS'), ('STICKER SET', 1, 'SET')])]}, [ref])
check('headers alone are not headers plus drums', not extra['actions'], extra['actions'])
fewer = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-1', 'HEADERS', 6.3, 1.7, 1.2, 5200, [('HEADER H1', 9, 'PCS')])]}, [ref])
check('…nor six headers the same as nine', not fewer['actions'], fewer['actions'])
check('contents() per package of a range', pl.contents(pkg('X', 'BRICKS', 1, 1, 1, 3000, [('FIRE BRICK', 900, 'PCS')], n=3)) == {pl.part_key('FIRE BRICK'): 300.0})
check('covers(): share of the lines the earlier package also had', pl.covers(ref['packages'][0], pkg('G', 'HEADERS', 1, 1, 1, 1, lines + [('X Y Z', 1, 'PCS')])) == 0.5)
beam = [('WUX-01 = 400X200I = 6453', 2, 'PCS')]
long_ref = {'label': 'OLD 2', 'packages': [pkg('B-9', 'WUX-01 = 400X200I = 6453', 6.2, 0.6, 0.6, 3000, beam)]}
long_cur = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-9', 'WUX-01 = 400X200I = 6453', 6.6, 0.8, 0.7, 3000, beam)]}, [long_ref])
check('a 6.45 m beam is never sent into a 6.2 m size', not long_cur['actions'] and pl.fits_known(pkg('G', 'x', 1, 1, 1, 1, beam), (6.2, 0.6, 0.6)) is False
      and pl.fits_known(pkg('G', 'x', 1, 1, 1, 1, beam), (6.5, 0.6, 0.6)) is True, long_cur['actions'])
tiny = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-1', 'HEADERS', 6.1, 1.45, 1.1, 5200, lines)]}, [ref])
check('a few centimetres of measuring are not a step', not tiny['actions'], tiny['actions'])
fan_ref = {'label': 'OLD 3', 'packages': [pkg('B-5', 'ID FAN MODEL 730', 4.7, 3.4, 3.9, 7100, [('ID FAN MODEL 730', 1, 'UNIT')], ptype='PACKAGE')]}
fan = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-5', 'ID FAN MODEL 730', 4.73, 3.46, 3.94, 6113, [('ID FAN MODEL 730', 1, 'UNIT')], ptype='PACKAGE')]}, [fan_ref])
check('a fan does not shrink because a heavier fan was denser', not fan['actions'], fan['actions'])
bricks_ref = {'label': 'OLD 4', 'packages': [pkg('B-20', 'INSULATION TILES', 1.13, 1.13, 1.07, 19 * 1118, [('INSULATION TILES', 19 * 144, 'PCS')], n=19, ptype='CRATE')]}
bricks = pl.reduction_plan({'label': 'NEW', 'packages': [pkg('G-20', 'INSULATION TILES', 1.26, 1.15, 1.17, 22 * 996, [('INSULATION TILES', 22 * 128, 'PCS')], n=22, ptype='CRATE')]}, [bricks_ref])
bs = [s for a in bricks['actions'] for s in a['steps']]
check('crates that held more tiles in a smaller size before are a step', len(bs) == 1 and abs(bs[0]['save'] - 22 * (1.26 * 1.15 * 1.17 - 1.13 * 1.13 * 1.07)) < 0.02 and bs[0]['refKg'] == 1118.0, bricks['actions'])
check('divisible goods only: few lines, many pieces', pl._divisible({'pk': bricks_ref['packages']}) and not pl._divisible({'pk': fan_ref['packages']}))

# ── 3. no guesses, no general advice ─────────────────────────────────────────────────────────────────────────────
wool = pkg('G-200', 'ASC SW(SL) STONEWOOL X 100KG/M³ — SIZE: 50MM X 60MM X 1200MM', 2.25, 1.35, 2.35, 678, [('ASC SW(SL) STONEWOOL X 100KG/M³ — SIZE: 50MM X 60MM X 1200MM', 24, 'BALES')], ptype='CRATE')
duct = pkg('G-205', 'MAIN TRANSITION - OUTLET', 6.0, 3.0, 2.75, 2500, [('MAIN TRANSITION - OUTLET', 1, 'UNIT')], ptype='PACKAGE')
cur = {'label': 'NEW', 'packages': [wool, duct, pkg('G-5', 'ID FAN MODEL 730', 4.73, 3.46, 3.94, 6113, [('ID FAN MODEL 730', 1, 'UNIT')], ptype='PACKAGE')]}
acts = pi.actions(cur, [fan_ref], pl.reduction_plan(cur, [fan_ref]), [])
check('no saving is invented for light packages', all(a['type'] == 'review' and a['save'] == 0 and not a['proven'] for a in acts) and len(acts) == 3, [(a['type'], a['save']) for a in acts])
text = ' '.join(a['what'] + ' ' + a['why'] for a in acts).lower()
check('…and no general advice is given', not re.search(r'dismantle|nest |ship flat|densely|compressed', text), text[:200])
w = next(a for a in acts if a['pkg'] == 'G-200')
check('wool is measured against its own stated density', pi.stated_density(wool) == 100.0 and 'full' in w['what'] and '6.8 m³ of wool' in w['what'] and 'cannot be packed denser' in w['why'], w)
check('pipe sections are hollow: their density says nothing', pi.stated_density(pkg('G', 'PROROX PS 960-SA (120KG/M³) PIPE SECTION', 1, 1, 1, 100)) is None)

# ── 4. more of the same goods is not "packed worse" ───────────────────────────────────────────────────────────────
def wool_pkgs(pre, n, kg_each, bales):
    return [pkg(f'{pre}-{i}', 'ROCKWOOL SLAB 100KG/M3', 2.2, 1.3, 2.0, kg_each, [('ROCKWOOL SLAB 100KG/M3', bales, 'BALES')], sec='INSULATION & CLADDING', ptype='CRATE') for i in range(n)]


old = {'label': 'OLD', 'packages': wool_pkgs('T', 4, 500, 20) + [pkg('T-9', 'STEAM DRUM', 6.7, 1.8, 2.1, 10960, [('STEAM DRUM', 1, 'UNIT')], sec='STEAM DRUM', ptype='PACKAGE'),
                                                               pkg('T-8', 'ID FAN MODEL 730', 4.7, 3.4, 3.9, 7100, [('ID FAN MODEL 730', 1, 'UNIT')], sec='FANS', ptype='PACKAGE')]}
new = {'label': 'NEW', 'packages': wool_pkgs('G', 8, 520, 20) + [pkg('G-9', 'STEAM DRUM', 6.7, 1.95, 2.1, 11039, [('STEAM DRUM', 1, 'UNIT')], sec='STEAM DRUM', ptype='PACKAGE'),
                                                               pkg('G-8', 'ID FAN MODEL 730', 4.73, 3.46, 3.94, 6113, [('ID FAN MODEL 730', 1, 'UNIT')], sec='FANS', ptype='PACKAGE')]}
X = pd.explain(new, old)
parts = {p['label']: p for r in X['rows'] for p in r['parts']}
wl = next(p for k_, p in parts.items() if 'WOOL' in k_.upper() or 'ROCKWOOL' in k_.upper())
check('twice the bales is "more of it shipped"', wl['kind'] == 'moreOf' and abs(wl['amount'] - 4 * 2.2 * 1.3 * 2.0) < 0.05 and abs(wl['pack']) < 0.05 and '160 bales against 80' in wl['why'], wl)
check('scope + packing + pending = the difference', abs(X['scope'] + X['packing'] + X['pending'] - X['dCbm']) < 0.05 and abs(X['scope'] - wl['amount']) < 0.05, (X['scope'], X['packing'], X['dCbm']))
drum, fanp = parts['STEAM DRUM'], next(p for k_, p in parts.items() if 'FAN' in k_.upper())
check('a drum or a fan is never split by weight', drum['amount'] == 0 and fanp['amount'] == 0 and drum['kind'] == 'bigger', (drum['kind'], fanp['kind'], fanp['amount']))
S = pi._align({'now': {'cbm': X['cur']['cbm']}, 'refTotals': {'cbm': X['ref']['cbm']}}, X)
check('For management: same goods, same amount', abs(S['amount']['cbm'] - wl['amount']) < 0.06 and S['amount']['items'] == 1 and abs(S['likeForLike']['diff'] - X['packing']) < 0.11
      and abs(S['likeForLike']['now'] - (X['cur']['cbm'] - wl['amount'])) < 0.11, S)
# the same count is the same amount, whatever the scale said
t_old = {'label': 'OLD', 'packages': [pkg('T-1', '3" DIA TUBE', 7.0, 2.1, 0.9, 4300, [('3" BOILER TUBE REF. FF-1', 42, 'LGTHS')], sec='3" DIA TUBE', ptype='PACKAGE')]}
t_new = {'label': 'NEW', 'packages': [pkg('G-1', '3" DIA TUBE', 7.0, 2.2, 1.0, 2400, [('3" BOILER TUBE REF. FF-1', 42, 'LGTHS')], sec='3" DIA TUBE', ptype='PACKAGE')]}
T = pd.explain(t_new, t_old)
tp = [p for r in T['rows'] for p in r['parts']][0]
check('42 tubes against 42 is the same amount', tp['amount'] == 0 and tp['kind'] == 'bigger' and abs(T['packing'] - T['dCbm']) < 0.01, tp)

# ── 5. sizes that depend on the package ───────────────────────────────────────────────────────────────────────────
p1 = dict(wool, n=1)
pg.describe([p1], {})
g = p1['items'][0]['g']
check('a bale of wool is sized from the weight and the stated density', g['c'] == 0.4 and 'from the weight' in g['what'] and g['hsrc'] == 'est', g)
p2 = pkg('B-174', 'ROCKWOOL SLAB', 2.16, 1.32, 1.65, 300, [('2" ROCKWOOL SLAB', 60, 'BALES')], ptype='CRATE')
pg.describe([p2], {})
g2 = p2['items'][0]['g']
check('…and never bigger than its crate', g2['a'] * g2['b'] * g2['c'] * 60 <= 2.16 * 1.32 * 1.65 + 1e-6, g2)
check('bricks are masonry', pg.infer('SK34 FIREBRICKS (SIZE: 230MM X 114MM X 75MM)', 'PCS').get('what') == 'block' and pg.infer('FIRE BRICK STANDARD', 'PCS').get('what') == 'block')
check('floor count of 1.2 × 0.6 on a 2.25 × 1.35 floor', pg._floor_count(2.25, 1.35, 1.2, 0.6) == 3 and pg._floor_count(2.4, 1.2, 1.2, 0.6) == 4)

# ── 6. pages ──────────────────────────────────────────────────────────────────────────────────────────────────────
page, board, fit = read('web/packing_page.js'), read('web/packing_board.js'), read('web/packing_fit.js')
check('the tiles say what is shipped and how it is packed', "tile('What is shipped'" in page and 'more or less of the same goods' in page and "moreOf:['More of it shipped'" in page)
check('the printed report shows the amount as its own step', "st('More or less of the same goods'" in page and "'More shipped'" in page)
check('no "tightest earlier m³ per tonne" bar', 'bestDensity' not in page and 'At the tightest earlier' not in page)
check('the board explains refusals with the engine', 'F().hostBar(b,layoutOf(h))' in board and 'different goods' in board)
check('the engine: equipment is not a container', 'nothing is packed inside it or on it' in fit and 'function mayRest' in fit and 'function topOf' in fit and "where:'on the floor'" in fit)
readme = read('../docs/CHANGELOG_zh.txt')
check('README explains round 6', ('1C6' in readme or 'V1C·6' in readme) and '第 6 版' in readme)

print(f'V1C6 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
