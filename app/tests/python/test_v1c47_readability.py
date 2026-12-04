"""1C47 · Readability: status chips, small labels, the notification count, the footer and the primary buttons read at
4.5 : 1 or better (WCAG AA for small text) in the light and the dark theme. The colours are checked by computing their
contrast, not by eye."""
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
WEB = APP / 'web'
PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:300])


def read(p):
    return (WEB / p).read_text(encoding='utf-8')


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lum(c):
    def ch(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = c
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def over(fg, alpha, bg):
    return tuple(round(fg[i] * alpha + bg[i] * (1 - alpha)) for i in range(3))


WHITE, PAGE, DARK_PANEL = (255, 255, 255), rgb('#f6f7f9'), rgb('#29354d')
wo = read('workorders.css')
tr = read('trip_requests.css')
m = re.search(r"\.wo-app\{--goodInk:(#\w{6});--indigoInk:(#\w{6});--warnInk:(#\w{6});--badInk:(#\w{6})\}", wo)
d = re.search(r'html\[data-theme="dark"\] \.wo-app\{--goodInk:(#\w{6});--indigoInk:(#\w{6});--warnInk:(#\w{6});--badInk:(#\w{6})\}', wo)
check('work-order chip inks are defined for both themes', m and d)
if m and d:
    light = dict(zip(('good', 'indigo', 'warn', 'bad'), m.groups()))
    dark = dict(zip(('good', 'indigo', 'warn', 'bad'), d.groups()))
    tints = {'good': ('#10935a', .10, '#3ddc97', .11), 'indigo': ('#4c6fff', .10, '#6b8cff', .10),
             'warn': ('#b7791f', .12, '#f5b84b', .12), 'bad': ('#d23c3c', .08, '#ff6b6b', .11)}
    for k, (lt, la, dt, da) in tints.items():
        lr = ratio(rgb(light[k]), over(rgb(lt), la, WHITE))
        dr = ratio(rgb(dark[k]), over(rgb(dt), da, DARK_PANEL))
        check('%s chip ≥ 4.5 : 1 (light %.2f, dark %.2f)' % (k, lr, dr), lr >= 4.5 and dr >= 4.5)
check('the chips use the inks', '.wo-chip{color:var(--indigoInk)}.wo-chip.issued{color:var(--goodInk)}.wo-chip.cancelled{color:var(--badInk)}' in wo
      and '.wo-signchip{color:var(--goodInk)}' in wo)
check('Request: status chips and day headings use readable inks', '.tr-status.new{color:var(--indigoInk)}.tr-status.done{color:var(--downInk)}' in tr
      and '.tr-group{color:var(--muted)}' in tr)

nc = read('bm_notify.css')
badge = re.search(r'\.bmn-n\{[^}]*background:(#\w{6});color:#fff', nc)
check('the notification count: white on a darker orange ≥ 4.5 : 1', badge and ratio(WHITE, rgb(badge.group(1))) >= 4.5, badge and badge.group(1))

v1c = read('bm_v1c_design.css')
light_ink3 = re.findall(r'--v-ink3:(#\w{6})', v1c)
check('muted text (light) ≥ 4.5 : 1 on the page background', '#5a6e91' in light_ink3 and ratio(rgb('#5a6e91'), PAGE) >= 4.5)
check('the footer line takes the footer\'s muted ink', 'body footer.footer span{color:inherit!important}' in v1c)
check('LIVE mark readable (light)', '.bmq-live{color:#0b7a4b!important}' in v1c and ratio(rgb('#0b7a4b'), WHITE) >= 4.5)
g = re.search(r'background-image:linear-gradient\(110deg,(#\w{6}) 0%,(#\w{6}) 62%,(#\w{6}) 130%\)!important;background-color:#087a67', v1c)
check('primary buttons: white text ≥ 4.5 : 1 on every stop of the gradient',
      g and all(ratio(WHITE, rgb(c)) >= 4.5 for c in g.groups()), g and g.groups())
check('older pages: small labels take the muted ink (Master List, Supplier Quotes, Table, Packing)',
      '#masterListView :is(.ml-stats span,.ml-category em,.ml-search>span,#mlDescription)' in v1c and '#supplierWorkflowView .sw-snapshot>button>span' in v1c
      and '.featurepanel p.feature-sub{color:var(--v-ink3)!important}' in v1c and '#packingView .pk-eyebrow{color:#08735f!important}' in v1c
      and ratio(rgb('#08735f'), WHITE) >= 4.5)
idx = read('index.html')
check('fresh tokens for the changed styles', re.search(r'bm_v1c_design\.css\?v=1C(4[7-9]|[5-9]\d)', idx) and re.search(r'bm_notify\.css\?v=1C(4[7-9]|[5-9]\d)', idx)
      and re.search(r"const V='1C(4[7-9]|[5-9]\d)'", read('workorder_view.js')) and re.search(r"const V='1C(4[7-9]|[5-9]\d)'", read('request_view.js')))
# ── Work Orders: issued over the last six months, and the hero on a phone ─────────────────────────────────────────
wj = read('workorders.js')
check('the hero shows issued work orders of the last six months (MYR value per month, issued only)',
      'function trendHtml(){' in wj and '${trendHtml()}' in wj and "if(o.status!=='Issued')continue;" in wj
      and "if((o.currency||'MYR')==='MYR'){m.value+=Number(o.total)||0;m.n++}else m.other++" in wj and 'role="img" aria-label="${esc(aria)}"' in wj)
check('the chart: thin bars with rounded tops on the baseline, the month under each, a tooltip per month',
      '.wo-trend path{fill:var(--accent)' in wo and '<title>${esc(tip)}</title>' in wj and 'Q${x},${y} ${x+r},${y}' in wj)
check('narrow screens: the hero figures and buttons fit the width', '@media (max-width:980px){.wo-hero-side{flex:1 1 100%;min-width:0;width:100%;align-items:stretch}' in wo)

log = (APP.parent / 'docs' / 'CHANGELOG_zh.txt').read_text(encoding='utf-8')
check('the changelog explains 1C47', '第 47 版（1C47）' in log and log.index('第 47 版') < log.index('第 46 版'))
check('the changelog explains 1C48 (the six-month chart)', '第 48 版（1C48）' in log and log.index('第 48 版') < log.index('第 47 版'))
check('Work Orders load the 1C48 files', re.search(r"const V='1C(4[8-9]|[5-9]\d)'", read('workorder_view.js')) and re.search(r'workorder_view\.js\?v=1C(4[8-9]|[5-9]\d)', idx))

print('V1C47 READABILITY TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
