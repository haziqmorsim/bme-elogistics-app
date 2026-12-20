# 1C88 — the Cobalt design: one palette (from the logo) in a light and a dark theme, one primary button, the teal accents
# turned cobalt at the same brightness, a real light theme for the AI check, the Insights map in one hue, the Journey and
# the opening film sharp (no lens blur). Reads the source files only (no database, no network).
import os, re, sys, colorsys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
W = os.path.join(ROOT, 'web')
passed = failed = 0


def check(name, cond, info=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', info)


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


# ── the design layer: generated, loaded last everywhere, public before sign-in, the font bundled ──────────────────────────
cob = read('web/bm_cobalt.css')
check('the design layer has both palettes', '--c-canvas:#eef1f5' in cob and '--c-canvas:#0a1222' in cob and '--c-cobalt:#1d4fb8' in cob and '--c-cobalt:#7aa2ff' in cob)
check('… and outranks the older layers (five ids)', cob.count('html:not(#c8a):not(#c8b):not(#c8c):not(#c8d):not(#c8e)') > 100)
pages = ['index.html', 'quotation_workbench.html', 'invoice_verification.html', 'quotation_packing_list.html', 'profile.html', 'admin.html',
         'supplier_form.html', 'driver.html', 'login.html', 'register.html', 'forgot-password.html', 'accept-invite.html']
for pg in pages:
    links = re.findall(r'<link rel="stylesheet" href="([^"?]+)', read('web/' + pg))
    last = [l.lstrip('/') for l in links if 'bm_cobalt_vx' not in l]
    check(pg + ' loads the design layer last', last and last[-1] == 'bm_cobalt.css', links[-3:])
vx_pages = [pg for pg in pages if 'bm_cobalt_vx.css' in read('web/' + pg)]
check('the AI check light sheet is on the AI check page only', vx_pages == ['invoice_verification.html'], vx_pages)
srv = read('server.py')
check('sign-in pages can load the layer and the font before sign-in', all("'/%s'" % f in srv for f in ('bm_cobalt.css', 'barlow-400.woff2', 'barlow-600.woff2', 'barlow-ext-700.woff2')))
check('the font files and their licence ship with the app', all(os.path.exists(os.path.join(W, f)) for f in
      ('barlow-400.woff2', 'barlow-500.woff2', 'barlow-600.woff2', 'barlow-700.woff2', 'barlow-ext-400.woff2', 'barlow-ext-700.woff2', 'barlow-OFL.txt')))
check('… declared with font-display swap and their unicode ranges', cob.count('@font-face') == 8 and cob.count('font-display:swap') == 8 and 'unicode-range' in cob)
check('no tracked capitals, no gradient headline text', 'text-transform:none!important;letter-spacing:normal!important' in cob and '-webkit-text-fill-color:var(--c-ink)!important' in cob)

# ── no teal left: every teal / cyan / sky accent in the stylesheets and page styles became cobalt ─────────────────────────
def oklch(r, g, b):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    r, g, b = lin(r), lin(g), lin(b)
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    L = .2104542553 * l + .793617785 * m - .0040720468 * s
    A = 1.9779984951 * l - 2.428592205 * m + .4505937099 * s
    B = .0259040371 * l + .7827717662 * m - .808675766 * s
    import math
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360

teal = []
HEX = re.compile(r'(?<![\w&])#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b(?![0-9a-fA-F])')
for f in sorted(os.listdir(W)):
    if f.endswith('.css'):
        texts = [read('web/' + f)]
    elif f.endswith('.html'):
        t = read('web/' + f)
        texts = re.findall(r'<style[^>]*>(.*?)</style>', t, re.S) + re.findall(r'\sstyle="([^"]*)"', t)
    else:
        continue
    for t in texts:
        for m in HEX.finditer(t):
            h = m.group(1)
            h = ''.join(c * 2 for c in h) if len(h) == 3 else h
            L, C, hue = oklch(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
            if C >= .03 and 170 <= hue < 250 and h.lower() not in ('00b894', '00a888'):   # the chart palette's green is data, not an accent
                teal.append(f + ' #' + h)
check('no teal, cyan or sky accent left in any stylesheet or page style', not teal, teal[:6])
# the recolour kept each colour's brightness: a white label on the old darkest teal buttons still reads at 4.5 : 1
def lum(hx):
    def ch(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return .2126 * ch(hx[0:2]) + .7152 * ch(hx[2:4]) + .0722 * ch(hx[4:6])
lq = read('web/lorry_quotes.css')
mm = re.search(r'\.lq-primary\{background:linear-gradient\(180deg,#(\w{6}),#(\w{6})\)', lq)
check('the recolour keeps contrast (white on the old primary fill, both ends)', mm and all(1.05 / (lum(x) + .05) >= 4.5 for x in mm.groups()), mm and mm.groups())

# ── one primary button; status chips; the job sheet's supplier colours; quiet dark tables ──────────────────────────────────
check('one primary button everywhere (and a disabled look)', all(s in cob for s in ('.wo-btn.primary', '.pk-btn.pk-primary', '.lq-btn.lq-primary', '.dl-btn.dl-primary',
      '.iw-primary', '.sw-btn.primary', '.vx-btn.vx-btn-primary', 'background:var(--c-cobaltFill)!important')) and ':is(:disabled,[aria-disabled="true"])' in cob)
check('job statuses each have their colour in both themes', '.quotation-status:is(.status-finalized,.status-approved,.status-coo-reviewed){background:var(--c-goodSoft)' in cob
      and '.quotation-status:is(.status-manager-review,.status-coo-review,.status-upon-review){background:var(--c-warnSoft)' in cob)
check('supplier columns use the chart palette (blue, orange, green, amber)', '{--qs1:#257de0;--qs2:#f47230;--qs3:#00b894;--qs4:#f2a600}' in cob
      and "'#257de0','#f47230','#00b894','#f2a600'" in read('web/quote_dashboard.js'))
check('dark tables: one quiet stripe instead of the strong blue rows', 'tr:nth-child(even):not([class*="sel"])' in cob and 'color-mix(in srgb,var(--c-ink) 2.5%,transparent)' in cob)
check('dark shadows are navy, not black', 'rgba(0,0,0' not in cob)

# ── the AI check: a real light theme (no invert filter), its colour rules copied with lightness turned over ───────────────
vx = read('web/bm_cobalt_vx.css')
check('the AI check light theme switches the invert filter off', 'html[data-theme="light"]:not(#vxl):not(#vxm){filter:none!important' in vx
      and ':is(img,iframe,canvas,video,embed,object,.bmr-seal,.bmr-tag){filter:none!important}' in vx)
check('… every colour rule has its light copy (one specificity step for all)', vx.count('html[data-theme="light"]:not(#vxl)') > 600)
check('… and no plain gray or black in it', not re.search(r'rgba?\(\s*0\s*,\s*0\s*,\s*0\s*[,)]', vx))

# ── the Insights map: one hue for "how much", ink money, sentence-case words ───────────────────────────────────────────────
im = read('web/insights_map3d.js')
check('Insights map: no rainbow ramp left', 'BM3D.ramp(' not in im and 'function seqCol(k)' in im and "HEAT[st.theme]" in im)
check('… increase red, decrease cobalt (vs previous)', "lt?'#b4322a':'#ff7b72'" in im and "lt?'#1d4fb8':'#7aa2ff'" in im)
check('… words in sentence case, no "//" marks', all(s not in im for s in ('COST SCAN //', 'MALAYSIA + REGION', '// Cost overview', 'ACTIVE DESTINATIONS', 'FEE BY ROUTE'))
      and 'Malaysia and region' in im and '<small>Fee by route</small>' in im)
check('… money in ink, corner marks gone (layer)', '--amber:var(--c-ink)' in cob and '.bmm-card::before{content:none!important' in cob)

# ── 3D: sharp Journey, calm themes, the opening film without lens blur and with a dusk version ─────────────────────────────
wd, jf, e3 = read('web/bm3d_world.js'), read('web/journey_flow3d.js'), read('web/bm3d.js')
check('Journey: the calm model themes exist (light and dark)', 'model:{' in wd and 'modelNight:{' in wd and 'calm:true' in wd)
check('Journey: no film pass, no bloom, no glow in the calm themes', 'eng.theme.cine=null' in jf and "bloomK:0" in jf and 'if(theme.pbr&&!calm)' in jf)
check('Journey: sharp on high-density screens', 'dprMax:2' in jf and "this.dprMax=opt.dprMax||2" in e3)
check('engine: a scene may opt into the soft knee and a clay tint', 'G?(G.knee?2:1):0' in e3 and 'uniform vec4 uClay' in e3)
check('Journey on a phone: the words above the model', '#bmFlow.bmf{top:200px!important' in cob and 'target:[11,4,-.6]' in jf)
dio, intro, icss = read('web/bm3d_opening.js'), read('web/bm_intro.js'), read('web/bm_intro.css')   # 1C90: the opening film was made new
check('opening film: no tilt-shift blur, natural colour, a cobalt sea', "tilt:0," in dio and "sat:1," in dio and "deep:'#0a2f78'" in dio)
check('… a night version for the dark theme, with a dark card', 'dark:{theme:' in dio and "const P=dark?PAL.dark:PAL.light" in dio
      and "B.cine.opening(eng,{theme:th})" in intro and "classList.toggle('dusk'" in intro and '#bmIntro.dusk{' in icss and 'var(--op-plate)' in icss)
check('… rendered at full sharpness', "{dprMax:2,fov:16," in intro)

# ── words: sentence case where they were all capitals, English only in what changed ────────────────────────────────────────
idx = read('web/index.html')
check('labels in sentence case', 'Find your next insight' in idx and 'FIND YOUR NEXT INSIGHT' not in idx and 'Master categories' in read('web/master_list.js')
      and 'Secure sign-in' in read('web/login.html'))
cjk = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')
changed = ['web/bm_cobalt.css', 'web/bm_cobalt_vx.css', 'web/insights_map3d.js', 'web/journey_flow3d.js', 'web/bm3d_world.js', 'web/bm3d.js',
           'web/bm3d_opening.js', 'web/bm_intro.js', 'web/master_list.js', 'web/login.html']   # index.html keeps its fee-name patterns (提单, 电放 …) on purpose
check('English only in what changed', not any(cjk.search(read(p)) for p in changed), [p for p in changed if cjk.search(read(p))])
check('changelog explains round 88', '第 88 版' in read('../docs/CHANGELOG_zh.txt'))

print(f'test_v1c88.py: {passed} checks passed, {failed} failed')
sys.exit(1 if failed else 0)
