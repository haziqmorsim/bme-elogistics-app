"""1C41 · Whole-system check: the numbers agree everywhere, the approval bell says what is still for you, every module
has its number, and light/dark text stays readable. Synthetic data only."""
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
WEB = APP / 'web'

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:300])


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


# ── the approval bell: a "To do" that has moved on, or that today's steps give to someone else, is not a to-do
import workflow_notify as wn  # noqa: E402

todo = lambda stage, kind='verification': {'kind': kind, 'stage': stage, 'body': 'To do: Please approve it.\nInvoice review: X'}
check('a to-do for the role that acts now stays open', wn.todo_state(todo('COO_REVIEW'), 'manager') == 'open')
check('a newer notice about the same record closes it', wn.todo_state(todo('COO_REVIEW'), 'manager', later=True) == 'moved')
check("an old COO 'please approve' (before the manager became the approver) is not the COO's any more",
      wn.todo_state(todo('COO_REVIEW'), 'coo') == 'rules')
check('the COO still reviews what the manager approved', wn.todo_state(todo('COO_APPROVED'), 'coo') == 'open')
check('returned to the person who made it: still theirs (the creator acts)', wn.todo_state(todo('RETURNED_USER'), 'user') == 'open')
check('an administrator standing in keeps the task', wn.todo_state(todo('COO_REVIEW'), 'admin') == 'open')
check('quotations waiting for the COO from before 1C36 are still the COO\'s', wn.todo_state(todo('COO Review', 'quotation'), 'coo') == 'open')
check('a notice without a to-do has no state', wn.todo_state({'kind': 'verification', 'stage': 'COO_APPROVED', 'body': 'You approved it.'}, 'manager') is None)
src = (APP / 'backend' / 'workflow_notify.py').read_text(encoding='utf-8')
# 1C52: … and passes whether this account has the Review right
check('list_for marks every item (newest first)', "x['todo'] = todo_state(x, role, later, reviewer)" in src and "x['todoBy']" in src)
nj = read('bm_notify.js')
check('the bell shows the reviews waiting for you from the same count as AI Verification',
      'window.BMQueue' in nj and 'data-wait' in nj and "view('verification')" in nj and "addEventListener('bm-queue'" in nj)
check("… a moved-on to-do reads 'Done', one that is someone else's says whose", 'this step has moved on' in nj and "x.todo==='rules'" in nj)
idx = read('index.html')
check('the AI Verification badge publishes its count', 'window.BMQueue=Object.assign(window.BMQueue||{},{verification:n||0})' in idx)
nc = read('bm_notify.css')
check('the to-do text is readable on the white (light) panel', '.bmn-panel .bmn-todo.act{color:#0f766e' in nc
      and 'html[data-theme="dark"] .bmn-panel .bmn-todo.act{color:#5eead4}' in nc and 'html.light .bmn-panel' not in nc)

# ── Insights cost map: the headline counts every line (the ones it cannot place are listed), like “Fee by route”
im = read('insights_map3d.js')
check('lines without a known place still count in the total and lines', "if(!g){if(c){unplaced++;unplacedV+=v;total+=v;lines++;" in im)
check('… they are named in the cost overview', 'counted but not on the map' in im and 'unplacedAt' in im)
check('… and the average per destination uses the placed lines only', 'D.active?D.placedV/D.active:0' in im)
check('… the ranking bucket for them cannot be clicked as a region', "k===UNPLACED?'disabled" in im)
check('cache tokens follow', re.search(r'insights_map3d\.js\?v=1C(4[1-9]|[5-9]\d)', idx) and re.search(r'insights_map3d\.css\?v=1C(4[1-9]|[5-9]\d)', idx))
geo = read('bm_geo.js')
check('Jakarta is a place on the map (not just "Indonesia")', "[['JAKARTA','TANJUNG PRIOK'" in geo)

# ── every module has its number in the top-bar chip and the page heading
d = read('bm_v164_design.js')
nums = dict(re.findall(r"(\w+):'(\d\d)'", d[d.index('const NUM='):d.index('};', d.index('const NUM='))]))
check('Request is 13, Work Orders 14 (as their headings say)', nums.get('request') == '13' and nums.get('workorder') == '14', nums)
fut = read('bm_v139_future.js')
check('… the same as the module headings', "request:['13'," in fut and "workorder:['14'," in fut)
check('… no two modules share a number', len(set(nums.values())) == len(nums), nums)

# ── phone: the dark tab bar rules match, "Work orders" fits
mob = read('bm_mobile.css')
check('no selector that can never match (html … html)', not re.search(r'html\[[^\]]*\][^{,]*\shtml[:\[]', mob))
check('dark phone tab bar is dark', 'html[data-theme="dark"]:not(#m1):not(#m2):not(#m3) body.bm-left-nav-ready #bmSideMenu{background:#0b1822' in mob)
check('"Work orders" has the room for its label', '.viewtab[data-view="workorder"]:not(.bm-access-denied):not([disabled]){flex-basis:74px' in mob)

# ── light theme: text that was white or mint on white
v1c = read('bm_v1c_design.css')
check('light primary buttons are dark enough for white text', 'linear-gradient(110deg,#0a8f79 0%,#0e7490 62%,#4f5bd5 130%)' in v1c)
check('… Cost Insights mode chip, Ask AI label, Reset all', '.analytics-hero .hero-indicator{background:#0f766e0f;color:#0f766e' in v1c
      and '#aiView .ai-label{color:#0f766e}' in v1c and '.filter-head .mini-link{color:#0f766e}' in v1c)
# 1C46: a touch darker again — AA (4.5 : 1) on the page background too, not only on white
check('… muted text darker (AA on white)', '--v-ink3:#5a6e91' in v1c and '--x-ink-3:#5a6e91' in v1c and '--v-ink3:#6a7ea0' not in v1c)
check('dark: fee codes in Manage Fees readable', 'html[data-theme="dark"] body .mg-table .mg-code{' in v1c)
check('Ask AI icon visible in light', '#aiView .ai-brain{color:#0f766e' in read('core_modules.css'))

# ── trip list cards keep their height in a long list; a quotation whose route was changed is named on its trip
trc, woc, trj = read('trip_requests.css'), read('workorders.css'), read('trip_requests.js')
check('trip and work-order cards are not squeezed when the list scrolls', '.tr-cards>*{flex-shrink:0}' in trc and '.wo-cards>*{flex-shrink:0}' in woc)
check("the trip says when its quotation's route was changed", 'Its route was changed in the quotation' in trj)
check('the request and work-order pages load the fresh files', re.search(r"const V='1C(4[1-9]|[5-9]\d)'", read('request_view.js')) and re.search(r"const V='1C(4[1-9]|[5-9]\d)'", read('workorder_view.js')))
log = (APP.parent / 'docs' / 'CHANGELOG_zh.txt').read_text(encoding='utf-8')
check('the changelog explains 1C41', '第 41 版（1C41）' in log and 'Not on the map' in log and log.index('第 41 版') < log.index('第 40 版'))

print('V1C41 SYSTEM CHECK TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
