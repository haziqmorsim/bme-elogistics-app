"""1C32: BoilerMech installs on a phone as an app (manifest, icons, service worker) and the hub has a phone layout."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
W = ROOT / 'web'
passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)

m = json.loads((W / 'manifest.webmanifest').read_text(encoding='utf-8'))
check('manifest: standalone app that opens the hub', m['display'] == 'standalone' and m['start_url'].startswith('/index.html') and m['scope'] == '/')
sizes = {(i['sizes'], i.get('purpose', 'any')) for i in m['icons']}
check('manifest: 192 and 512 icons, normal and maskable', {('192x192', 'any'), ('512x512', 'any'), ('512x512', 'maskable')} <= sizes)
for i in m['icons']:
    check('icon file exists ' + i['src'], (W / i['src'].lstrip('/')).is_file())
try:
    from PIL import Image
    for i in m['icons']:
        w, h = Image.open(W / i['src'].lstrip('/')).size
        check('icon size matches ' + i['src'], '%dx%d' % (w, h) == i['sizes'])
    check('apple touch icon 180 px, no transparency', Image.open(W / 'apple-touch-icon.png').size == (180, 180) and Image.open(W / 'apple-touch-icon.png').mode == 'RGB')
except ImportError:
    pass
views = re.findall(r'data-view="([a-z]+)"', (W / 'index.html').read_text(encoding='utf-8'))
# 1C49: "Ask Ollie" opens the assistant chat (view:chat) — the Ask AI page is gone
check('shortcuts open real views', all(re.fullmatch(r'/index\.html#open=view:([a-z]+)', s['url']) and s['url'].rsplit(':', 1)[1] in views + ['chat'] for s in m['shortcuts']), m['shortcuts'])

sw = (W / 'sw.js').read_text(encoding='utf-8')
code = re.sub(r'/\*.*?\*/|//[^\n]*', '', sw, flags=re.S)
# 1C39: only versioned scripts / styles / pictures of this build are kept — never /api/ answers, never a page
check('service worker never caches company data', "caches.match('/offline.html')" in sw and "!url.pathname.startsWith('/api/')" in code
      and "url.searchParams.has('v')" in code and 'excel_unified_records' in code and 'text\\/html' in code and '__BM_BUILD__' in code)
check('service worker only answers GET on this site', "req.method !== 'GET'" in sw and 'url.origin !== location.origin' in sw)
check('offline page needs no sign-in assets', 'app-icon-192.png' in (W / 'offline.html').read_text(encoding='utf-8'))

for name in ['index.html', 'login.html', 'register.html', 'forgot-password.html', 'accept-invite.html', 'profile.html']:
    s = (W / name).read_text(encoding='utf-8')
    check(name + ': manifest, icon, install script, safe areas', 'rel="manifest" href="/manifest.webmanifest"' in s and 'apple-touch-icon' in s
          and re.search(r'bm_pwa\.js\?v=1C(3[2-9]|[4-9]\d)', s) and 'viewport-fit=cover' in s and s.count('rel="manifest"') == 1)
idx = (W / 'index.html').read_text(encoding='utf-8')
check('phone layout loaded last in the hub', idx.rindex('bm_mobile.css?v=1C') > idx.rindex('left_nav.css') and re.search(r'bm_mobile\.css\?v=1C(3[2-9]|[4-9]\d)', idx))
for name in ['quotation_workbench.html', 'invoice_verification.html', 'quotation_packing_list.html']:
    check(name + ': phone layout', any(('bm_mobile_frame.css?v=' + v) in (W / name).read_text(encoding='utf-8') for v in ('1C32', '1C67')))   # 1C67: newer version
css = (W / 'bm_mobile.css').read_text(encoding='utf-8')
check('phone css only at phone width', css.count('@media (max-width:760px)') >= 1 and not re.search(r'^\s*[#.a-z][^@{}]*\{', css.split('@media', 1)[0], re.M))
check('bottom tab bar with short labels', 'bottom:0!important' in css and 'content:"Work orders"' in css and 'content:"Ask AI"' not in css and 'env(safe-area-inset-bottom' in css)
check('inputs 16px (no zoom on focus)', 'font-size:16px!important' in css and 'font-size:16px!important' in (W / 'bm_mobile_frame.css').read_text(encoding='utf-8'))
check('login keeps the shortcut through sign-in', 'view:[a-z]+)$' in (W / 'login.html').read_text(encoding='utf-8') and '.test(location.hash)?location.hash' in (W / 'login.html').read_text(encoding='utf-8'))
pwa = (W / 'bm_pwa.js').read_text(encoding='utf-8')
check('install card: Android prompt and iPhone tip, can be dismissed', 'beforeinstallprompt' in pwa and 'Add to Home Screen' in pwa and 'bm_install_hint_off_v1' in pwa)
check('shortcut opens only a view the account may use', ':not(.bm-access-denied):not([disabled])' in pwa)

srv = (ROOT / 'server.py').read_text(encoding='utf-8')
gate = srv[srv.index('def _auth_gate'):srv.index('user=self._current_user()', srv.index('def _auth_gate'))]
for f in ['/manifest.webmanifest', '/sw.js', '/bm_pwa.js', '/offline.html', '/app-icon-192.png', '/apple-touch-icon.png']:
    check('public before sign-in: ' + f, "'%s'" % f in gate)
check('index / data stay behind sign-in', "'/index.html'" not in gate and "'/bm_mobile.css'" not in gate)
check('manifest served with its type', "'.webmanifest':'application/manifest+json'" in srv and "'.webmanifest'))" in srv)
print(f'V1C32 MOBILE APP TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
