"""1D02 · Registering without entering the e-mail code is no dead end: the sign-in page says what is really missing, the
administrator sees the person (and can approve someone they know), registering again gives a new code. Passwords: 8 characters.
A temporary database, synthetic people; no e-mail leaves this machine."""
import os
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
if 'sandbox' not in os.environ['BOILERMECH_DATABASE_URL']:
    print('needs the test database: skipped')
    sys.exit(0)
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1d02.sqlite')
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


import access_control as ac  # noqa: E402


def err(fn, *a, **k):
    try:
        fn(*a, **k)
        return None, ''
    except ac.AccessError as e:
        return e.status, str(e)


try:
    import psycopg  # noqa: F401 — the stand-in keeps the data in SQLite
    ready = hasattr(psycopg, 'BM_STAND_IN') or not (psycopg.__file__ or '').endswith('__init__.py')
except ImportError:
    ready = False
check('a password of 8 characters is accepted, 7 is not', err(ac.password_digest, 'abcd1234')[0] is None and err(ac.password_digest, 'abcd123')[0] == 400)
js = (APP / 'web/admin_accounts.js').read_text(encoding='utf-8')
check('the administrator page lists everyone who registered, and says whose code is missing', "requests.filter(request => request.status === 'pending');" in js and 'E-mail code not entered yet' in js and 'identityConfirmed: skip' in js)
if not ready:
    print('the registration steps are skipped: no test database here')
else:
    DB = Path(APP) / 'postgresql_connection'
    ac.initialize(DB)
    codes = []
    ac._supabase_signup = lambda: False
    ac.email_delivery.configured = lambda *a, **k: True
    ac.email_delivery.send_code = lambda mail, code, *a, **k: codes.append((mail, code))
    for n in ('_tell_admins_later', '_tell_applicant_later', '_account_mail_later', '_supabase_mirror_later'):
        setattr(ac, n, lambda *a, **k: None)
    admin = ac.create_user(DB, 'admin@example.test', 'Admin QA', 'Admin#Pass1', role='admin', bootstrap=True)
    admin = admin['id'] if isinstance(admin, dict) else admin
    mgr = ac.create_user(DB, 'mgr@example.test', 'Manager QA', 'Manag#Pass1', role='manager', actor_id=admin)
    mgr = mgr['id'] if isinstance(mgr, dict) else mgr
    reg = lambda mail, pw='abcd1234': ac.register_request(DB, mail, 'Person QA', pw, pw)
    pend = lambda mail: [r for r in ac.list_registration_requests(DB) if r['email'] == mail and r['status'] == 'pending']
    a = reg('one@example.test')
    s, t = err(ac.authenticate, DB, 'one@example.test', 'abcd1234')
    check('signing in before the code was entered says so — not "waiting for administrator approval"', s == 403 and 'not confirmed yet' in t and 'waiting for administrator approval' not in t, t)
    check('… a wrong password says nothing more', err(ac.authenticate, DB, 'one@example.test', 'wrong-one')[0] == 401)
    b = reg('one@example.test', 'newpass12')
    check('registering again gives a new code and one registration only', len(codes) == 2 and len(pend('one@example.test')) == 1 and b['trackingCode'] != a['trackingCode'], codes)
    check('… the old tracking code is worth nothing', err(ac.verify_registration_email, DB, a['trackingCode'], codes[1][1])[0] == 400)
    ac.verify_registration_email(DB, b['trackingCode'], codes[1][1])
    s, t = err(ac.authenticate, DB, 'one@example.test', 'newpass12')
    check('the code entered: now it waits for the administrator, and cannot be replaced', s == 403 and 'waiting for administrator approval' in t and err(reg, 'one@example.test')[0] == 409, t)
    ac.decide_registration(DB, pend('one@example.test')[0]['id'], admin, 'approve')
    check('… approved: signs in', err(ac.authenticate, DB, 'one@example.test', 'newpass12')[0] is None)
    reg('two@example.test')
    rid = pend('two@example.test')[0]['id']
    check('not confirmed: a plain approval is refused, a manager cannot override', err(ac.decide_registration, DB, rid, admin, 'approve')[0] == 409 and err(ac.decide_registration, DB, rid, mgr, 'approve', identity_confirmed=True)[0] == 403)
    ac.decide_registration(DB, rid, admin, 'approve', identity_confirmed=True)
    check('the administrator who knows the person can approve; it is written down', err(ac.authenticate, DB, 'two@example.test', 'abcd1234')[0] is None
          and any('code was not entered' in (r['note'] or '') for r in ac.list_registration_requests(DB)))
print(f'v1D02 sign-up: {P} passed, {F} failed')
sys.exit(1 if F else 0)
