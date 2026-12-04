"""V1C22: accounts by invitation, Supabase Authentication users kept the same as Team accounts, and the sign-up
page going straight to Sign in after the e-mail code.

  · the administrator gives only the e-mail, the name and the role; the person opens the invitation link, chooses the
    password and the account exists (active, that role). Nobody else sets or sees the password.
  · Supabase → Authentication → Users: every BoilerMech account is a Supabase user (needs the project's secret key),
    deleting / renaming the account follows; Supabase-only users are listed, never deleted by themselves.
Synthetic accounts, a temporary database and a stand-in for Supabase only; nothing leaves this machine.
"""
import io
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c22i.sqlite')
for k in ('SUPABASE_SECRET_KEY', 'SUPABASE_SERVICE_ROLE_KEY'):
    os.environ.pop(k, None)
import email_templates as et   # noqa: E402
import supabase_admin as sb   # noqa: E402

# ── e-mail ──
h = et.invitation('Siti', 'Shiu', 'Manager', 'http://192.168.1.20:18765/accept-invite.html#t=abc', 7)
check('invitation e-mail: who invited, the role and the button', 'Shiu invited you' in h and 'Manager' in h and 'Create my account' in h and 'accept-invite.html#t=abc' in h)
check('… says the person chooses the password', 'choose a password' in h)

# ── pages ──
srv = read('server.py')
gate = re.search(r"if url in \(('/login\.html'.*?)\):", srv).group(1)
check('invitation page and its two calls are reachable without signing in',
      all(x in gate for x in ("'/accept-invite.html'", "'/api/auth/invitation-info'", "'/api/auth/accept-invitation'")))
check('… nothing else about invitations is public', "'/api/auth/invitations'" not in gate and 'supabase-users' not in gate)
pub_block = srv.split("url in ('/api/auth/invitation-info','/api/auth/accept-invitation')")[1].split('user=self._current_user()')[0]
check('… the public part only reads / accepts by the link', 'accept_invitation' in pub_block and 'create_invitation' not in pub_block)
adm_block = srv.split("if not access.can_manage_users(user)")[1]
check('creating / resending / cancelling needs User Management', all(x in adm_block for x in ("url=='/api/auth/invitations' and method=='POST'", '(resend|cancel)', 'supabase-users/sync')))
check('Supabase sync and remove are administrator-only', adm_block.count("user.get('role')!='admin'") >= 2)
acc = read('web/accept-invite.html')
check('invitation page: token from the # part, then removed from the address bar', "location.hash.slice(1)" in acc and 'history.replaceState' in acc and 'no-referrer' in acc)
check('… password twice, at least 12, then Sign in with the e-mail filled', 'confirmPassword' in acc and 'pw.length<12' in acc and "/login.html?invited=1&email=" in acc)
adm = read('web/admin.html')
js = read('web/admin_accounts.js')
check('Add user = invitation: e-mail, name, role; no password, no “Account active”',
      "byId('passwordLabel').hidden = self || inviting" in js and "byId('activeLabel').hidden = inviting" in js and "'Send invitation email'" in js
      and "api('invitations', 'POST'" in js and 'id="activeLabel"' in adm)
check('… the explanation is on the form', 'You never set or see the password' in adm)
check('… without e-mail set up, the link is shown to copy', 'id="inviteLinkBox"' in adm and 'showLink(out.link)' in js)
check('invitations waiting: resend and cancel', "'/resend'" in js and "'/cancel'" in js and 'id="invitationsPanel"' in adm)
check('Supabase panel: state, sync button, Supabase-only users', 'id="supabasePanel"' in adm and "api('supabase-users/sync'" in js and 'onlyInSupabase' in js)
check('admin page loads the new script', re.search(r'admin_accounts\.js\?v=1C([2-9]\d)', adm))
reg = read('web/register.html')
check('after the e-mail code the sign-up page goes straight to Sign in', "location.replace('/login.html?verified=1'" in reg and "$('resultTitle').textContent='Email verified'" not in reg)
log = read('web/login.html')
check('sign-in page fills the e-mail and explains', "qs.has('verified')" in log and "qs.has('invited')" in log and "$('username').value=em" in log)
launcher = read('pg_launcher.py')
check('the secret key is read from the .env files', 'SUPABASE_SECRET_KEY' in launcher)

# ── Supabase admin calls (stand-in) ──
check('no secret key → off, and says where to put it', not sb.enabled() and '.env.supabase.postgres' in sb.status()['reason'])
os.environ['SUPABASE_SECRET_KEY'] = 'publishable-not-secret'
check('a wrong-looking key is not used', not sb.enabled())
os.environ['SUPABASE_SECRET_KEY'] = 'sb_secret_' + 'T' * 32
check('secret key → on', sb.enabled())
store = {'u1': {'id': 'u1', 'email': 'old@test.local', 'email_confirmed_at': None, 'user_metadata': {}}}
calls = []


class Resp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_open(req, timeout=0):
    url = req.full_url
    hdr = dict(req.header_items())
    body = json.loads(req.data.decode()) if req.data else None
    calls.append((req.get_method(), url, hdr, body))
    path = url.split('/auth/v1/admin/')[1]
    if req.get_method() == 'GET':
        return Resp(json.dumps({'users': list(store.values())}).encode())
    if req.get_method() == 'POST':
        uid = 'u%d' % (len(store) + 1)
        store[uid] = {'id': uid, 'email': body['email'], 'email_confirmed_at': 'now', 'user_metadata': body['user_metadata']}
        return Resp(json.dumps(store[uid]).encode())
    uid = urllib.parse.unquote(path.split('/')[1])
    if req.get_method() == 'PUT':
        store[uid]['user_metadata'] = body['user_metadata']
        store[uid]['email_confirmed_at'] = 'now'
        return Resp(b'{}')
    if req.get_method() == 'DELETE':
        store.pop(uid, None)
        return Resp(b'{}')
    raise urllib.error.HTTPError(url, 400, 'x', {}, io.BytesIO(b'{}'))


real_open = sb.urllib.request.urlopen
sb.urllib.request.urlopen = fake_open
try:
    accounts = [{'email': 'boss@test.local', 'displayName': 'Boss', 'role': 'admin'},
                {'email': 'old@test.local', 'displayName': 'Old Hand', 'role': 'user'},
                {'username': 'legacy-user', 'displayName': 'No mail', 'role': 'user'}]
    store['u9'] = {'id': 'u9', 'email': 'stranger@test.local', 'user_metadata': {}}
    store['u8'] = {'id': 'u8', 'email': 'siti@test.local', 'user_metadata': {}}
    cmp = sb.compare(accounts, ['siti@test.local'])
    check('compare: the account missing in Supabase is named', cmp['missingInSupabase'] == ['boss@test.local'] and not cmp['inSync'], cmp)
    check('… Supabase-only users listed; someone still registering is told apart',
          cmp['onlyInSupabase'] == [{'email': 'siti@test.local', 'registering': True}, {'email': 'stranger@test.local', 'registering': False}], cmp)
    check('… comparing changes nothing', all(c[0] == 'GET' for c in calls))
    out = sb.sync(accounts, ['siti@test.local'])
    check('sync: missing account created, existing one brought up to date', out['created'] == ['boss@test.local'] and out['updated'] == ['old@test.local'] and not out['failed'], out)
    new = [c for c in calls if c[0] == 'POST'][-1]
    check('… created confirmed, with name and role, a random password nobody knows',
          new[3]['email_confirm'] is True and new[3]['user_metadata']['full_name'] == 'Boss' and new[3]['user_metadata']['boilermech_role'] == 'admin'
          and len(new[3]['password']) >= 32)
    check('… with the secret key, never the publishable key', new[2].get('Apikey', '').startswith('sb_secret_') and new[2].get('Authorization') == 'Bearer ' + new[2]['Apikey'])
    check('… Supabase-only users are not deleted by a sync', 'stranger@test.local' in {u['email'] for u in store.values()})
    check('… second sync: nothing to change', sb.sync(accounts)['created'] == [] and sb.sync(accounts)['updated'] == [])
    check('delete follows the e-mail', sb.delete_user('stranger@test.local') == 'deleted' and sb.delete_user('stranger@test.local') == 'absent')
    check('compare after sync: in step', sb.compare(accounts)['inSync'])

    def refused(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 401, 'x', {}, io.BytesIO(b'{"msg":"Invalid API key"}'))
    sb.urllib.request.urlopen = refused
    try:
        sb.list_users()
        check('a refused key is explained', False)
    except sb.AdminError as e:
        check('a refused key is explained', 'SUPABASE_SECRET_KEY' in str(e), e)
    check('… compare reports it instead of failing', sb.compare(accounts).get('error') is True)
finally:
    sb.urllib.request.urlopen = real_open
    os.environ.pop('SUPABASE_SECRET_KEY', None)

# ── database: invitation end to end ──
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import access_control as ac   # noqa: E402
    import db_backend as dbb   # noqa: E402
    from pathlib import Path
    DB = ac.DB if hasattr(ac, 'DB') else Path(ROOT) / 'postgresql_connection'
    mirror = []
    real = (ac.email_delivery.configured, ac.email_delivery.send_notice, sb.enabled, sb.ensure_user, sb.delete_user)
    sent = []
    mail_on = {'v': False}
    ac.email_delivery.configured = lambda: mail_on['v']
    ac.email_delivery.send_notice = lambda to, subj, text, html=None, kind='': sent.append({'to': to, 'subject': subj, 'text': text, 'html': html})
    sb.enabled = lambda: True
    sb.ensure_user = lambda email, name='', role='', existing=None: mirror.append(('create', email, name, role)) or 'created'
    sb.delete_user = lambda email: mirror.append(('delete', email)) or 'deleted'
    os.environ['BM_ACCOUNT_MAIL_SYNC'] = '1'
    try:
        ac.initialize(DB)
        boss = ac.create_user(DB, 'boss22@test.local', 'Boss TwentyTwo', 'Passw0rd!Long22', 'admin', bootstrap=True)['id']
        check('a new account is mirrored to Supabase', ('create', 'boss22@test.local', 'Boss TwentyTwo', 'admin') in mirror, mirror)
        out = ac.create_invitation(DB, 'siti22@test.local', 'Siti TwentyTwo', 'manager', None, boss, base='http://192.168.1.20:18765')
        check('no e-mail set up: invitation kept, link given to the administrator', not out['sent'] and out['link'].startswith('http://192.168.1.20:18765/accept-invite.html#t=') and 'copy the link' in out['message'], out)
        token = out['link'].split('#t=')[1]
        with dbb.connect(DB) as c:
            row = c.execute("SELECT token_hash FROM bm_invitations WHERE email='siti22@test.local'").fetchone()
        check('the link itself is not stored, only its hash', token not in json.dumps(list(row)) and len(row[0]) == 64)
        lst = ac.list_invitations(DB)
        check('invitations waiting: shown with role and “not e-mailed”', len(lst) == 1 and lst[0]['role'] == 'manager' and lst[0]['mailStatus'].startswith('E-mail is not set up') and 'token' not in json.dumps(lst), lst)
        info = ac.invitation_info(DB, token)
        check('the invitation page shows name, e-mail and role', info == {'email': 'siti22@test.local', 'displayName': 'Siti TwentyTwo', 'role': 'Manager'}, info)
        try:
            ac.invitation_info(DB, 'x' * 43)
            check('a wrong link is refused', False)
        except ac.AccessError as e:
            check('a wrong link is refused', e.status == 404)
        try:
            ac.accept_invitation(DB, token, 'Passw0rd!Long22', 'Passw0rd!Other22')
            check('passwords must match', False)
        except ac.AccessError as e:
            check('passwords must match', 'match' in str(e))
        try:
            ac.accept_invitation(DB, token, 'short', 'short')
            check('a short password is refused', False)
        except ac.AccessError:
            check('a short password is refused', True)
        mirror.clear()
        done = ac.accept_invitation(DB, token, 'Siti!Chosen#Pass22', 'Siti!Chosen#Pass22')
        check('accepting creates the account', done['ok'] and done['email'] == 'siti22@test.local')
        u = [x for x in ac.list_users(DB) if x['email'] == 'siti22@test.local'][0]
        check('… active, with the invited role and its permissions', u['active'] and u['role'] == 'manager' and u['permissions'] == ac.defaults_for_role('manager'), u)
        check('… she signs in with the password she chose', bool(ac.authenticate(DB, 'siti22@test.local', 'Siti!Chosen#Pass22')))
        check('… and Supabase gets her too', mirror == [('create', 'siti22@test.local', 'Siti TwentyTwo', 'manager')], mirror)
        check('… the invitation is no longer waiting', ac.list_invitations(DB) == [])
        try:
            ac.accept_invitation(DB, token, 'Another!Pass#22', 'Another!Pass#22')
            check('the link works once', False)
        except ac.AccessError as e:
            check('the link works once', e.status == 404)
        try:
            ac.create_invitation(DB, 'siti22@test.local', 'Again', 'user', None, boss)
            check('an existing account cannot be invited again', False)
        except ac.AccessError as e:
            check('an existing account cannot be invited again', e.status == 409, e)
        # e-mail set up: the invitation goes out, no link handed to the administrator
        mail_on['v'] = True
        out2 = ac.create_invitation(DB, 'ali22@test.local', 'Ali TwentyTwo', 'user', {'invoice': 'edit'}, boss, base='http://h:1')
        check('e-mail set up: the invitation is e-mailed, no link shown', out2['sent'] and 'link' not in out2 and sent and sent[-1]['to'] == 'ali22@test.local', out2)
        check('… the e-mail has the link and says who invited', '/accept-invite.html#t=' in sent[-1]['text'] and 'Boss TwentyTwo invited you' in sent[-1]['text'] and sent[-1]['html'])
        first = sent[-1]['text'].split('#t=')[1].split()[0]
        r2 = ac.resend_invitation(DB, out2['id'], boss, base='http://h:1')
        second = sent[-1]['text'].split('#t=')[1].split()[0]
        check('resend: a new link, the old one stops working', r2['sent'] and first != second)
        try:
            ac.invitation_info(DB, first)
            check('… old link refused', False)
        except ac.AccessError:
            check('… old link refused', True)
        check('… new link works', ac.invitation_info(DB, second)['email'] == 'ali22@test.local')
        ac.accept_invitation(DB, second, 'Ali!Chosen#Pass22', 'Ali!Chosen#Pass22')
        ali = [x for x in ac.list_users(DB) if x['email'] == 'ali22@test.local'][0]
        check('… chosen module permissions are kept', ali['permissions'].get('invoice') == 'edit' and ali['role'] == 'user', ali)
        out3 = ac.create_invitation(DB, 'tan22@test.local', 'Tan TwentyTwo', 'user', None, boss)
        tok3 = sent[-1]['text'].split('#t=')[1].split()[0]
        ac.cancel_invitation(DB, out3['id'], boss)
        try:
            ac.invitation_info(DB, tok3)
            check('a cancelled invitation stops working', False)
        except ac.AccessError:
            check('a cancelled invitation stops working', True)
        out4 = ac.create_invitation(DB, 'lee22@test.local', 'Lee TwentyTwo', 'user', None, boss)
        tok4 = sent[-1]['text'].split('#t=')[1].split()[0]
        with dbb.connect(DB) as c:
            c.execute("UPDATE bm_invitations SET expires_at=1 WHERE id=?", (out4['id'],))
            c.commit()
        try:
            ac.accept_invitation(DB, tok4, 'Lee!Chosen#Pass22', 'Lee!Chosen#Pass22')
            check('an expired invitation is refused', False)
        except ac.AccessError as e:
            check('an expired invitation is refused', e.status == 410 and 'expired' in str(e))
        # a manager may not invite an administrator
        mgr = [x for x in ac.list_users(DB) if x['email'] == 'siti22@test.local'][0]['id']
        try:
            ac.create_invitation(DB, 'x22@test.local', 'X', 'admin', None, mgr)
            check('a manager cannot invite an administrator', False)
        except ac.AccessError as e:
            check('a manager cannot invite an administrator', e.status in (403, 409), e)
        # Supabase follows a rename / new e-mail and a delete
        mirror.clear()
        ac.update_user(DB, ali['id'], {'username': 'ali.new22@test.local', 'displayName': 'Ali New'}, boss)
        check('new e-mail: old Supabase user removed, new one created', mirror == [('delete', 'ali22@test.local'), ('create', 'ali.new22@test.local', 'Ali New', 'user')], mirror)
        mirror.clear()
        ac.delete_user(DB, ali['id'], boss)
        check('deleting the account deletes the Supabase user', mirror == [('delete', 'ali.new22@test.local')], mirror)
        # registration → straight to Sign in: a pending person with the right password is told to wait
        import supabase_auth as sa
        real_send, real_verify = sa.send_code, sa.verify
        sa.send_code = lambda mail, name='': True
        sa.verify = lambda mail, code: code == '12345678'
        mail_on['v'] = False
        signup = os.environ.get('BM_SUPABASE_SIGNUP')
        os.environ['BM_SUPABASE_SIGNUP'] = '1'   # the code comes from Supabase (stand-in above)
        try:
            reg = ac.register_request(DB, 'wong22@test.local', 'Wong TwentyTwo', 'Wong!Chosen#Pass22', 'Wong!Chosen#Pass22')
            ac.verify_registration_email(DB, reg['trackingCode'], '12345678')
        finally:
            sa.send_code, sa.verify = real_send, real_verify
            if signup is None:
                os.environ.pop('BM_SUPABASE_SIGNUP', None)
            else:
                os.environ['BM_SUPABASE_SIGNUP'] = signup
        try:
            ac.authenticate(DB, 'wong22@test.local', 'Wong!Chosen#Pass22')
            check('waiting for approval is said on sign in', False)
        except ac.AccessError as e:
            check('waiting for approval is said on sign in', e.status == 403 and 'waiting for administrator approval' in str(e), e)
        try:
            ac.authenticate(DB, 'wong22@test.local', 'Wrong!Password#22')
            check('… a wrong password reveals nothing', False)
        except ac.AccessError as e:
            check('… a wrong password reveals nothing', e.status == 401 and 'Invalid' in str(e), e)
    finally:
        ac.email_delivery.configured, ac.email_delivery.send_notice, sb.enabled, sb.ensure_user, sb.delete_user = real
        os.environ.pop('BM_ACCOUNT_MAIL_SYNC', None)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print(f'V1C22 INVITE TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
