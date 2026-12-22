"""1C91 — the final check, done as each role: the Approve right in User Management (the administrator sets who approves;
the approver need not be a manager), the job page's approval buttons, the to-do notices for an approver, your own Approvals
notices without the Journey right, the COO's review keeping the work order made on approval, the fee ticks, and dates that
are Malaysia's on a server that runs in UTC. Synthetic data only; the database part runs only on the test database."""
import json
import os
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0
CJK = re.compile('[\u3000-\u9fff\uac00-\ud7af]')


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


for f in ('backend/access_control.py', 'backend/workflow_notify.py', 'backend/invoice_verification.py', 'backend/quotation_board.py',
          'backend/workorders.py', 'backend/deliveries.py', 'backend/lorry_quotes.py', 'web/admin_accounts.js', 'web/invoice_verification.js',
          'web/job_analysis.js', 'web/quotation_workbench.html', 'web/bm_notify_sent.js'):
    check('English only: ' + f, not CJK.search(read(f)))

# ── the Approve right: the administrator sets who approves (the approver need not be a manager) ─────────────────
import sqlite3   # noqa: E402
import access_control as ac   # noqa: E402
import workflow_notify as wn   # noqa: E402
import invoice_verification as iv   # noqa: E402
import quotation_board as qbm   # noqa: E402
check('User Management has the Approve right; managers approve by default, Users and the COO do not',
      'approve' in ac.MODULES and ac.ROLE_DEFAULTS['manager']['approve'] == 'edit'
      and ac.ROLE_DEFAULTS['user']['approve'] == 'none' and ac.ROLE_DEFAULTS['coo']['approve'] == 'none')
P_ = lambda **k: dict({'quotation': 'edit', 'verification': 'edit'}, **k)   # noqa: E731
cases = [({'role': 'admin'}, True), ({'role': 'manager', 'permissions': P_()}, True), ({'role': 'manager', 'permissions': P_(approve='none')}, False),
         ({'role': 'user', 'permissions': P_()}, False), ({'role': 'user', 'permissions': P_(approve='edit')}, True),
         ({'role': 'user', 'permissions': json.dumps(P_(approve='edit'))}, True), ({'role': 'coo', 'permissions': P_()}, False),
         ({'role': 'coo', 'permissions': P_(approve='edit')}, True), (None, False)]
check('who may approve: the right when it is set, otherwise the role (managers); administrators always',
      all(ac.can_approve(u) is want for u, want in cases), [(u, ac.can_approve(u)) for u, want in cases if ac.can_approve(u) is not want])
check('an account saved without the Approve right keeps its role\u2019s default (the right is not written as "none")',
      'approve' not in ac.check_permissions({'quotation': 'edit'}) and ac.check_permissions({'approve': 'edit'})['approve'] == 'edit')


class Row(dict):
    def keys(self):
        return list(super().keys())


acct = lambda i, role, perms: Row(id=i, username='a%d@example.test' % i, email='a%d@example.test' % i, display_name='QA %d' % i,   # noqa: E731
                                  role=role, permissions=json.dumps(perms), active=1)
check('an existing manager shows Approve = Yes, an existing User or COO shows No',
      ac.safe_user(acct(1, 'manager', P_()))['permissions'].get('approve') == 'edit'
      and ac.safe_user(acct(2, 'user', P_())).get('permissions', {}).get('approve', 'none') == 'none'
      and ac.safe_user(acct(3, 'coo', P_())).get('permissions', {}).get('approve', 'none') == 'none')
mem = sqlite3.connect(':memory:')
mem.row_factory = sqlite3.Row
mem.execute('CREATE TABLE bm_users(id INTEGER PRIMARY KEY, username TEXT, display_name TEXT, email TEXT, role TEXT, permissions TEXT, active INTEGER)')
for i, role, perms in ((1, 'admin', {}), (2, 'user', P_()), (3, 'manager', P_()), (4, 'user', P_(approve='edit')),
                       (5, 'manager', P_(approve='none')), (6, 'coo', P_())):
    mem.execute('INSERT INTO bm_users VALUES (?,?,?,?,?,?,1)', (i, 'a%d@example.test' % i, 'QA %d' % i, 'a%d@example.test' % i, role, json.dumps(perms)))
route = wn.plan('quotation', 'Manager Review')
people = {p['id']: p for p in wn.recipients(mem, 'quotation', 'Manager Review', creator_id=2, actor_id=2)}
for p in people.values():
    p['todo'], p['act'] = wn.todo(route[5], p, route[0])
check('a job sent for review: every approver gets the to-do — the manager and a User given the right',
      people.get(3, {}).get('act') and people.get(4, {}).get('act') and 'sent it to you' in people.get(4, {}).get('todo', ''), people)
check('… but not a manager whose Approve right was taken away, nor the COO; administrators only stand in when nobody approves',
      5 not in people and 6 not in people and 1 not in people, sorted(people))
item = {'kind': 'quotation', 'stage': 'Manager Review', 'body': 'To do: Example sent it to you.'}
check('in Approvals the to-do stays open for an approver, whatever the role, and is someone else\u2019s for the others',
      wn.todo_state(item, 'user', approver=True) == 'open' and wn.todo_state(item, 'manager') == 'open'
      and wn.todo_state(item, 'user') == 'rules' and wn.todo_state(item, 'manager', approver=False) == 'rules')
act = lambda role, **k: {'id': 9, 'role': role, 'permissions': P_(**k)}   # noqa: E731
check('AI Verification: an approver takes the manager\u2019s step; a manager without the right prepares like a User',
      [iv._workflow_actor(act(r, **k)) for r, k in (('user', {}), ('user', {'approve': 'edit'}), ('manager', {}), ('manager', {'approve': 'none'}),
                                                     ('coo', {}), ('coo', {'approve': 'edit'}))] + [iv._workflow_actor({'role': 'admin'})]
      == ['user', 'manager', 'manager', 'user', 'coo', 'manager', 'admin'])
check('… a User given the right still prepares reviews of their own; a manager with it does not',
      iv._preparer(act('user', approve='edit')) and iv._preparer(act('manager', approve='none')) and not iv._preparer(act('manager')))
check('fee ticks in the approver\u2019s column go with the Approve right; the COO\u2019s column stays the COO\u2019s',
      qbm.may_tick(act('user', approve='edit'), 'manager') and not qbm.may_tick(act('user'), 'manager')
      and not qbm.may_tick({'role': 'admin'}, 'manager') and qbm.may_tick(act('coo'), 'coo') and not qbm.may_tick(act('manager'), 'coo'))
srv_src = read('server.py')
check('the server asks for the Approve right to approve, return or send on to the COO (not the manager role)',
      "if action in ('to_coo','to_preparing','finalize'):" in srv_src and 'Approving needs the Approve right' in srv_src
      and "'finalize':('manager','admin')" not in srv_src)
check('your own Approvals notices need no Journey right (a new User account has Journey "view": the bell could not be cleared)',
      "'/api/scan/progress','/api/notifications','/api/notifications/read')" in srv_src)
check('the COO\u2019s review keeps the work order made on approval (the status after the step decides, not its label)',
      'after=quotation_board.current_status(' in srv_src and 'before not in workorders.FROM_STATUSES' in srv_src)
qw = read('web/quotation_workbench.js')
lock = qw[qw.index('/* V54A: role-scoped approval panels'):]   # its own block, after the page's main function
lock = lock[:lock.index('\n})();')]
check('the job page\u2019s button rules carry their own approver rule (the page\u2019s helper is out of their reach)',
      'canApproveUser(' not in lock and "p.approve==null?u.role==='manager':p.approve==='edit'" in lock and 'approver' in lock)
adm = read('web/admin_accounts.js')
check('User Management offers Approve = No / Yes', "approve: ['Approve'" in adm and "[['none', 'No'], ['edit', 'Yes \u2014 can approve']]" in adm)
check('the approval card asks for the approver\u2019s name (the approver need not be a manager)', 'Approver name' in read('web/quotation_workbench.html'))
check('the "sent" card says an e-mail is on its way while it is queued', "queued:'e-mail on its way'" in read('web/bm_notify_sent.js'))

# ── dates are Malaysia's, also on a server that runs in UTC (Vercel) ──────────────────────────────────────────────
import time as _time   # noqa: E402
import datetime as _dt   # noqa: E402
import workorders as _wo   # noqa: E402
import lorry_quotes as _lq   # noqa: E402
import deliveries as _dl   # noqa: E402
_tz = os.environ.get('TZ')
os.environ['TZ'] = 'UTC'
_time.tzset()
try:
    my_today = (_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(hours=8)).date()
    check('on a UTC server the work order\u2019s PO date, a lorry quote\u2019s date and a delivery number use Malaysia\u2019s day',
          _wo._today() == my_today and _lq._today() == my_today.isoformat() and _dl._resolve('DL{YYYY}{MM}') == 'DL' + my_today.strftime('%Y%m'),
          (_wo._today(), _lq._today(), my_today))
    check('the approval date in a work order\u2019s note is the day in Malaysia (00:33 on the 21st there, not the 20th)',
          _wo._my_day('2026-12-20T16:33:36+00:00') == '2026-12-21' and _wo._my_day('2026-12-20T07:00:00.5+00:00') == '2026-12-20'
          and _wo._my_day('2026-12-20') == '2026-12-20' and _wo._my_day('') == '')
    check('account e-mails give the time in Malaysia', ac._my_now().endswith('(Malaysia time)')
          and ac._my_now().startswith((_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(hours=8)).strftime('%d %b %Y')))
finally:
    if _tz is None:
        os.environ.pop('TZ', None)
    else:
        os.environ['TZ'] = _tz
    _time.tzset()


# ── messages at the bottom right sit above the round buttons (back to top, Ollie) and the phone bar ─────────────
idx = read('web/index.html')
check('the hub works out how much room the round buttons and the phone bar take, and tells the pages in frames',
      '(function floatClear(){' in idx and "querySelectorAll('#backTop,.bmb-fab,.bmb-nudge,#bmPhoneBar')" in idx
      and "root.style.setProperty('--bm-float-clear',v)" in idx and "dispatchEvent(new Event('bm-float-clear'))" in idx)
check('the hub\u2019s own messages (work orders, packing list, journey) keep above them',
      'html body .toast,html body .wo-toast,html body .pk-app #pkToast{bottom:var(--bm-float-clear,24px)!important}' in idx)
ivjs = read('web/invoice_verification.js')
check('AI Verification\u2019s message keeps above them, also when they come back or step aside',
      "root.style.setProperty('--vx-lift'" in ivjs and "addEventListener('bm-float-clear',sync)" in ivjs
      and 'bottom:calc(100vh - var(--vx-vtop,0px) - var(--vx-vh,100vh) + var(--vx-lift,22px))!important' in read('web/bm_verification_v132.css'))
qw2 = read('web/quotation_workbench.js')
check('the Jobs page\u2019s message keeps above them and stays where it can be seen while it shows (a job opened after it)',
      "getPropertyValue('--bm-float-clear')" in qw2 and "t._keep=setInterval(()=>toastPlace(t),250)" in qw2 and 'clearInterval(t._keep)' in qw2)

# ── phone: a drawer keeps scrolling inside (the fee drawer of AI Verification) ──────────────────────────────────
pf = read('web/bm_phone_fit.js')
check('phone: unrolling a wide table stops at a drawer or pop-up — it keeps its own scrolling (the reason buttons and '
      '"Approve this fee" could not be reached)', "if (cs.position === 'fixed' || (cs.position === 'absolute' && /auto|scroll/.test(cs.overflowY))) break;" in pf)

# ── a link to one thing is kept through the sign-in, also when the session ended on an open page ────────────────
ab = read('web/auth_bootstrap.js')
lg = read('web/login.html')
check('the sign-in keeps a link to a work order, the delivery log or an e-mail\u2019s #open=… — also after the session ended on an '
      'open page (the 401 answer of a request)', ab.count("location.replace('/login.html'+keepLink())") == 3 and "/^#open=" not in ab.replace('const keepLink=()=>/^#open=', ''))
pat = "(verification|quotation|quote):[a-f0-9-]{36}(&(fee|sup)=[A-Za-z0-9_-]{1,64}){0,2}|view:[a-z]+)$|^#(delivery|workorder)(\\/[a-f0-9-]{36})?$|^#workorder-from=[a-f0-9-]{36}$"
check('… and login.html takes on the same links after signing in (a job opened at one fee too)', pat in ab and lg.count(pat) == 2, lg.count(pat))
check('English only: auth_bootstrap.js, login.html, bm_phone_fit.js', not CJK.search(ab) and not CJK.search(lg) and not CJK.search(pf))

check('changelog explains round 91', '\u7b2c 91 \u7248' in read('../docs/CHANGELOG_zh.txt'))

# ── the database part ───────────────────────────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    import quotation_board as qb
    import workorders as wos
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    base = {'version': 59, 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT'},
            'suppliers': [{'id': 'a', 'name': 'Example Freight'}, {'id': 'b', 'name': 'Sample Shipping'}],
            'sections': [{'id': 's', 'name': 'Charges', 'rows': [{'id': 'r1', 'name': 'Ocean freight', 'bids': {'a': {'rate': '100', 'qty': '3', 'uom': 'W/M'}, 'b': {'rate': '90', 'qty': '3', 'uom': 'W/M'}}}]}]}
    # the Approve right on the database: a User given it approves; a plain User cannot skip the approver
    apv = {'id': 3, 'displayName': 'Approver QA', 'role': 'user', 'username': 'apv@example.test', 'permissions': {'quotation': 'edit', 'approve': 'edit'}}
    q3 = qb.save_doc(json.loads(json.dumps(base)), actor=usr)
    try:
        qb.decision_action(q3['id'], 'finalize', supplier_id='a', actor=usr)
        refused = False
    except (ValueError, PermissionError, qb.QuotationConflict):
        refused = True
    check('a plain User cannot approve a job straight from Preparing', refused and qb.current_status(qb.get_doc(q3['id'])) == 'Preparing')
    qb.decision_action(q3['id'], 'finalize', supplier_id='a', actor=apv)
    check('a User given the Approve right approves it (as a manager could)', qb.current_status(qb.get_doc(q3['id'])) == 'Finalized')
    made3 = wos.ensure_from_quotation(qb.get_doc(q3['id']), apv).get('made') or {}
    coo = {'id': 4, 'displayName': 'Coo QA', 'role': 'coo', 'username': 'coo@example.test'}
    qb.decision_action(q3['id'], 'coo_review', actor=coo)
    check('after the COO’s review the job still counts as approved — its work order is kept',
          made3.get('id') and qb.current_status(qb.get_doc(q3['id'])) in wos.FROM_STATUSES
          and any(o.get('id') == made3.get('id') and o.get('status') != 'Cancelled' for o in wos.list_orders()), made3)


print('test_v1c91: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
