"""1C81 — the opening film starts sooner and runs smoother (lighter scene, quicker to settle on the right quality, which
is remembered for the PC), its lorries and ships move slower; the AI optimiser part is gone from the Packing List
Analysis page (the Combine page does that job); fixes found by pressing every button on every page."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:600]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


page, intro, dio, eng, idx = read('web/packing_page.js'), read('web/bm_intro.js'), read('web/bm3d_diorama.js'), read('web/bm3d.js'), read('web/index.html')

# ── Packing List: no AI optimiser part ──
a0, a1 = page.index('function analysisHtml('), page.index('function keyHtml(')
body = page[a0:a1]
check('Analysis no longer has the optimiser part', "['opt'," not in body and 'AI optimiser' not in body and 'optData(x,I)' not in body)
check('… and a remembered "open" state for it does not come back', "const FOLDS=['read','chart','dx','sup','fit','pkgs'];" in page and "v.filter(f=>f!=='opt')" in page)

# ── the opening film: lighter, starts sooner, settles faster, moves slower ──
check('tree crowns are one icosahedron (not subdivided) and palms have six fronds', 'facetGeo(RT,0)' in dio and 'facetGeo(RT,1)' not in dio and 'const n=6,a0=RT()*6.28' in dio)
check('wheels and trunks use fewer sides', "B.cyl(r,w,{seg:9," in dio and "B.cyl(.2*s,2.4*s,{seg:4," in dio)
check('the film waits at most about a second for the workspace (was 3.5 s)', 'setTimeout(go_,1100)' in intro and 'setTimeout(go_,3500)' not in intro)
durs = {m.group(1): float(m.group(2)) for m in re.finditer(r"\{id:'(\w+)',label:[^}]*?dur:([\d.]+)\}", intro)}
check('the chapters where something drives or sails are longer (slower lorries and ships)',
      durs.get('haulage', 0) >= 5 and durs.get('ocean', 0) >= 5 and durs.get('port', 0) >= 4 and durs.get('arrival', 0) >= 4 and durs.get('site', 0) >= 4, durs)
check('the background ship, traffic and yard trucks are slower too',
      'const z2=300-((t*4)%760);' in dio and 'sp:.009+k*.002' in dio and 'sp:.015+k*.003' in dio and 'const u=(t*.02+y.ph)%1;' in dio)
check('3D engine: the first quality check comes after 16 frames, a very slow start drops two steps',
      "if(g.n<(early?16:40))return;" in eng and "q-(avg>55&&q>1?2:1)" in eng and "since>(early?500:1500)" in eng)
check('… the level it settles on is remembered for the graphics card (30 days) and used next time',
      "localStorage.setItem('bm3d_qlearn'" in eng and "L.gpu===(this.gpu||'')" in eng and 'Date.now()-(L.at||0)<2592e6' in eng and 'q=Math.min(q,+L.q)' in eng)
check('… a forced setting still wins over the remembered one', eng.index("localStorage.getItem('bm3d_qlearn')") < eng.index("localStorage.getItem('bm3d_quality')"))
check('… AMD built-in graphics start one step lower, like Intel', 'Radeon\\(TM\\) Graphics|Radeon Vega|Radeon Graphics' in eng)
check('the new files are picked up afresh', all(f + '?v=1C81' in idx for f in ('bm3d.js', 'bm3d_diorama.js', 'bm_intro.js', 'packing_view.js')))
check('English only in what changed', not re.search('[一-鿿]', intro + dio))

print('1C81: %d checks passed' % passed)
