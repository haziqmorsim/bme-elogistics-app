"""V1C·16 (round 16): approval notifications, and the Excel Import Center no longer stays on top of Packing List.

  · when an invoice review or a quotation moves (user → manager → COO, or back, or approved), every person who must act
    is told: a notification in the app (the Approvals bell) and an e-mail when SMTP is set up. Never the person who
    pressed the button; when no account holds the role yet, the administrators are told instead.
  · without e-mail the sender gets a ready e-mail draft (mailto) to the same people; with e-mail it is sent in the
    background and a failed e-mail is recorded, never raised.
  · the admin sets up e-mail on the User Management page (.env.mail); the password is never sent back.
  · the server returns `notified` with each workflow step; the frames show who was told.

Database checks run only with BM_V157A_DB_TESTS=1 (a TEST database: the SQLite stand-in, never live Supabase).
Synthetic accounts only.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:300])


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


# ── static: wiring ──────────────────────────────────────────────────────────────────────────────────
srv, idx = read('server.py'), read('web/index.html')
check('the workflow step returns who was told', "self._notify('verification'" in srv and "'notified':notified" in srv)
check('the quotation step returns who was told', "result['notified']=self._notify('quotation'" in srv)
check('a notification problem never blocks the approval', 'def _notify(' in srv and 'Notification deferred' in srv)
check('notifications API: list and mark read', "url=='/api/notifications'" in srv and "url=='/api/notifications/read'" in srv)
check('e-mail settings and test only behind user management', "url=='/api/auth/mail-settings'" in srv and "url=='/api/auth/mail-test'" in srv
      and srv.index("url=='/api/auth/mail-settings'") > srv.index("if not access.can_manage_users(user):return self.respond(403"))
check('the bell is on every page of the hub', re.search(r'bm_notify\.js\?v=1C(1[6-9]|[2-9]\d)', idx) and re.search(r'bm_notify\.css\?v=1C(1[6-9]|[2-9]\d)', idx))
for f in ('web/invoice_verification.html', 'web/quotation_workbench.html'):
    check(f + ' shows who was told', re.search(r'bm_notify_sent\.js\?v=1C(?:1[6-9]|2\d)', read(f)))
vj, qj = read('web/invoice_verification.js'), read('web/quotation_workbench.js')
check('AI Verification shows the notification after each step', vj.count('BMNotifySent(d.notified)') >= 2)
check('Quotation shows it, and drafts an Outlook e-mail only when the server could not tell anyone', 'BMNotifySent(result.notified)' in qj and '&&!told)' in qj)
check('an e-mail link survives the sign-in page', "#open=" in read('web/login.html') and "#open=" in read('web/auth_bootstrap.js'))
nj = read('web/bm_notify.js')
check('the bell opens the invoice review or the quotation', "'#review='+ref" in nj and "'#quote='+ref" in nj and ('#open=(verification|quotation)' in nj or '#open=(verification|quotation|quote)' in nj))   # 1C85: + a quote record
check('admin page has the e-mail settings', 'id="mailPanel"' in read('web/admin.html') and re.search(r'admin_mail\.js\?v=1C(1[6-9]|2\d)', read('web/admin.html')))
check('.env.mail is never committed', '.env*' in read('../.gitignore'))

# ── navigation: the Excel Import Center closes when Packing List opens ───────────────────────────────
pv, ld = read('web/packing_view.js'), read('web/land_dashboard.js')
check('Excel Import Center can be closed from outside', 'window.BMLandView={show,hide' in ld)
check('Packing List closes it', 'window.BMLandView.hide()' in pv and "classList.remove('land-active')" in pv)
check('fresh tokens for the two pages', re.search(r'land_dashboard\.js\?v=1C(?:1[6-9]|[23]\d)', idx) and re.search(r'packing_view\.js\?v=1C(?:1[6-9]|[2-9]\d)', idx))

# ── e-mail settings file (a temporary file — never the real .env.mail) ──────────────────────────────
import email_delivery as ed   # noqa: E402
tmp = Path(tempfile.mkdtemp()) / '.env.mail'
real_file = ed.MAIL_FILE
ed.MAIL_FILE = tmp
saved_env = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith('SMTP_')}
try:
    check('not set up at first', ed.configured() is False and ed.public_settings()['configured'] is False)
    for bad, why in (({'host': '', 'user': 'a@b.c', 'from': 'a@b.c'}, 'server'), ({'host': 'smtp.x', 'port': 'abc', 'user': 'a@b.c', 'from': 'a@b.c'}, 'port'),
                     ({'host': 'smtp.x', 'user': 'a@b.c', 'from': 'nobody', 'password': 'x'}, 'sender'), ({'host': 'smtp.x', 'user': 'a@b.c', 'from': 'a@b.c', 'security': 'tls13'}, 'security')):
        try:
            ed.save_settings(bad)
            check('refuses a wrong ' + why, False)
        except ed.MailError:
            check('refuses a wrong ' + why, True)
    s = ed.save_settings({'host': 'smtp.example.test', 'port': '587', 'user': 'notify@example.test', 'password': 'secret-pw-1', 'from': 'notify@example.test', 'security': 'starttls'})
    check('saved and set up', s['configured'] and s['hasPassword'] and 'password' not in s and 'secret' not in json.dumps(s), s)
    s = ed.save_settings({'host': 'smtp.example.test', 'port': '465', 'user': 'notify@example.test', 'password': '', 'from': 'notify@example.test', 'security': 'ssl'})
    check('an empty password keeps the saved one', 'SMTP_PASSWORD=secret-pw-1' in tmp.read_text() and s['security'] == 'ssl')
    try:
        ed.save_settings({'host': 'smtp.example.test\nSMTP_FROM=evil@x', 'user': 'notify@example.test', 'from': 'notify@example.test'})
        check('a line break cannot add a setting', False)
    except ed.MailError:
        check('a line break cannot add a setting', tmp.read_text().count('SMTP_FROM=') == 1 and 'evil' not in tmp.read_text())
    try:
        ed.save_settings({'host': 'smtp.example.test', 'user': 'notify@example.test', 'from': 'notify@example.test', 'link': 'javascript:alert(1)'})
        check('the link address must be a web address', False)
    except ed.MailError:
        check('the link address must be a web address', True)
    s = ed.save_settings({'host': 'smtp.example.test', 'user': 'notify@example.test', 'from': 'notify@example.test', 'link': 'http://192.168.1.20:18765/'})
    check('the link address is kept for the e-mail buttons', s['link'] == 'http://192.168.1.20:18765' and ed.settings()['BM_PUBLIC_URL'] == 'http://192.168.1.20:18765')
finally:
    ed.MAIL_FILE = real_file
    os.environ.update(saved_env)

# ── the e-mail design and the Supabase Authentication templates ──────────────────────────────────────
import email_templates as et   # noqa: E402
n_html = et.notice('Tan <b>', 'Invoice review X — waiting for your check', 'Invoice review: INV<1>\nSupplier: A & B', 'http://h:1/index.html#open=verification:1')
check('a notification e-mail escapes what comes from records', 'Tan &lt;b&gt;' in n_html and 'INV&lt;1&gt;' in n_html and 'A &amp; B' in n_html)
check('… and is e-mail safe: tables, inline styles, no script, no remote picture', '<table role="presentation"' in n_html and '<script' not in n_html and re.findall(r'<img [^>]*src="([^"]+)"', n_html) == ['cid:bm-logo'] and '<link' not in n_html)
ST = et.supabase_templates()
check('six Supabase templates, named as on the Supabase page', [t['name'] for t in ST] == ['Confirm sign up', 'Invite user', 'Magic link or OTP', 'Change email address', 'Reset password', 'Reauthentication'])
need = {'confirmation': ['{{ .Token }}', '{{ .Email }}'], 'invite': ['{{ .ConfirmationURL }}'], 'magic_link': ['{{ .Token }}'],
        'email_change': ['{{ .ConfirmationURL }}', '{{ .Email }}', '{{ .NewEmail }}'], 'recovery': ['{{ .ConfirmationURL }}'], 'reauthentication': ['{{ .Token }}']}
check('each template keeps the Supabase variables it needs, unescaped', all(all(v in t['html'] for v in need[t['key']]) for t in ST), [t['key'] for t in ST if not all(v in t['html'] for v in need[t['key']])])
check('every template has a subject and the BoilerMech design', all(t['subject'] and 'BoilerMech Energy' in t['html'] and 'email-assets/boilermech-energy-logo.png' in t['html'] and '<script' not in t['html'] for t in ST))
check('the code e-mail shows the code large', '482913' in et.code('482913', 'registration') and 'Your sign-in help request' in et.code('1', 'reset') and 'password' not in et.code('1', 'reset').split('<body')[0].lower())
# 1C23: Power Automate only — previews stay, the Supabase templates and the SMTP presets are gone
check('admin page: previews of the e-mails', "url=='/api/auth/mail-templates'" in srv and 'data-preview="notice"' in read('web/admin.html') and 'mailSupaList' not in read('web/admin.html'))
check('admin page: the link address, no SMTP presets', "resend:['smtp.resend.com'" not in read('web/admin_mail.js') and 'id="mailLink"' in read('web/admin.html'))

# ── database: who is told ───────────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c16.sqlite')
    import access_control as ac   # noqa: E402
    import workflow_notify as wn   # noqa: E402
    ed.MAIL_FILE = Path(tempfile.mkdtemp()) / '.env.mail'   # e-mail off
    DB = wn.DB
    ac.initialize(DB)
    ids = {'admin': ac.create_user(DB, 'a16@test.local', 'Admin Sixteen', 'Passw0rd!Long16', 'admin', bootstrap=True)['id']}
    for n, r in (('u16', 'user'), ('m16', 'manager'), ('c16', 'coo')):
        ids[r] = ac.create_user(DB, n + '@test.local', n.upper(), 'Passw0rd!Long16', r, actor_id=ids['admin'])['id']
    ids['m2'] = ac.create_user(DB, 'm2x16@test.local', 'M2X16', 'Passw0rd!Long16', 'manager', actor_id=ids['admin'])['id']
    actor = lambda r: {'id': ids[r], 'role': r, 'displayName': r.upper()}
    names = lambda n: sorted(x['name'] for x in n['recipients'])

    n = wn.notify('verification', 'rv-1', 'MANAGER_REVIEW', actor('user'), {'label': 'INV-T16', 'supplier': 'ACME'}, creator_id=ids['user'], base_url='http://127.0.0.1:18765')
    check('user → manager: both managers are told', names(n) == ['M16', 'M2X16'], n)
    check('… in the app, with e-mail off', all(x['emailStatus'] == 'off' for x in n['recipients']) and n['mail'] is False)
    check('… and the sender gets an e-mail draft to them', n['mailto'].startswith('mailto:') and 'm16%40test.local' in n['mailto'].replace('@', '%40') and 'INV-T16' in n['mailto'], n['mailto'][:200])
    check('… the draft opens the review', 'open%3Dverification%3Arv-1' in n['mailto'])
    m = wn.list_for(ids['manager'])
    check('the manager sees it under Approvals', m['unread'] == 1 and m['items'][0]['refId'] == 'rv-1' and 'waiting for your check' in m['items'][0]['title'], m)
    check('the user who sent it gets only a confirmation (not listed as told)', 'U16' not in names(n) and wn.list_for(ids['user'])['items'][0]['title'].endswith('sent to the manager'))
    n = wn.notify('verification', 'rv-1', 'COO_REVIEW', actor('user'), {'label': 'INV-T16'}, creator_id=ids['user'])
    check('1C36 · 1 Prepared By → 2 Approved By: the managers must approve', names(n) == ['M16', 'M2X16'] and all(x['mustAct'] for x in n['recipients']), n)
    n = wn.notify('verification', 'rv-1', 'RETURNED_USER', actor('manager'), {'label': 'INV-T16', 'reason': 'Fix the THC line, please'}, creator_id=ids['user'])
    check('returned to the user who made it (the other manager told)', names(n) == ['M2X16', 'U16'] and n['recipients'][0]['why'] == 'creator' and n['recipients'][0]['mustAct'], n)
    check('… with the reason', 'Fix the THC line' in wn.list_for(ids['user'])['items'][0]['body'])
    n = wn.notify('verification', 'rv-1', 'COO_APPROVED', actor('manager'), {'label': 'INV-T16'}, creator_id=ids['user'])
    check('1C36 approved by the manager: the COO is asked to review, the user and the other manager hear it', 'C16' in names(n) and 'U16' in names(n) and 'M2X16' in names(n) and next(x for x in n['recipients'] if x['name'] == 'C16')['mustAct'], n)
    n = wn.notify('quotation', 'q-1', 'Manager Review', actor('user'), {'label': 'Q-16'}, creator_id=ids['user'])
    check('quotation → Manager Review: managers', names(n) == ['M16', 'M2X16'])
    n = wn.notify('quotation', 'q-1', 'COO Review', actor('manager'), {'label': 'Q-16'}, creator_id=ids['user'])
    check('quotation → COO Review: the COO, the preparer and the other manager', names(n) == ['C16', 'M2X16', 'U16'])
    n = wn.notify('quotation', 'q-1', 'Finalized', actor('manager'), {'label': 'Q-16'}, creator_id=ids['user'])
    check('1C36 quotation approved and locked by the manager: the COO reviews, the preparer hears it', 'C16' in names(n) and 'U16' in names(n) and next(x for x in n['recipients'] if x['name'] == 'C16')['mustAct'], n)
    n = wn.notify('quotation', 'q-1', 'Preparing', actor('coo'), {'label': 'Q-16', 'reason': 'Add the trucking quote'}, creator_id=ids['user'])
    check('quotation returned: the preparer', names(n) == ['U16'])
    n = wn.notify('quotation', 'q-1', 'Unknown', actor('coo'), {}, creator_id=ids['user'])
    check('an unknown step tells nobody', n['recipients'] == [])

    # a manager without access to quotations is not told about quotations
    ac.update_user(DB, ids['m2'], {'permissions': {'quotation': 'none'}}, ids['admin'])
    n = wn.notify('quotation', 'q-2', 'Manager Review', actor('user'), {'label': 'Q-17'}, creator_id=ids['user'])
    check('only people who can open the module are told', names(n) == ['M16'], n)
    # an inactive COO: the admins are told instead, so nothing waits unseen
    ac.update_user(DB, ids['coo'], {'active': False}, ids['admin'])
    n = wn.notify('quotation', 'q-2', 'COO Review', actor('manager'), {'label': 'Q-17'}, creator_id=ids['user'])
    check('no active COO: the administrator is told instead', 'Admin Sixteen' in names(n) and 'C16' not in names(n) and n['recipients'][0]['why'].startswith('admin'), n)

    m = wn.mark_read(ids['manager'], [wn.list_for(ids['manager'])['items'][0]['id']])
    check('mark one read', m['unread'] == wn.list_for(ids['manager'])['unread'] and sum(not x['read'] for x in m['items']) == m['unread'])
    check('mark all read', wn.mark_read(ids['manager'])['unread'] == 0)
    check("nobody reads someone else's notifications", all(x['refId'] in ('rv-1', 'q-1', 'q-2') for x in wn.list_for(ids['user'])['items']) and wn.list_for(999999)['items'] == [])

    # with e-mail set up: sent in the background (synchronously here), a failure is recorded, never raised
    ed.save_settings({'host': 'smtp.example.test', 'port': '587', 'user': 'notify@example.test', 'password': 'pw', 'from': 'notify@example.test'})
    sent, real = [], ed._deliver
    ed._deliver = lambda msg: sent.append((msg['To'], msg['Subject'], msg.get_body(('plain',)).get_content(), (msg.get_body(('html',)) or msg).get_content()))
    wn.SYNC = True
    try:
        n = wn.notify('verification', 'rv-2', 'MANAGER_REVIEW', actor('user'), {'label': 'INV-T17'}, creator_id=ids['user'], base_url='http://192.168.1.20:18765')
        check('e-mail set up: no draft, each manager e-mailed (and the user a confirmation)', n['mail'] and n['mailto'] == '' and sorted(x[0] for x in sent) == ['m16@test.local', 'm2x16@test.local', 'u16@test.local'], sent)
        mg = [x for x in sent if x[0] == 'm16@test.local'][0]
        check('… the e-mail says what waits and links to it', 'INV-T17' in mg[1] and 'http://192.168.1.20:18765/index.html#open=verification:rv-2' in mg[2], mg)
        check('… designed (HTML) with the plain text beside it', '<!doctype html>' in mg[3] and 'Open to approve or return' in mg[3] and 'index.html#open=verification:rv-2' in mg[3])
        check('… and the bell shows it as e-mailed', wn.list_for(ids['manager'])['items'][0]['email'] == 'sent')
        def boom(msg):
            raise ed.MailError('down')
        ed._deliver = boom
        n = wn.notify('verification', 'rv-3', 'MANAGER_REVIEW', actor('user'), {'label': 'INV-T18'}, creator_id=ids['user'])
        check('a failed e-mail does not stop the step and is recorded', n['recipients'] and wn.list_for(ids['manager'])['items'][0]['email'] == 'failed')
    finally:
        ed._deliver = real
        wn.SYNC = False
        ed.MAIL_FILE = real_file

print(f'V1C16 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
