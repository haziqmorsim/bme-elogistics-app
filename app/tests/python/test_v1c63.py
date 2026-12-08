"""1C63: the photo / document list of a delivery by stage, changed per delivery (delete, add, rename, move, needed or
not) or made the standard list by a manager; files of any kind on any item; who added each file, wrote each time,
created and last changed each delivery. Synthetic data only; the database part runs only on the test database."""
import os
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


import deliveries as dl   # noqa: E402

# ── the list ───────────────────────────────────────────────────────────────────────────────────────────────────
st = dl.DEFAULT_STEPS
check('built-in list by stage: Documents at Planned, the old items where they belong', st[0]['key'] == 'docs' and st[0]['stage'] == 'Planned'
      and {x['key']: x['stage'] for x in st}['pod'] == 'Delivered' and {x['key']: x['stage'] for x in st}['front'] == 'Loaded')
check('old deliveries keep their keys (photos stay where they are)', {x['key'] for x in st} >= dl.STEP_KEYS)
check('without a list of its own a delivery uses the built-in one', dl.steps_of({}) is dl.DEFAULT_STEPS)
check('the photo count follows the list', dl.checklist({'photos': []})['total'] == 8
      and dl.checklist({'steps': [{'key': 'c_x1', 'label': 'Cargo', 'required': True, 'stage': 'Loaded'}], 'photos': [{'step': 'c_x1'}]}) == {'done': 1, 'total': 1, 'missing': []})
for bad, why in (([], 'empty'), ([{'key': 'A B', 'label': 'x'}], 'bad key'), ([{'key': 'a', 'label': ''}], 'no name'),
                 ([{'key': 'a', 'label': 'x'}, {'key': 'a', 'label': 'y'}], 'same key twice'), ([{'key': 'k%d' % i, 'label': 'x'} for i in range(41)], 'too many')):
    try:
        dl._clean_steps(bad)
        check('refused: ' + why, False)
    except ValueError:
        check('refused: ' + why, True)
c = dl._clean_steps([{'key': 'c_ab', 'label': '  Cargo on the lorry ', 'stage': 'Somewhere', 'required': 1, 'x': 'y'}])
check('an item is cleaned (unknown stage → Any time, extra fields dropped)', c == [{'key': 'c_ab', 'label': 'Cargo on the lorry', 'hint': '', 'required': True, 'stage': 'Any time'}], c)
n = dl._normalise({'steps': [{'key': 'arrival', 'label': 'Lorry', 'stage': 'At factory', 'required': True}]},
                  {'photos': [{'id': '1', 'step': 'pod'}, {'id': '2', 'step': 'arrival'}], 'stepNotes': {'pod': {'text': 'Signed'}}})
check('nothing is lost: files of a deleted item move to Other (added back), with where they came from',
      [p['step'] for p in n['photos']] == ['other', 'arrival'] and n['photos'][0]['fromStep'] == 'pod' and n['steps'][-1]['key'] == 'other', n['photos'])
check('… and its note too', n['stepNotes'].get('other', {}).get('text') == 'Signed DO / POD: Signed', n['stepNotes'])
check('back to the standard list with null', 'steps' not in dl._normalise({'steps': None}, {'steps': [{'key': 'a', 'label': 'A', 'stage': 'Planned'}]}))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    d = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'times': {'arrived': '2026-12-01T08:00'}}, usr)
    check('who wrote each time is kept', d['timesBy']['arrived']['by'] == 'User QA', d.get('timesBy'))
    own = [{'key': 'arrival', 'label': 'Lorry', 'required': True, 'stage': 'At factory'}, {'key': 'c_cargo', 'label': 'Cargo on the lorry', 'required': True, 'stage': 'Loaded'}]
    d2 = dl.save({'id': d['id'], 'updatedAt': d['updatedAt'], 'steps': own}, mgr)
    check('a list of its own, saved', [x['key'] for x in d2['steps']] == ['arrival', 'c_cargo'] and d2['checklist']['total'] == 2 if 'checklist' in d2 else [x['key'] for x in d2['steps']] == ['arrival', 'c_cargo'])
    check('history: photo list changed', d2['history'][-1]['what'] == 'Photo list changed', d2['history'][-1])
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (400, 200), 'white').save(buf, 'PDF')
    r = dl.add_photo(d['id'], buf.getvalue(), 'c_cargo', 'cargo.pdf', '', '', usr)
    check('a PDF on your own item; who added it kept', r['photo']['type'] == 'application/pdf' and r['photo']['by'] == 'User QA')
    try:
        dl.add_photo(d['id'], buf.getvalue(), 'pod', 'x.pdf', '', '', usr)
        check('a file for an item no longer on the list is refused', False)
    except ValueError:
        check('a file for an item no longer on the list is refused', True)
    s = [x for x in dl.list_deliveries() if x['id'] == d['id']][0]
    check('the list says who created and who changed it last', s['createdBy'] == 'User QA' and s['updatedBy'] == 'User QA' and s['createdAt'] and s['lastChange'] == 'Photo added', s)
    try:
        dl.set_team_steps(own, usr)
        check('only a manager or an admin sets the standard list', False)
    except PermissionError:
        check('only a manager or an admin sets the standard list', True)
    check('a manager sets the standard list', dl.set_team_steps(own, mgr) == dl._clean_steps(own))
    n2 = dl.save({'from': 'EXAMPLE TOWN'}, usr)
    check('new deliveries start with the standard list', [x['key'] for x in n2['steps']] == ['arrival', 'c_cargo'])
    check('the page is told the standard list', dl.options()['teamSteps'] == dl._clean_steps(own) and dl.options()['steps'] == dl._clean_steps(own))
    check('back to the built-in list', dl.set_team_steps(None, mgr) is None and dl.options()['steps'] == dl.DEFAULT_STEPS)
    for x in (d, n2):
        try:
            dl.delete(x['id'], mgr)
        except Exception:   # noqa: BLE001 — one has a file: it stays (Cancelled rule)
            pass

# ── the page ───────────────────────────────────────────────────────────────────────────────────────────────────
dj, dc = read('web/deliveries.js'), read('web/deliveries.css')
check('the files by stage, the stage it is in marked', 'const STAGE_NAMES=' in dj and "st===curStage?' now'" in dj)
check('every item takes photos or a PDF', 'accept="image/*,application/pdf" multiple' in dj and "canPdf" not in dj)
check('who added each file, wrote each time, created and changed the delivery', 'class="dl-by"' in dj and 'function whoTime' in dj and 'function whoLine' in dj and 'class="dl-who"' in dj)
check('a stage in the progress opens its files (mouse and keyboard)', 'data-stage-go=' in dj and 'function goStage' in dj and "(e.key==='Enter'||e.key===' ')){e.preventDefault();goStage" in dj)
check('customise: delete (asks when it has files), add, rename, what to take, stage, needed, move', all(x in dj for x in (
      'data-le-del=', 'data-le-add=', 'data-le-f="label"', 'data-le-f="hint"', 'data-le-f="stage"', 'data-le-f="required"', 'data-le-up=', 'data-le-down='))
      and 'will move to “Other”' in dj)
check('the list is saved with the rest of the form (nothing typed is lost)', "const before=d.steps;d.steps=L;" in dj and 'if(d.steps&&d.steps.length)body.steps=d.steps;' in dj)
check('a manager can make it the standard list; anyone can load the standard list', "'/api/deliveries/steps'" in dj and 'canStandard()' in dj and 'data-act="list-reset"' in dj)
check('leaving with the list open asks', "title:'Leave without saving the list?'" in dj)
check('new deliveries: the address shows the new one', "history.replaceState(null,'','#delivery/'+state.cur.id)" in dj)
check('the list download says who', "['Created by','createdBy']" in dj and "['Last change by','updatedBy']" in dj)
check('phone: the list editing fits (16 px fields, Save at hand)', '.dl-le-fields input{font-size:16px}' in dc and '.dl-le-foot{bottom:calc(var(--bm-tabbar-h' in dc)
check('the standard list endpoint (managers / admins; 403 otherwise)', "url=='/api/deliveries/steps'" in read('server.py') and 'except PermissionError as exc:return self.respond(403' in read('server.py'))
check('fresh files', "const V='1C63'" in read('web/delivery_view.js') and 'delivery_view.js?v=1C63' in read('web/index.html'))
check('no invalid font shorthand', not re.search(r'font:[^;{}]*\binherit\s*[;}]', dc.split('1C63')[-1].replace('font:inherit', '')))
nav, navcss, idx = read('web/left_nav.js'), read('web/bm_nav_1c50.css'), read('web/index.html')
check('rail: WORKSPACE / DATA / TOOLS headings fold and unfold right there (a small heading button when open)', 'pointer-events:auto!important;cursor:pointer;opacity:.72' in navcss
      and '.bm-nav-group-head[aria-expanded="true"]:first-child:not([hidden]){visibility:visible!important' in navcss and "' — click to fold':' — click to show its pages'" in nav)
check('rail: Procurement / Shipping fold with one click (no menu), no page counts on the tiles', "h.addEventListener('click',()=>setSub(k,!subPrefs[k]))" in nav
      and 'openFly' not in nav and 'data-count' not in nav + navcss and '.bm-nav-fly' not in navcss)
check('fresh menu files', 'left_nav.js?v=1C63' in idx and 'bm_nav_1c50.css?v=1C63' in idx)
check('English only', not re.search(r'[\u4e00-\u9fff]', dj + nav))

wo, woc = read('web/workorders.js'), read('web/workorders.css')
check('Work Orders: the list first, the form on its own page (header hidden while a work order is open)', "<div class=\"wo-body ${W.cur?'detail-open':''}\">" in wo
      and '.wo-body.detail-open .wo-list,.wo-body:not(.detail-open) .wo-detail{display:none}' in woc and '.wo-app:has(.wo-body.detail-open) :is(.wo-hero,.wo-banner){display:none}' in woc and 'mobileDetail' not in wo)
check('Work Orders: Create work order; back goes to the list', '<span>Create work order</span>' in wo and "if(a==='back'){if(!(await leaveOk()))return;W.cur=null;" in wo)
check('Work Orders list: columns and the actions on each row (edit, duplicate, print, delete a draft / cancel an issued one)', 'class="wo-row-head" role="row"' in wo
      and all('data-lact="%s"' % x in wo for x in ('edit', 'dup', 'print')) and "neverIssued(o)?['del','Delete the draft',I.trash]:o.status!=='Cancelled'?['del','Cancel this work order (it is kept)',I.ban]:null" in wo
      and "'/cancel',{method:'POST',body:{reason:r.trim()}}" in wo)
check('Work Orders list: who made it and who changed it last', 'function whoRows(o)' in wo and "'createdBy': p.get('createdBy')" in read('backend/workorders.py') and "INDEX_KEY = 'work_orders_index_1c63'" in read('backend/workorders.py'))
check('Work Orders: choosing a known supplier keeps the cursor (what you type next is not lost)', 'setTimeout(renderKeep,0)' in wo and 'function renderKeep()' in wo)
check('Work Orders: phone cards, filters scroll, compact head', '"no tot" "sup sup" "st st" "who act"' in woc and '.wo-list-panel>.wo-seg{display:flex;width:100%;overflow-x:auto' in woc)
check('fresh Work Order files', "const V='1C63'" in read('web/workorder_view.js') and 'workorder_view.js?v=1C63' in read('web/index.html'))
check('Work Orders: English only', not re.search(r'[\u4e00-\u9fff]', wo))

print('V1C63 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
