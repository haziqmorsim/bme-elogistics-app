"""V1C·11 (round 11): the 3D made more real.

  · Journey: the stations are islands in a sea at dusk (moving water with the low sun in it), not models on a floor grid;
    the grid stays for the plain (non-cinematic) themes.
  · the intro film: a bluer sky over a warm horizon, street lamps lit but not blinding, lens flare toned down, and each
    close shot focused like a lens (subject sharp, near and far edges soft).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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


jf, world, cine, intro, idx = read('web/journey_flow3d.js'), read('web/bm3d_world.js'), read('web/bm3d_cine.js'), read('web/bm_intro.js'), read('web/index.html')
check('journey: a sea of moving water when the theme has one', "if(theme.pbr&&theme.sea){" in jf and jf.count("type:'water'") == 2 and 'amp:calm?.05:.32' in jf)   # 1C88: the calm model stage keeps its water nearly still
check('journey: the floor grid stays for the plain themes', "else{const ground=eng.mesh(BM3D.geo.plane(900,900,1,1),{type:'ground'" in jf)
m = re.search(r"cine:\{bg:'([^']+)'.*?sea:\{deep:'([^']+)',shallow:'([^']+)',sky:'([^']+)'\}", world, re.S)
check('journey: the dusk theme has its sea colours (dark water, warm sky in it)', bool(m) and m.group(2) == '#04162a' and m.group(4) == '#c98a5e', m and m.groups())
check('film: bluer sky, warm horizon', "sky:'#3f5878'" in cine and "hor:'#d39463'" in cine)
check('film: street lamps lit but not blinding; flare toned down', 'size:1.7,color:P.lamp});glow(LL,{bloomK:.75' in cine and 'cine:{ca:.55,flare:.38' in cine and '{ca:.55,flare:.38}' in intro)
check('film: close shots focused like a lens', 'cf.tilt=[0,.45,.22,.45,.35,.3][i]' in cine and 'shots:true' in intro)
check('fresh tokens', all(re.search(re.escape(t) + r'\?v=1C(?:1[1-9]|[2-9]\d)\b', idx) for t in ('bm3d_cine.js', 'bm_intro.js', 'journey_flow3d.js', 'bm3d_world.js')))
check('a phone keeps the 3D stage free: the attention counts stay on the menu badges', '@media (max-width:760px){.bmf>#bmAttention.bma{display:none}}' in read('web/bm_v1c_design.css'))
check('README explains round 11', '第 11 版' in read('../docs/CHANGELOG_zh.txt'))
print(f'V1C11 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
