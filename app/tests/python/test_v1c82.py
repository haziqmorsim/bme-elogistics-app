"""1C82 — Packing List › Load plan: the lorries a draft needs, worked out from every package's size and weight and every
lorry's plate (BDM, BTM, BG1 …, the prime mover's BGK/BK), drawn in 3D with the weight on each axle and a high fence
where the lorry has one; the lorry types and their plate figures saved for everybody; the AI check corrects stacking
rules and gives tips; Combine shows each step in 3D; the Draft column of Shipments is gone; the film's ship is back at
sea. Synthetic data only (the lorry-type store is tested on the sqlite test database)."""
import json
import os
os.environ['BM_AI_ANSWER_CACHE'] = 'off'   # 1C85 (5): made-up AI answers are never kept between test runs
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:600]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


page, view, alone, srv = read('web/packing_page.js'), read('web/packing_view.js'), read('web/quotation_packing_list.html'), read('server.py')
lp, lpcss, l3d, c3d, comb = read('web/packing_loadplan.js'), read('web/packing_loadplan.css'), read('web/lorry_3d.js'), read('web/packing_combine3d.js'), read('web/packing_combine.js')

# ── the tab and the files ──
check('the tab is called Load plan', '>Load plan</button>' in page and '>Containers</button>' not in page)
check('… it draws the Load plan page, Containers stay inside it for sea freight', 'window.BMLoadPlanPage.render($(\'#pkLoadHost\'),lc)' in page and 'BMPackCombine.renderLoad(el.querySelector(\'.lp-cont\')' in lp)
check('… the 3D rests while the tab is hidden', "BMLoadPlanPage.active(false)" in page and "BMPackCombine.active(false)" in page)
for f in ('lorry_3d.js', 'packing_combine3d.js', 'packing_lorry.js', 'packing_loadplan.js'):
    check('the app loads ' + f, ("'%s'" % f) in view)
    check('the stand-alone page loads ' + f, re.search(re.escape('src="%s?v=' % f) + r'1C8[2-9]"', alone) is not None)   # 1C83: or later
check('the stand-alone page: every packing file on one version', len(set(re.findall(r'packing_[a-z0-9_]+\.(?:js|css)\?v=([A-Z0-9]+)', alone))) == 1)
check('the Load plan styles are loaded', re.search(r"packing_loadplan\.css(?:\?v=|'\+Q\('packing_loadplan\.css',')1C8[2-9]", view) and re.search(r'packing_loadplan\.css\?v=1C8[2-9]', alone))   # 1C83: or later
check('the Overview says the lorries too', 'BMLoadPlanPage.quick(x,p||null,laterIdx()' in page and 'function planOf(' in lp and "See the lorries in 3D" in read('web/packing_draft.js'))

# ── the page: plate figures, AI, stacking, fence, print ──
check('lorry types are read and saved for everybody', "fetch('/api/quotation-board/lorry-fleet'" in lp and "method:'POST'" in lp)
check('the plate fields: BDM, BTM, axles, prime mover BGK/BK, fence', all(s in lp for s in ("'BDM (gross)'", "'BTM (unladen)'", "'BGK (gross)'", "'BK (unladen)'", "'High fence'", "'Above the fence'")))
check('a wrong figure is refused before saving', 'const V=window.BMPackLorry.vehicle(t);if(V.problem){editErr=' in lp)
check('stacking rule per package: you > AI > from what it is', "b.ruleSrc='you'" in lp and "b.ruleSrc='AI'" in lp and "b.ruleSrc='rule'" in lp)
check('the AI check sends the plan and applies only rule changes', "ctx.api('/load-ai',{method:'POST',body})" in lp and 'S.ai={summary' in lp)
check('every lorry drawn at one scale', 'const V=l.V,k=' in lp and '640/Math.max(V.deckL,maxL||V.deckL)' in lp)   # 1C89: or upright on a phone, at one scale too
check('3D: names on the stacks, view buttons, replay, what was clicked', 'd.tags=l.stacks.map' in lp and 'data-lp-cam' in lp and 'data-lp-replay' in lp and 'function pickInfo(' in lp)
check('the fence: the plan, the 3D and the side panel', "class=\"lp-fl\"" in lp and "V.fenceH>0?'fence'" in read('web/packing_lorry.js') and 'function fenceSay(' in lp)
check('a printed load sheet with tick boxes and signatures', 'Load sheet — ' in lp and '&#9744;' in lp and 'Loaded by' in lp)
check('English only, nothing sticky', not re.search(r'[㐀-鿿]', lp + lpcss + c3d) and 'sticky' not in lpcss)

# ── the 3D lorry: axle loads, page colours, the app's .tag style kept out ──
check('lorry_3d: rear axles where the plate puts them', 'V.axleAt.map(a=>L-a)' in l3d)
check('… one label per axle group, under it', 'axles closer than 1.85 m share their load: one label for the group' in l3d)
check('… the page\'s colours and its own tag class', 'data.colors&&data.colors[' in l3d and "'lz3-ptag'" in l3d)
check('… names do not overlap (biggest first)', 'collide:true,prio:t.prio||0' in l3d)
check('… load mode without flying the camera', 'mode(m,fly){setMode(m,fly)}' in l3d)

# ── Combine in 3D ──
check('Combine: one 3D view for the page, kept across redraws', 'function mount3d(items)' in comb and 'slot.append(c3el)' in comb)
check('… Before / After', 'data-pkc-ph="before"' in comb and 'data-pkc-ph="after"' in comb)
check('… every step and every AI idea that checks out at once, ticked to show or hide — no text cards', 'data-pkc-tick=' in comb and 'data-pkc-tickall' in comb and 'data-pkc-ticknone' in comb and 'pkc-idea"' not in comb)
check('… each package drawn with its own items in their real shapes (packageInto), the guests laid into the host for "After"', 'SH().packageInto(' in c3d and 'guestItems' in c3d and 'noContents:o.empty' in c3d)
check('… one card per receiving package with its own 3D (a live viewer in the chosen card, a picture in each other)', 'data-pkc-card=' in comb and 'data-pkc-pv=' in comb and 'c3s.snapshot(' in comb and 'snapshot(s,p)' in c3d)
check('… every step and AI idea laid out item by item; an AI idea that does not fit is named, not drawn', 'function fitCheck(t)' in comb and 'do not fit' in comb and 'fitCheck({h:d.h,parts:d.gs.map(q=>({q}))})' in comb)   # 1C83: an idea may have several packages
check('… the engine runs, a frame never renders', 'eng.start();' in c3d and 'onFrame' not in c3d.split('function set(')[1].split('\n')[0])
shp = read('web/packing_shapes.js')
check('shapes: a tube bundle on bearers with bands, a drum in saddles, a case drawn open in Combine', "/BUNDLE/.test(kind)" in shp and 'saddles' in shp and 'o.open?' in shp)
lor = read('web/packing_lorry.js')
check('load plan: every package on a lorry — special trailers brought in for what no chosen type carries, a size estimated for a package the sheet gives none', "const SPECIAL=" in lor and 'c.auto=true' in lor and 'function estimate(x,bx,P,S)' in lp and 'lp-est' in lp)
check('load plan: more lorry sizes (1-ton, 3-ton, 12-wheeler, 45ft, lowbed 30ft, heavy-haul) and a trip cost index by size', all(("id:'%s'" % i) in lor for i in ('r10', 'r14', 'r28', 't45', 'lb30', 'hh')) and 'const costIdx=' in lor and ('r.score=r.cost+.25*unitCost' in lor or ('over=.25*unitCost' in lor and 'r.score=r.cost+over*r.lorries.length' in lor)))
check('load plan: what rides on top is strapped down in 3D; a bare or loose piece stays on the deck', 'ratchet straps' in l3d and "a bare piece, not in a crate" in lor)
check('combine: a package the numbers cannot judge is laid out item by item to prove a step', 'function laidOut(h,gs,R,open)' in comb and "id:'lo:'" not in comb or 'lo:' in comb)
check('load plan: nothing crushed, no stack that topples, stacked only where the deck is full', 'function bear(j)' in lor and '2.2*Math.min(s.L,s.W)' in lor and 'function settle(l)' in lor and 'function spread(lorries)' in lor)

# ── server ──
check('server: GET and POST lorry types, POST load AI (view level)', "url=='/api/quotation-board/lorry-fleet'" in srv and "url=='/api/quotation-board/packing-list/load-ai' and method=='POST':level='view'" in srv)

# ── the lorry-type store (test database) ──
import lorry_fleet as lf
import packing_load_ai as la

T = {'id': 'tx', 'name': 'Test lorry 24ft', 'kind': 'rigid', 'deckL': 7.3, 'deckW': 2.4, 'maxH': 2.5, 'gross': 21000, 'tare': 9000,
     'tareFront': .45, 'fenceH': 1.8, 'overFence': .4, 'axles': [{'name': 'BG1', 'limit': 6000, 'x': -1.1}, {'name': 'BG2', 'limit': 8000, 'x': 4.6}]}
c = lf.clean_type(T)
check('a type sent with no permit width and no cost index (0) is kept, a special one keeps both', lf.clean_type(dict(T, permitW=0, cost=0))['permitW'] == 0 and lf.clean_type(dict(T, special=True, permitW=3.5, cost=2.1))['permitW'] == 3.5 and lf.clean_type(dict(T, special=True, permitW=3.5, cost=2.1))['special'] is True)
check('a lorry type keeps its plate and its fence', c['gross'] == 21000 and c['tare'] == 9000 and c['fenceH'] == 1.8 and c['overFence'] == .4 and len(c['axles']) == 2, c)
for bad, why in ((dict(T, gross=8000), 'BDM'), (dict(T, fenceH=3), 'fence'), (dict(T, axles=[{'name': 'BG1', 'limit': 6000, 'x': -1.1}]), 'axle'), (dict(T, deckL='abc'), 'deck length')):
    try:
        lf.clean_type(bad)
        check('refused: ' + why, False)
    except lf.FleetError as e:
        check('refused with a reason: ' + why, why.lower() in str(e).lower(), str(e))
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    saved = lf.save([T, dict(T, id='ty', name='Second lorry')], None)
    got = lf.get()
    check('saved and read back for everybody', got['fleet'] and len(got['fleet']) == 2 and got['fleet'][0]['fenceH'] == 1.8 and got['savedAt'], got)
    try:
        lf.save([T, dict(T, id='tz')], None)
        check('two types with one name refused', False)
    except lf.FleetError:
        check('two types with one name refused', True)

# ── the AI check: only known packages, only real changes, only lorries that exist ──
body = {'label': 'PB1234', 'packages': [{'id': 'G-01', 'n': 1, 'type': 'CASE', 'sec': 'COMPRESSOR', 'desc': 'AIR COMPRESSOR', 'dims': [2, 1, 1.4], 'kg': 500, 'rule': 'top'},
                                       {'id': 'R-1 TO R-4', 'n': 4, 'type': 'CRATE', 'sec': 'REFRACTORY', 'desc': 'FIREBRICKS', 'dims': [1.3, 1.3, 1.2], 'kg': 1450, 'rule': 'stack'}],
        'lorries': [{'no': 1, 'type': '40ft trailer', 'kg': 6300, 'payMax': 24100, 'packages': ['G-01', 'R-1 TO R-4']}], 'left': [], 'bound': '1', 'fleet': 'x'}
cl = la.clean(body)
ans = json.dumps({'summary': 'One trailer.', 'handling': [{'id': 'G-01', 'rule': 'alone', 'why': 'skid'}, {'id': 'R-1 TO R-4 (2/4)', 'rule': 'stack', 'why': 'same'},
                                                          {'id': 'X-99', 'rule': 'top', 'why': 'unknown'}, {'id': 'G-01', 'rule': 'stack', 'why': 'twice'}],
                  'tips': [{'text': 'Chock the bricks.', 'lorries': [1, 7], 'packages': ['R-1 TO R-4 (1/4)', 'X-1']}]})
r = la.parse('Here: ' + ans, cl)
check('AI: a rule change for a known package is kept, the rest dropped', r['handling'] == [{'id': 'G-01', 'rule': 'alone', 'why': 'skid'}], r)
check('AI: tips point only at lorries and packages that exist', r['tips'][0]['lorries'] == [1] and r['tips'][0]['packages'] == ['R-1 TO R-4'], r)
try:
    la.parse('no json here', cl)
    check('an answer without a check is an error', False)
except la.LoadAIError:
    check('an answer without a check is an error', True)

# ── earlier asks in this version ──
check('Shipments: no Draft column', '<th>Draft</th>' not in page)
check('the film\'s ship sails from its berth with its wake (1C90: bm3d_opening.js)', re.search(r'\n\s*const v=T>T_SAIL\?V_SHIP\*\(1-Math\.exp\(-\(T-T_SAIL\)/2\.4\)\):0;wk\.mat\.opacity=', read('web/bm3d_opening.js')) is not None)

# ── Vercel: a smaller function (the OCR's unused network / archive libraries replaced by stand-ins) ──
top = os.path.dirname(ROOT)
lib = os.path.join(top, 'vercel_ocr', 'lib')
if os.path.isdir(lib):
    names = set(os.listdir(lib))
    check('OCR bundle: no ICU, OpenSSL, GnuTLS, Kerberos, libxml2', not names & {'libicudata.so.74', 'libicuuc.so.74', 'libcrypto.so.3', 'libgnutls.so.30', 'libkrb5.so.3', 'libxml2.so.2'}, sorted(names))
    check('… curl and archive are the small stand-ins, with their source', os.path.getsize(os.path.join(lib, 'libcurl.so.4')) < 100000 and os.path.getsize(os.path.join(lib, 'libarchive.so.13')) < 100000
          and os.path.isfile(os.path.join(top, 'vercel_ocr', 'stubs', 'curl.c')))
    if sys.platform.startswith('linux'):
        import subprocess
        try:
            from PIL import Image, ImageDraw, ImageFont
            im = Image.new('L', (900, 120), 255)
            try:
                f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 36)
            except Exception:
                f = ImageFont.load_default()
            ImageDraw.Draw(im).text((20, 30), 'INVOICE EXAMPLE HAULAGE 1,780.00', font=f, fill=0)
            png = os.path.join(tempfile.mkdtemp(), 'p.png'); im.save(png)
            out = subprocess.run(['/bin/sh', os.path.join(top, 'vercel_ocr', 'tesseract'), png, '-'], capture_output=True, text=True, env={}, timeout=120)
            check('… and still reads a page', 'EXAMPLE HAULAGE' in out.stdout and '1,780.00' in out.stdout, out.stdout + out.stderr[-200:])
        except ImportError:
            pass
vj = json.load(open(os.path.join(top, 'vercel.json')))
check('Vercel bundle leaves out the OCR stand-ins\' source and the PC-only files', all(x in vj['functions']['index.py']['excludeFiles'] for x in ('vercel_ocr/stubs/**', 'app/RUN_ALL_TESTS.py', 'app/*.bat')))

print('test_v1c82.py: %d checks passed' % passed)
