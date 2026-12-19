"""1C80 — Packing List rebuilt around drafts. A list is a draft until the cargo is packed and is saved again and again:
every earlier draft is kept (packing_drafts.py), the page says what changed package by package, a list can be marked
final, an earlier draft brought back. The page has two levels: all shipments (Shipments · Compare · Standards) and one
open list with its own bar and pages (Overview · Analysis · Packages · Combine · Containers · 3D view). Nothing follows
the scroll. Synthetic data only."""
import json
import os
import re
import sys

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


page, draft, css, photos, cb, board, view, srv = (read('web/packing_page.js'), read('web/packing_draft.js'), read('web/packing_list.css'), read('web/packing_photos.js'),
                                                  read('web/packing_combine.js'), read('web/packing_board.js'), read('web/packing_view.js'), read('server.py'))
alone = read('web/quotation_packing_list.html')

# ── two levels ─────────────────────────────────────────────────────────────
check('all shipments: Shipments · Compare · Standards; one open list: Overview · Analysis · Packages · Combine · Containers · 3D view',
      "const LIB=['shipments','compare','standards'],LIST=['draft','analysis','photos','combine','load','pack'];" in page
      and 'id="pkLibTabs"' in page and 'id="pkListTabs"' in page and all(('data-tab="%s"' % t) in page for t in ('draft', 'analysis', 'photos', 'combine', 'load', 'pack'))
      and '>Overview</button>' in page and '>Packages</button>' in page and ('>Containers</button>' in page or '>Load plan</button>' in page) and '>3D view</button>' in page)   # 1C82: Containers → Load plan
check('the open list has its own bar: back to all shipments, its name, which draft, packages / volume / weight / containers, Save as the next draft',
      'function listBar()' in page and 'class="pk-back" data-tab="shipments"' in page and 'pk-lb-nums' in page and 'Save as Draft ${no}' in page
      and "for(const [id,on] of [['#pkHero',!inList],['#pkRibbon',!inList],['#pkLibTabs',!inList],['#pkListBar',inList],['#pkListTabs',inList]])" in page)
check('… "Open list …" on the library level brings it back on the page it was left on', 'id="pkResume"' in page and 'lastListTab' in page)
check('the page is a plain column in the workspace (the fixed grid rows are gone), and its new files load — in the app and on its own',
      '#packingView .pk-app{display:flex;flex-direction:column' in css and "'packing_draft.js','packing_page.js'" in view and ('packing_list.css?v=1C8' in view or "Q('packing_list.css','1C8" in view)
      and re.search(r"const V='1C(8\d)';", view) and re.search(r'packing_view\.js\?v=1C8\d', read('web/index.html'))
      and re.search(r'packing_draft\.js\?v=1C8\d', alone) and re.search(r'packing_list\.css\?v=1C8\d', alone) and alone.index('packing_draft.js') < alone.index('packing_page.js'))
check('nothing follows the scroll: the tabs, the 3D totals bar, the table heads and the selection bar stay where they are',
      '.pk-app .pk-tabs,.pk-app .pkb-bar,.pk-app .pk-selbar,.pk-app .pk-table th,.pk-app .pk-table tfoot td,.pk-app .pkb-sec>header{position:static!important' in css)
check('the Photos button on every Shipments row is gone (photos are on the Packages page of the list)', 'pk-photobtn' not in page and 'data-photos=' not in page)
check('English only in the new files', not re.search('[一-鿿]', draft + css + read('backend/packing_drafts.py')))

# ── drafts: kept, compared, final, brought back ────────────────────────────
import packing_drafts as D  # noqa: E402


def P(id, n, L, W, H, kg, items, desc='CASE'):
    return {'id': id, 'n': n, 'L': L, 'W': W, 'H': H, 'kgEach': kg, 'desc': desc, 'sec': 'FITTINGS', 'items': [{'desc': d, 'qty': q, 'uom': u} for d, q, u in items]}


v1 = [P('G-01', 1, 1, 1, 1, 100, [('BOLT M12', 10, 'PCS')]), P('G-02', 1, 1.2, 1, 1, 200, [('NUT M12', 50, 'PCS')]), P('G-03', 2, 1, 1, 1, 150, [('WASHER', 5, 'PCS')]),
      P('G-04', 1, 2, 1, 1, 300, [('FLANGE 2"', 4, 'PCS')])]
# the next draft: a package put in first (every number after it moves), G-03 with fewer pieces, G-04 gone
v2 = [P('G-01', 1, 0.8, 0.6, 0.5, 60, [('GASKET', 20, 'PCS')]), P('G-02', 1, 1, 1, 1, 100, [('BOLT M12', 10, 'PCS')]), P('G-03', 1, 1.2, 1, 1, 200, [('NUT M12', 50, 'PCS')]),
      P('G-04', 2, 1, 1, 1, 150, [('WASHER', 4, 'PCS')])]
d = D.diff(v1, v2)
kinds = {r['id']: r['kind'] for r in d['rows']}
check('what changed between two drafts, package by package: a package whose number moved but nothing else is "renumbered", not changed',
      d['count'] == {'added': 1, 'removed': 1, 'changed': 1, 'renumbered': 2} and kinds.get('G-02') == 'renumbered' and kinds.get('G-03') == 'renumbered', (d['count'], kinds))
ch = [r for r in d['rows'] if r['kind'] == 'changed'][0]
check('… a package that moved to another number AND changed is still that package: "was G-03 · WASHER: 5 → 4 PCS" (not one taken off and one added)',
      ch['id'] == 'G-04' and ch.get('was') == 'G-03' and ch['what'][0] == 'was G-03' and any('WASHER: 5 → 4 PCS' in w for w in ch['what']), ch)
check('… an added one says its size and weight, a removed one what it was',
      [r for r in d['rows'] if r['kind'] == 'added'][0]['now']['dims'] == [0.8, 0.6, 0.5]
      and [(r['id'], r['before']['dims']) for r in d['rows'] if r['kind'] == 'removed'] == [('G-04', [2.0, 1.0, 1.0])], d['rows'])
check('… and what it does to the totals: packages, m³, kg — before and now', d['before']['packages'] == 5 and d['now']['packages'] == 5
      and abs(d['before']['cbm'] - 6.2) < 1e-6 and abs(d['now']['cbm'] - 4.44) < 1e-6, (d['before'], d['now']))
check('the same rows again are the same draft (no new draft is made); another order is not the same', D.same(v1, json.loads(json.dumps(v1))) and not D.same(v1, v1[::-1])
      and D.diff(v1, v1[::-1])['count'] == {'added': 0, 'removed': 0, 'changed': 0, 'renumbered': 0} and D.diff(v1, v1[::-1])['reordered'])
bad = []
for v in (None, 'x', [None, 1, 'a', {}], [{'id': None, 'n': 'x', 'L': float('inf'), 'items': 'no'}], [{'id': {'a': 1}, 'items': [None, {'desc': None}, {'desc': 'A', 'qty': float('nan')}]}]):
    try:
        json.dumps(D.diff(v, v1), allow_nan=False)
        json.dumps(D.diff(v1, v), allow_nan=False)
        D.totals(v)
    except Exception as e:  # noqa: BLE001
        bad.append((repr(v)[:40], type(e).__name__, str(e)[:80]))
check('odd rows (nothing, words for numbers, infinity) never break the comparison', not bad, bad)

if os.environ.get('BM_V157A_DB_TESTS') == '1' and os.environ.get('BM_TEST_SQLITE') and 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', ''):
    import gc
    import time
    import packing_history as H

    def _calm(fn):          # the test database is one sqlite file without a busy wait: a read that is still writing its
        def run(*a, **k):   # snapshot (snapshots.py) locks the next write for a moment — wait and try again
            for n in range(40):
                try:
                    r = fn(*a, **k)
                    gc.collect()
                    return r
                except Exception as e:  # noqa: BLE001
                    if 'database is locked' not in str(e) or n == 39:
                        raise
                    gc.collect()
                    time.sleep(0.25)
        return run
    for _m, _n in ((H, 'list_saved'), (H, 'save'), (H, 'delete'), (D, 'overview'), (D, 'states'), (D, 'compare_upload'), (D, 'set_status'), (D, 'restore')):
        setattr(_m, _n, _calm(getattr(_m, _n)))
    usr = {'id': 2, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'manager@boilermech.test'}
    label = 'PB8080 Example drafts'
    for old in [x for x in H.list_saved() if x['label'] in (label, 'PB8081 Example other')]:
        H.delete(old['id'], usr)
    r1 = H.save({'label': label, 'file': 'draft_a.xlsx', 'info': {'project': 'PB8080'}, 'packages': v1}, usr)
    check('a list saved for the first time is Draft 1, nothing kept before it', r1.get('draft') is None and not r1['replaced'] and D.overview(r1['id'])['no'] == 1 and D.overview(r1['id'])['drafts'] == [])
    r1b = H.save({'label': label, 'file': 'draft_a.xlsx', 'info': {'project': 'PB8080'}, 'packages': v1}, usr)
    check('… saved again with the same packages: still Draft 1', r1b.get('draft') is None and D.overview(r1['id'])['no'] == 1)
    up = D.compare_upload(r1['id'], v2)
    check('a list just read from a file is compared with the saved one before it is saved (nothing changes)',
          up['no'] == 1 and up['changes']['count']['added'] == 1 and not up['identical'] and D.overview(r1['id'])['no'] == 1 and D.compare_upload(r1['id'], v1)['identical'])
    r2 = H.save({'label': 'PB8080 read from another file', 'file': 'draft_b.xlsx', 'info': {'project': 'PB8080'}, 'packages': v2}, usr, as_label=label)
    o2 = D.overview(r1['id'])
    check('saved as the next draft of that list (under its name, whatever the file was called): Draft 2; Draft 1 is kept with its totals, who and when',
          r2['id'] == r1['id'] and r2['label'] == label and r2['draft'] == 2 and o2['no'] == 2 and [k['no'] for k in o2['drafts']] == [1]
          and o2['drafts'][0]['totals'].get('packages') == 5 and o2['drafts'][0]['savedBy'] and o2['against'] == 1 and o2['changes']['count']['renumbered'] == 2, o2)
    check('… the list of saved shipments says which draft each is', D.states().get(r1['id'], {}).get('no') == 2)
    f = D.set_status(r1['id'], 'final', usr)
    check('marked final by hand', f['status'] == 'final' and D.overview(r1['id'])['status'] == 'final' and D.states()[r1['id']]['status'] == 'final')
    r3 = D.restore(r1['id'], 1, usr)
    o3 = D.overview(r1['id'])
    check('an earlier draft brought back becomes the next draft (Draft 3 = the rows of Draft 1); today\'s rows are kept as Draft 2; saved after "final", it is a draft again and says so',
          r3['no'] == 3 and o3['no'] == 3 and [k['no'] for k in o3['drafts']] == [2, 1] and o3['status'] == 'draft' and o3['reopened']
          and D.diff(v1, [x for x in H.list_saved(with_packages=True) if x['id'] == r1['id']][0]['packages'])['count'] == {'added': 0, 'removed': 0, 'changed': 0, 'renumbered': 0}, o3)
    try:
        D.restore(r1['id'], 99, usr)
        ok = False
    except KeyError:
        ok = True
    try:
        D.overview('not-an-id')
        ok = False
    except D.DraftError:
        pass
    check('a draft that is not kept, or a list that is not there, is refused with a reason', ok)
    H.delete(r1['id'], usr)
    try:
        D.overview(r1['id'])
        gone = False
    except KeyError:
        gone = True
    check('deleting the list takes its drafts with it', gone and r1['id'] not in D.states())

check('the server: the drafts of a list, a comparison before saving (view level — it changes nothing), final / draft, bring back; a save can name the list it is the next draft of',
      all(u in srv for u in ("'/api/quotation-board/packing-list/drafts'", "/api/quotation-board/packing-list/drafts/diff", "/api/quotation-board/packing-list/drafts/status",
                             "/api/quotation-board/packing-list/drafts/restore"))
      and "if url=='/api/quotation-board/packing-list/drafts/diff' and method=='POST':level='view'" in srv and 'as_label=as_label' in srv)

# ── the pages ──────────────────────────────────────────────────────────────
check('Overview: which draft (or "Read from the file — not saved yet"), upload the next draft, mark final; what changed since the draft before; what to do on this draft; the drafts kept',
      all(x in draft for x in ('Upload ${fin?\'a new\':\'the next\'} draft', 'data-pkd-status', 'What changed since Draft ${data.against}', 'On this draft', 'Drafts kept', 'data-pkd-restore',
                               'What changes against Draft ${data.no} of', 'data-pkd-next', 'A new list (not a draft of a saved one)')))
check('… a list read from a file is offered as the next draft of the saved list with the same name, else of the same project, else the one chosen',
      'function continues(x)' in page and 'const projOf=' in page and "body:as?{list:slim(x),as}:{list:slim(x)}" in page and 'Saved as Draft ${d.draft} of ${d.label}' in page)
check('Packages (the list as on the sheet, with its photos): a note beside a package — new or changed on this draft, can go into another, emptied by the plan — and filters for them; a list not saved yet shows its packages too',
      'function pkgMarks(x)' in page and "add(r.at,'new','New on this draft')" in page and "'Can go into '+st.hostId" in page and 'class="pkp-mark ${m.k}"' in photos
      and "['chg',`New or changed ${nChg}`]" in photos and "['cmb',`Can combine ${nCmb}`]" in photos and 'Photos are kept once the list is saved.' in photos)
check('Combine: each step in one line, how it was worked out folded away; the containers in one line with a link',
      '<details class="pkc-work"><summary>How it was worked out</summary>' in cb and 'class="pkc-line"' in cb and 'data-pkc-go="load"' in cb)
check('Containers: a page of its own (the estimate, as it is and after combining), and "What ships later" opened on demand — the containers are counted without what is held back',
      'function renderLoad(host,c)' in cb and 'renderLoad' in page and 'function laterHtml()' in page and 'function laterIdx()' in page and 'data-latertoggle' in page
      and 'const hold=later instanceof Set?later:new Set();' in cb and 'How this is estimated' in cb)
check('3D view: the AI suggestions open on demand (Combine is their page)', re.search(r"lay:new Map\(\),ai:false,aiAll:false,edit:null,move:null,adding:false,dirty:false,saved:!!x\.plan", board) is not None
      and '<h2>3D view</h2>' in board)
check('Standards and Compare: one part at a time, with a small switch', "let stdView='methods';" in page and 'data-stdview=' in page and 'data-cmpview=' in page and '.pk-app .pk-subnav' in css)
check('Shipments: no Draft column (1C81: taken off — the draft shows on the list itself)', '<th>Draft</th>' not in page and "DST[h.id]||{no:1,status:'draft'}" not in page and 'colspan="11"' not in page)

# ── the rest of 1C80: Compare tab, Lorry Quotes, Jobs, Journey 3D, the opening film, one look for the whole system ──
check('Shipments: ticking two lists opens the Compare page too (it stayed grey until the button in the bar was pressed)',
      'function pickedIds(){return history.filter(h=>pick.has(h.id)).map(h=>h.id)}' in page and "ct.disabled=!c&&np<2" in page
      and "if(t.dataset.tab==='compare'){const ids=pickedIds();if(ids.length>=2&&ids.join(',')!==cmpFor)return compare()}" in page
      and "t.checked?pick.add(t.dataset.pick):pick.delete(t.dataset.pick);tabState();return render()" in page)

lq, lqc = read('web/lorry_quotes.js'), read('web/lorry_quotes.css')
check('Lorry Quotes: Compare as cards or as one table (the choice is remembered); the search is one box, not a box in a box',
      "CVIEW_KEY='bm.lq.cview'" in lq and 'function tableCard(' in lq and 'data-lq-cview' in lq and '.lq-tblcard' in lqc and re.search(r"const V='1C(8\d)';", read('web/lorry_view.js')))   # 1C83: or later

wb, jd, jc = read('web/quotation_workbench.html'), read('web/job_dashboard.js'), read('web/jobs_1c80.css')
check('Jobs: a calm "Open" on every row, the job page head in one band, and the overview charts redraw when their box gets its width',
      'jobs_1c80.css' in wb and wb.index('jobs_1c80.css') > wb.index('jobs_1c69.css') and '.quotation-row-actions button.primary' in jc and '#quoteEditor .editor-head' in jc
      and 'ResizeObserver' in jd and 'job_dashboard.js?v=1C80' in wb)

jf, jfc, idx = read('web/journey_flow3d.js'), read('web/journey_flow3d.css'), read('web/index.html')
check('Journey 3D: the islands stand in two rows (bigger, closer), the front row is named in front of its island, the back row above',
      'const SPACING=11.6,DEPTH=8.6;' in jf and "const z=(i%2?-1:1)*DEPTH+Math.sin(i*.9)*1.1" in jf and "lab.className='bmf-label'+(front&&!st.port?' below':'')" in jf
      and '.bmf-label.below' in jfc and 'journey_flow3d.js?v=1C80' in idx and 'journey_flow3d.css?v=1C80' in idx)
check('… the name card is really filled in (a comment on the same line once swallowed it and the whole scene stopped)',
      re.search(r'^\s*lab\.innerHTML=`<div class="bmf-card"', jf, re.M) is not None and not re.search(r'//[^\n]*lab\.innerHTML=', jf))
check('… on a tall screen the two rows are a left and a right column and every name sits over its own island',
      "if(st.port!==port){st.port=port;for(const s of st.stations)if(s.label&&s.front)s.label.el.classList.toggle('below',!port)}" in jf
      and "()=>(front&&!st.port)?[pts[i][0],.2,pts[i][2]+7.6]:[pts[i][0],10.2,pts[i][2]]" in jf)
check('… the camera buttons are a column at the right edge and the wash behind the headline stays in its corner (neither covers an island)',
      '@media (min-width:761px){.bmf-pad{left:auto;right:22px;bottom:auto;top:112px;flex-direction:column' in jfc
      and '.bmf:not(.touring) .bmf-vignette{background:radial-gradient(120% 90% at 55% 60%' in jfc)

ic, dio = read('web/bm_intro.css'), read('web/bm3d_diorama.js')
check('opening film: a clear morning — natural colour (1C88: calmer, sharp, no lens blur), deeper shadows, a green land and a cobalt sea (it was a white model under a white sky)',
      "grade:{exposure:1.03,contrast:1.12,sat:1.02" in dio and "shadow:{center:null,radius:170,size:2048,bias:.0011,strength:.74}" in dio and "paper:'#dde5d6'" in dio
      and "deep:'#1f4f9e',shallow:'#3f78d6'" in dio and "tilt:0," in dio and bool(re.search(r'bm3d_diorama\.js\?v=1C8\d', idx)))
check('… its words sit on one glass card and the chapters are a route along the bottom; no white wash over the picture',
      '#bmIntro.day .bmi-stage{left:clamp(16px,3.4vw,48px)' in ic and 'backdrop-filter:blur(18px) saturate(1.5)' in ic and '#bmIntro.day .bmi-index{left:clamp(16px,3.4vw,48px);right:clamp(16px,3.4vw,48px)' in ic
      and '#bmIntro.day .bmi-index button{flex:1 1 0' in ic and '#bmIntro.day .bmi-aurora{display:none}' in ic and '#bmIntro.day .bmi-title em{display:block}' in ic
      and 'bm_intro.css?v=1C80' in idx)
check('… on a phone the card spans the width and the chapters are a row of bars under it',
      '@media (max-width:820px){#bmIntro.day .bmi-stage{left:12px;right:12px;bottom:46px' in ic and '#bmIntro.day .bmi-index button .l{display:none}' in ic)

hub, pages = read('web/bm_v1c_design.css'), read('web/bm_v1c_pages.css')
check('one look for the whole system: every page title the same size (34 px; they ran from 32 to 50)',
      'body .workspace-heading h2,\nhtml[data-bm-skin]:not(#v1c):not(#v1c):not(#t80) body .main :is(.iw-intro,.sw-hero,.ai-hero,.analytics-hero) :is(h1,h2){font-size:34px!important' in hub
      and '.bm-mhead-t h1{font-size:34px!important' in pages and '.lq-app .lq-top h1{font-size:34px' in lqc and '#packingView .pk-title h1{font-size:34px' in css)
check('… and one main button: the same green in the hub, Jobs, Lorry Quotes and Packing List (white on it passes AA)',
      hub.count('background-image:linear-gradient(180deg,#3c71df,#3166d7)!important') == 1 and 'button.primary:not(.quotation-row-actions *){background:linear-gradient(180deg,#3c71df,#3166d7)!important' in pages
      and 'html:not([data-theme="dark"]) .lq-app .lq-primary{background:linear-gradient(180deg,#3c71df,#3166d7)' in lqc)


def _lum(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


check('… white on both ends of that fill is at least 4.5 : 1', 1.05 / (_lum('#3c71df') + .05) >= 4.5 and 1.05 / (_lum('#3166d7') + .05) >= 4.5,
      (1.05 / (_lum('#3c71df') + .05), 1.05 / (_lum('#3166d7') + .05)))
for f in ('bm_v1c_design.css', 'bm_v1c_pages.css'):
    check('the design layers are picked up afresh: ' + f, all((f + '?v=1C80') in read('web/' + h) for h in (('index.html',) if f.endswith('design.css') else ('quotation_workbench.html', 'invoice_verification.html'))))
check('English only in what 1C80 added to the film, the Journey and the design layers', not re.search('[一-鿿]', ic + jfc + jc + lqc + hub[hub.index('1C80 · tidy'):] + pages[pages.index('1C80 · tidy'):]))

eng = read('web/bm3d.js')
check('3D engine: when the quality or resolution steps down (or the window is re-sized) the emptied canvas is drawn again at once (it went black until the next frame)',
      'this._cleared=false;this._perfCheck(dt);this._govern(ts);if(this._cleared){this._cleared=false;try{this.renderFrame()}catch(e){}}' in eng and 'this._fboSize=null;this._cleared=true}' in eng
      and all(re.search(r'bm3d\.js\?v=1C8\d\b', read('web/' + h)) for h in ('index.html', 'login.html', 'register.html', 'forgot-password.html', 'quotation_packing_list.html')))

print('%d checks passed' % passed)
