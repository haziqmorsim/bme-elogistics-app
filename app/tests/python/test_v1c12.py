"""V1C·12 (round 12): look like the real thing, say only what matters.

  · 3D packing: every item drawn as what it is (packing_shapes.js — drums with heads and nozzles, fans with their scroll
    and motor, control panels with doors and lamps, hoppers, chutes, ducts, elbows, chimney sections and platforms,
    tubes you can look into, bags, pails, bales, bricks, heaps of bolts …), the package as its packaging (timber crate,
    plywood case, pallet), soft shadows, a site worker for scale. A platform or base ring is no longer drawn as a
    cylinder along its crate; one length of a conveyor alone in its package is drawn as that unit.
  · Packing List page: the optimiser shows the four biggest steps and keeps the notes that claim no saving behind one line.
  · Insights map: land as terrain with the real mountain ranges, beaches and a see-through sea.
  · Quotation and AI Verification: one page head (eyebrow, title, line, actions) and one card / figure-tile style.
  · Intro film: windows lit from inside, rust runs, hazard bands, stair towers, floodlights and navigation lights.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
P = F = 0


def check(name, ok, detail=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '—', str(detail)[:300])


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


import packing_geometry as pg  # noqa: E402


def unit(desc, L, W, H, qty=1, uom='UNIT', sec=''):
    p = {'id': 'X-1', 'n': 1, 'L': L, 'W': W, 'H': H, 'sec': sec, 'desc': desc,
         'items': [{'desc': desc, 'qty': qty, 'uom': uom, 'g': {'k': 'unknown'}}]}
    pg.contextualize(p)
    return p['items'][0]['g']


g = unit('CHIMNEY 1800DIA PLATFORM 360⁰', 3.84, 1.66, .43)
check('a chimney platform ships flat: drawn in its crate, not as a cylinder along it', g.get('k') == 'box' and g.get('main'), g)
g = unit('CHIMNEY BASE RING 1800MM', 2.3, 2.3, .5)
check('a base ring too', g.get('k') == 'box' and g.get('main'), g)
g = unit('MS CHIMNEY C/W', 6.1, 1.9, 1.9)
check('a chimney section is still a hollow shell', g.get('k') == 'shell' and g.get('main'), g)
g = unit('STEAM DRUM C/W', 6.7, 1.95, 2.1)
check('a drum is still round', g.get('k') == 'tube' and g.get('main'), g)
g = unit('MAIN ASH CONVEYOR HORIZONTAL TROUGH', 6.0, .9, .7, qty=1, uom='LGH')
check('one length of a conveyor alone in its package is that unit', g.get('main') and g.get('k') == 'box', g)
g = unit('AUGER CONVEYOR C/W SPROCKET', 3.5, .6, .6, qty=2, uom='LGTHS')
check('two lengths in one package are not drawn as one unit', not g.get('main'), g)

shapes, p3d, board, view, sp = read('web/packing_shapes.js'), read('web/packing_3d.js'), read('web/packing_board.js'), read('web/packing_view.js'), read('web/quotation_packing_list.html')
check('the shapes load before the viewer', "'packing_shapes.js','packing_3d.js'" in view and sp.index('packing_shapes.js') < sp.index('packing_3d.js'))
check('the viewer draws every piece through the shape library and keeps the old drawing as a fallback',
      'SH.draw(b,blk,c,shade' in p3d and "blk.kind==='tube'||blk.kind==='shell'" in p3d)
check('a product shot: physically based light and soft shadows that follow the package',
      'pbr:true' in p3d and 'shadow:{strength' in p3d and 'eng.theme.shadow=Object.assign({},T.shadow,{center:' in p3d)
check('the packaging is drawn as it is and can be hidden', "SH.crate(fb,sb,L,W,H,kind,T.wood)" in p3d and 'data-tog="crate"' in board and 'ptype:p.ptype' in board)
check('a site worker for scale (hard hat, vest)', "hat='#f2c230'" in p3d and "vest='#f07c2a'" in p3d)
check('equipment is solid; see-through only for an estimated size', "est:!!(l.it.g&&l.it.g.src==='est'&&!l.it.g.main&&l.it.g.k!=='bulk')" in board
      and 'see-through = estimated size' in board)
check('a unit crated on its own ships in its usual paint; item lines keep a colour each', 'const lineColor=(l,k)=>' in board and 'color:lineColor(l,k)' in board
      and "background:'+lineColor(l,k)" in board and "paint:f=>PAINT[f]||null" in shapes)
check('the side panel says what a unit is drawn as', 'drawn as ${esc(window.BMPackShapes.label(' in board and '.pkb-size em.s-shape' in read('web/packing_page.css'))
check('every equipment kind has its own drawing', all(f'{k}' in shapes for k in ('function fan(', 'function vessel(', 'function cabinet(', 'function hopper(', 'function chute(',
      'function elbow(', 'function bellows(', 'function platform(', 'function basering(', 'function screw(', 'function compressor(', 'function heap(', 'function crate(')))
page = read('web/packing_page.js')
check('the optimiser shows the four biggest steps', 'TOP=4,list=showAll?steps:steps.slice(0,TOP)' in page)
check('the notes that claim no saving sit behind one line', 'pk-optmore2' in page and 'More findings, no saving claimed' in page and '.pk-optmore2>summary' in read('web/packing_page.css'))
check('the product chart opens with six rows', 'all=C.rows,N=6,' in page)

terr, ins, idx = read('web/bm_terrain.js'), read('web/insights_map3d.js'), read('web/index.html')
check('the terrain loads before the map', idx.index('bm_terrain.js?v=1C1') < idx.index('insights_map3d.js?v=1C'))
check('terrain: mask, blur, ranges, colours by height, a see-through sea', all(s in terr for s in ('getImageData', 'function blur(', 'Titiwangsa', 'Kinabalu', "type:'water'", 'blend:\'alpha\'')))
check('the map falls back to the flat land when terrain cannot be built', re.search(r'if\((?:USE_TERRAIN&&)?window\.BMTerrain\)try\{TR=window\.BMTerrain\.build\(', ins) and "type:'ground'" in ins)
check('pillars, hexes and the origin stand on the terrain', 'st.hAt(c.p[0],c.p[1])' in ins and 'st.hAt(x,z)' in ins and 'oy=lift(o[0],o[1],0)' in ins)

css, qh, qj, vh = read('web/bm_v1c_pages.css'), read('web/quotation_workbench.html'), read('web/quotation_workbench.js'), read('web/invoice_verification.html')
check('Jobs and AI Verification share one page head', 'class="page-head bm-mhead"' in qh and '<span class="bm-mhead-eb">Jobs</span>' in qh
      and 'class="vx-top bm-mhead"' in vh and '<span class="bm-mhead-eb">AI Verification</span>' in vh and '.bm-mhead-eb::before' in css)
check('Jobs: the small overview replaces the count boxes (jobs by status, one click filters)', 'id="quoteKpis"' not in qh and 'id="jobDash"' in qh and 'function renderJobDash(' in qj and 'onStatus:' in qj)   # 1C69
check('one card and figure-tile style on both pages', '.bm-ribbon>button::before' in css and '.vx-kpi::before{left:16px!important;top:0!important' in css
      and '.vx-flow-card .vx-node::before' in css)
check('AI Verification keeps its inverted light mode, with neutral paper instead of a blue wash',
      re.search(r'html\[data-theme="light"\]:not\(#v1c\) body\.bm-v130:not\(#v1c\)\{--vx-card:#0[0-9a-f]{5}', css) and 'html[data-theme="light"]:not(#v1c) body.bm-v130q:not(#v1c){--mh-card:#ffffff' in css)

cine = read('web/bm3d_cine.js')
check('intro: windows, rust, hazard bands, stairs and lights on the factory, cranes and ships',
      all(s in cine for s in ('clerestory windows lit from inside', 'hazard bands at the foot of each leg', 'rust runs under the scuppers', 'stair tower up one', "'#ff3b2f',e:1.4")))
TOK = r'1C(?:1[2-9]|[2-9]\d)'   # this round's token or a later one
check('fresh tokens', re.search(r'bm3d_cine\.js\?v=' + TOK, idx) and re.search(r"const V='" + TOK + "'", view) and re.search(r'bm_v1c_pages\.css\?v=' + TOK, qh) and re.search(r'bm_v1c_pages\.css\?v=' + TOK, vh)
      and re.search(r'quotation_workbench\.js\?v=' + TOK, qh) and re.search(r'packing_shapes\.js\?v=' + TOK, sp))
check('README explains round 12', '第 12 版' in read('../docs/CHANGELOG_zh.txt'))
print(f'V1C12 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
