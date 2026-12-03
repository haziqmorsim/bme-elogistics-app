"""V1C·10 (round 10): what must stay true.

  · the Journey stage shows what is waiting (the control-tower idea): invoice reviews waiting for this user, quotations in
    manager / COO review, saved packing lists with values still to check — counts only, read with GET, each opening its page.
  · control-room polish: a light sweeping the top edge (stopped for "reduce motion"), HUD corner marks on the 3D stages,
    one gradient for primary actions; the Insights map panel is midnight, not graphite.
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


css, idx, ins = read('web/bm_v1c_design.css'), read('web/index.html'), read('web/insights_map3d.css')
check('V1C·20: the “Needs attention” strip is removed (the Approvals bell shows what waits)', 'bm_attention.js' not in idx and not os.path.exists(os.path.join(ROOT, 'bm_attention.js')))
check('the top edge light sweeps and stops for reduce motion', '@keyframes v1cSweep' in css and 'animation:v1cSweep' in css
      and re.search(r'prefers-reduced-motion:reduce\)\{[^}]*header\.topbar::after\{animation:none', css) is not None)
check('HUD corner marks on the 3D stages', ':is(.bmf,.bmm-stage)::after' in css and css.count('linear-gradient(var(--hc),var(--hc))') == 8)
check('primary actions share one gradient', '#exploreWorkspace,#createQuotation' in css and 'linear-gradient(110deg,var(--v-acc)' in css)
check('the Insights map panel is midnight, not graphite', 'rgba(46,49,56,.86)' not in ins and 'rgba(31,41,60,.86)' in ins)
check('fresh tokens', re.search(r'bm_v1c_design\.css\?v=1C[1-9]\d', idx) is not None and re.search(r'insights_map3d\.css\?v=1C[1-9]\d', idx) is not None)
readme = read('../docs/CHANGELOG_zh.txt')
check('README explains round 10', '第 10 版' in readme and 'Needs attention' in readme)
print(f'V1C10 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
