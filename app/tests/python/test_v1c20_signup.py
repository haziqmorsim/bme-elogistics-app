"""V1C·20: e-mail settings that survive a new version, and registration through Supabase Authentication.

  · the mail account is kept (encrypted) in the database; a new folder takes it from there, or from an older
    BoilerMech folder next to it — no more "E-mail is not set up on the server yet" after an update.
  · registration: Supabase Authentication e-mails the code (boilermechnotify via Supabase SMTP), Supabase checks it;
    the administrators are e-mailed when someone verified, the person is e-mailed when approved / rejected.
Synthetic accounts, temporary files and stand-ins for Supabase only; nothing leaves this machine.
"""
import io
import json
import os
import re
import sys
import tempfile
import urllib.error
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
        print('FAIL', name, '<-', str(info)[:500])


def read(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c20.sqlite')   # before anything opens the database
import mail_store as ms   # noqa: E402
import supabase_auth as sa   # noqa: E402
import email_templates as et   # noqa: E402

# ── sealing ──
box = ms.seal({'SMTP_PASSWORD': 'abcd efgh ijkl mnop', 'SMTP_FROM': 'notify@example.test'})
check('the password is not readable in the database value', 'abcd' not in box and 'notify@' not in box and box.startswith('v1.'))
check('… and comes back with the same database address', ms.unseal(box) == {'SMTP_PASSWORD': 'abcd efgh ijkl mnop', 'SMTP_FROM': 'notify@example.test'})
real_url = os.environ['BOILERMECH_DATABASE_URL']
os.environ['BOILERMECH_DATABASE_URL'] = 'postgresql://other:x@elsewhere.supabase.co/postgres'
check('… but not with another database', ms.unseal(box) is None)
os.environ['BOILERMECH_DATABASE_URL'] = real_url
check('a changed value is refused', ms.unseal(box[:-4] + ('AAAA' if not box.endswith('AAAA') else 'BBBB')) is None)

# ── older folders ──
top = Path(tempfile.mkdtemp())
old = top / 'BoilerMech_V1C_Windows (2)' / 'BoilerMech_V1C_Windows' / 'BoilerMech_Logistics'
new = top / 'BoilerMech_V1C_Windows (3)' / 'BoilerMech_V1C_Windows' / 'BoilerMech_Logistics'
other = top / 'Photos' / 'BoilerMech_Logistics'
for d in (old, new, other):
    d.mkdir(parents=True)
(old / '.env.mail').write_text('MAIL_MODE=smtp\nSMTP_HOST=smtp.gmail.com\nSMTP_PORT=587\nSMTP_USER=n@example.test\nSMTP_PASSWORD=abcdefghijklmnop\nSMTP_FROM=n@example.test\n', encoding='utf-8')
(other / '.env.mail').write_text('SMTP_HOST=x\n', encoding='utf-8')
found = ms.older_files(new)
check('the older BoilerMech folder next to the new one is found', found and found[0] == (old / '.env.mail').resolve(), found)
check('… only folders named BoilerMech are looked at', all('Photos' not in str(f) for f in found))

# ── server, page, templates ──
srv = read('server.py')
check('start-up keeps / restores the e-mail settings', 'mail_store.sync_on_start(email_delivery.MAIL_FILE,DB)' in srv)
check('the sign-up page knows Supabase sends the code', "'signupMail':email_delivery.configured() or supabase_auth.enabled()" in srv)
reg = read('web/register.html')
check('the code box takes the 8-digit Supabase code', 'pattern="[0-9]{6,10}"' in reg and 'maxlength="10"' in reg and 's.signupMail' in reg)
check('the page says to look in Spam too', 'check Spam' in reg)
pub = json.loads(read('data/supabase_public.json'))
check('only public Supabase values are shipped', (pub['publishableKey'] == '' or pub['publishableKey'].startswith('sb_publishable_')) and 'secret' not in json.dumps(pub).lower().replace('"_note"', ''))
T = {t['key']: t for t in et.supabase_templates()}
check('Supabase “Confirm sign up” shows the code, no link to press', '{{ .Token }}' in T['confirmation']['html'] and '{{ .ConfirmationURL }}' not in T['confirmation']['html'])
check('… also the “Magic link or OTP” e-mail (sent when the address is already known to Supabase)', '{{ .Token }}' in T['magic_link']['html'] and '{{ .ConfirmationURL }}' not in T['magic_link']['html'])
h = et.account_decision('Siti', True, 'Manager', '', 'http://192.168.1.20:18765/login.html')
check('approved e-mail: role and sign-in button', 'Manager' in h and 'Sign in to BoilerMech' in h and 'login.html' in h)
check('rejected e-mail: the note', 'Wrong department' in et.account_decision('Siti', False, note='Wrong department'))
check('admin e-mail: who registered', 'siti@example.test' in et.account_request('Admin', 'Siti', 'siti@example.test', True, 'http://h/admin.html'))

import smtplib   # noqa: E402
import email_delivery as _ed   # noqa: E402
why = _ed.explain(smtplib.SMTPAuthenticationError(535, b'The server closed the connection during sign-in'),
                  {'SMTP_HOST': 'smtp.gmail.com', 'SMTP_USER': 'shiulj@boilermech.com', 'SMTP_FROM': 'boilermechnotify@gmail.com', 'SMTP_PASSWORD': 'abcdabcdabcdabcd'})
check('Gmail with another account in “Account (sign-in)” is explained', 'shiulj@boilermech.com' in why and 'Put boilermechnotify@gmail.com in “Account (sign-in)”' in why, why)
am = read('web/admin_mail.js')
# 1C23: the admin page has only Power Automate (no mail account / password fields any more)
check('no mail account or password field on the admin page', 'id="mailUser"' not in read('web/admin.html') and 'id="mailPassword"' not in read('web/admin.html') and re.search(r'admin_mail.js\?v=1C2\d', read('web/admin.html')))

check('the browser cannot fill a saved password into the flow address', 'autocomplete="new-password"' in read('web/admin.html').split('id="mailFlow"')[1][:200])
_real_file = _ed.MAIL_FILE
_ed.MAIL_FILE = Path(tempfile.mkdtemp()) / '.env.mail'
try:
    _s = _ed.save_settings({'host': 'smtp.gmail.com', 'port': '587', 'user': 'shiulj@boilermech.com', 'password': 'abcdabcdabcdabcd', 'from': 'boilermechnotify@gmail.com'})
    check('saving Gmail with another account keeps the Gmail address as the account', _s['user'] == 'boilermechnotify@gmail.com', _s)
    _s = _ed.save_settings({'host': 'smtp.office365.com', 'port': '587', 'user': 'shiulj@boilermech.com', 'password': 'x', 'from': 'autopro@boilermech.com'})
    check('… other providers keep the account as typed', _s['user'] == 'shiulj@boilermech.com')
finally:
    _ed.MAIL_FILE = _real_file

from email.message import EmailMessage   # noqa: E402
_m = EmailMessage(); _m['To'] = 'a@example.test'; _m['Subject'] = 's'; _m.set_content('t')
_ed._add_html(_m, et.layout('T', 'hello'))
_parts = [p.get_content_type() for p in _m.walk()]
_img = [p for p in _m.walk() if p.get_content_type() == 'image/png']
check('every BoilerMech e-mail carries the BoilerMech Energy logo inside it', _parts == ['multipart/alternative', 'text/plain', 'multipart/related', 'text/html', 'image/png']
      and _img and _img[0]['Content-ID'] == '<bm-logo>' and 'cid:bm-logo' in _m.get_body(('html',)).get_content(), _parts)
check('… and Supabase e-mails show it from the public Supabase Storage', all(et.LOGO_URL in t['html'] and 'cid:' not in t['html'] for t in et.supabase_templates()))
check('… with the BoilerMech Energy name in the footer', 'BoilerMech Energy</b>' in et.layout('T', 'x'))

# ── Supabase calls (stand-in) ──
calls, replies = [], []
real_open = sa.urllib.request.urlopen


class Resp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_open(req, timeout=0):
    body = json.loads(req.data.decode())
    calls.append((req.full_url, dict(req.header_items()), body))
    status, data = replies.pop(0) if replies else (200, {})
    if status >= 300:
        raise urllib.error.HTTPError(req.full_url, status, 'x', {}, io.BytesIO(json.dumps(data).encode()))
    return Resp(json.dumps(data).encode())


sa.urllib.request.urlopen = fake_open
os.environ['BM_SUPABASE_SIGNUP'] = '1'
try:
    check('Supabase sign-up e-mail is on', sa.enabled())
    sa.send_code('siti@example.test', 'Siti')
    url, hdr, body = calls[-1]
    check('the code is asked from Supabase Authentication', url.endswith('.supabase.co/auth/v1/otp') and body['email'] == 'siti@example.test' and body['create_user'] is True)
    check('… with the publishable key only', hdr.get('Apikey', '').startswith('sb_publishable_') and 'Authorization' not in hdr)
    replies[:] = [(200, {'access_token': 'x', 'user': {'id': 'u'}})]
    check('a good code is accepted by Supabase', sa.verify('siti@example.test', '12345678') and calls[-1][0].endswith('/auth/v1/verify') and calls[-1][2]['token'] == '12345678')
    replies[:] = [(403, {'msg': 'Token has expired or is invalid'}), (403, {'msg': 'Token has expired or is invalid'})]
    check('a wrong code is refused', sa.verify('siti@example.test', '00000000') is False)
    check('letters are never sent to Supabase', sa.verify('siti@example.test', '12ab5678') is False)
    replies[:] = [(429, {'msg': 'email rate limit exceeded'})]
    try:
        sa.send_code('a@example.test')
        check('too many codes explained', False)
    except sa.AuthMailError as e:
        check('too many codes explained', 'Wait a minute' in str(e), e)
    replies[:] = [(500, {'msg': 'Error sending confirmation email'})]
    try:
        sa.send_code('a@example.test')
        check('a Supabase SMTP problem is explained', False)
    except sa.AuthMailError as e:
        check('a Supabase SMTP problem is explained', 'SMTP Settings' in str(e) and 'App password' in str(e), e)
    os.environ['BM_SUPABASE_SIGNUP'] = '0'
    check('can be switched off (BM_SUPABASE_SIGNUP=0)', not sa.enabled())
    os.environ['BM_SUPABASE_SIGNUP'] = '1'
finally:
    sa.urllib.request.urlopen = real_open

# ── database: settings kept, registration end to end ──
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import email_delivery as ed   # noqa: E402
    import access_control as ac   # noqa: E402
    saved_env = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith(('SMTP_', 'GRAPH_', 'MAIL_'))}
    real_file, real_default = ed.MAIL_FILE, ed.DEFAULT_FILE
    folder = Path(tempfile.mkdtemp())
    ed.MAIL_FILE = ed.DEFAULT_FILE = folder / '.env.mail'
    DB = ac.DB if hasattr(ac, 'DB') else Path(ROOT) / 'postgresql_connection'
    try:
        ms._cache.update(at=0, value=None)
        check('nothing set up yet', not ed.configured() and 'not set up yet' in ms.sync_on_start(ed.MAIL_FILE, DB))
        ed.save_settings({'host': 'smtp.gmail.com', 'port': '587', 'user': 'notify@example.test', 'password': 'abcdefghijklmnop',
                          'from': 'notify@example.test', 'link': 'http://192.168.1.20:18765'})
        ms._cache.update(at=0, value=None)
        check('saving on the admin page keeps a copy in the database', ms.load(DB).get('SMTP_PASSWORD') == 'abcdefghijklmnop')
        ed.MAIL_FILE.unlink()   # a new version: new folder, no .env.mail
        ms._cache.update(at=0, value=None)
        check('a new folder without .env.mail still sends (taken from the database)', ed.configured() and ed.MAIL_FILE.is_file())
        ed.MAIL_FILE.unlink()
        ms._cache.update(at=0, value=None)
        check('start-up restores the file from the database', 'taken from the database' in ms.sync_on_start(ed.MAIL_FILE, DB) and ed.configured())
        check('the admin page still never shows the password', 'abcdefghijklmnop' not in json.dumps(ed.public_settings()))
        # an older folder, nothing in the database
        import db_backend as dbb
        with dbb.connect(DB) as c:
            c.execute("DELETE FROM bm_app_settings WHERE key='mail'")
            c.commit()
        ed.MAIL_FILE.unlink()
        ms._cache.update(at=0, value=None)
        newf = new / '.env.mail'
        msg = ms.sync_on_start(newf, DB)
        check('start-up takes the account from the older folder', 'older BoilerMech folder' in msg and ms.read_file(newf).get('SMTP_HOST') == 'smtp.gmail.com', msg)
        ms._cache.update(at=0, value=None)
        check('… and keeps it in the database for the next version', ms.load(DB).get('SMTP_USER') == 'n@example.test')
        # two older folders: the newest one was left half-way (Microsoft 365 server, Gmail password) — the one that signs in wins
        half = top / 'BoilerMech_V1C_Windows (4)' / 'BoilerMech_V1C_Windows' / 'BoilerMech_Logistics'
        half.mkdir(parents=True)
        (half / '.env.mail').write_text('MAIL_MODE=smtp\nSMTP_HOST=smtp.office365.com\nSMTP_PORT=587\nSMTP_USER=n@boilermech.example\nSMTP_PASSWORD=abcdefghijklmnop\nSMTP_FROM=n@example.test\n', encoding='utf-8')
        newer = top / 'BoilerMech_V1C_Windows (5)' / 'BoilerMech_V1C_Windows' / 'BoilerMech_Logistics'
        newer.mkdir(parents=True)
        with dbb.connect(DB) as c:
            c.execute("DELETE FROM bm_app_settings WHERE key='mail'")
            c.commit()
        ms._cache.update(at=0, value=None)
        real_signs = ms.signs_in
        ms.signs_in = lambda c: c.get('SMTP_HOST') == 'smtp.gmail.com'
        try:
            msg = ms.sync_on_start(newer / '.env.mail', DB)
        finally:
            ms.signs_in = real_signs
        check('several older folders: the account that really signs in is taken', ms.read_file(newer / '.env.mail').get('SMTP_HOST') == 'smtp.gmail.com', msg)
        check('… even when a newer folder holds a half-changed account', (half / '.env.mail').resolve() == ms.older_files(newer)[0])
        ed.save_settings({'host': 'smtp.gmail.com', 'port': '587', 'user': 'notify@example.test', 'password': 'abcdefghijklmnop',
                          'from': 'notify@example.test', 'link': 'http://192.168.1.20:18765'})

        # registration through Supabase (stand-in), e-mails captured
        sent, real_deliver = [], ed._deliver
        ed._deliver = lambda m: sent.append({'to': str(m['To']), 'subject': str(m['Subject']), 'text': m.get_body(('plain',)).get_content()})
        os.environ['BM_ACCOUNT_MAIL_SYNC'] = '1'
        asked, good = [], {'code': '48291736'}
        real_send, real_verify = sa.send_code, sa.verify
        sa.send_code = lambda mail, name='': asked.append(mail) or True
        sa.verify = lambda mail, code: code == good['code']
        ac.initialize(DB)
        admin = ac.create_user(DB, 'boss20@test.local', 'Boss Twenty', 'Passw0rd!Long20', 'admin', bootstrap=True)['id']
        out = ac.register_request(DB, 'siti20@test.local', 'Siti Twenty', 'Passw0rd!Long20', 'Passw0rd!Long20')
        check('registering asks Supabase to e-mail the code', asked == ['siti20@test.local'] and out['status'] == 'email_verification_required' and out.get('codeSource') == 'supabase', out)
        check('… nothing is e-mailed by BoilerMech yet (no admin mail before the address is proven)', sent == [], sent)
        st = ac.registration_status(DB, out['trackingCode'])
        check('status: waiting for the e-mail code', st['status'] == 'pending_email_verification' and st['verification'] == 'email', st)
        try:
            ac.verify_registration_email(DB, out['trackingCode'], '11111111')
            check('a wrong code is refused', False)
        except ac.AccessError:
            check('a wrong code is refused', True)
        try:
            ac.approve = ac.decide_registration(DB, ac.list_registration_requests(DB)[0]['id'], admin, 'approve', 'manager')
            check('cannot approve before the e-mail is verified', False)
        except ac.AccessError as e:
            check('cannot approve before the e-mail is verified', 'verify' in str(e).lower(), e)
        v = ac.verify_registration_email(DB, out['trackingCode'], ' 48291736 ')
        check('the 8-digit Supabase code verifies the e-mail', v['status'] == 'pending_approval')
        check('… the sender mailbox (not each administrator) is e-mailed, and the person hears it was received (1C26)', [m['to'] for m in sent][1:] == ['siti20@test.local'] and sent[0]['to'] != 'boss20@test.local' and '@' in sent[0]['to'] and sent[0]['subject'].startswith('Action needed · New registration: Siti Twenty'), sent)
        check('… with a link to User Management', 'http://192.168.1.20:18765/admin.html' in sent[0]['text'])
        del sent[:]
        rid = [r for r in ac.list_registration_requests(DB) if r['email'] == 'siti20@test.local'][0]['id']
        ac.decide_registration(DB, rid, admin, 'approve', 'manager')
        check('approved → the person is e-mailed with the role', [m['to'] for m in sent] == ['siti20@test.local'] and 'account is active' in sent[0]['subject'] and 'Manager' in sent[0]['text'], sent)
        check('… and can sign in', ac.authenticate(DB, 'siti20@test.local', 'Passw0rd!Long20') if hasattr(ac, 'authenticate') else True)
        del sent[:]
        out2 = ac.register_request(DB, 'ali20@test.local', 'Ali Twenty', 'Passw0rd!Long20', 'Passw0rd!Long20')
        try:
            ac.resend_registration_code(DB, out2['trackingCode'])
            check('resend waits a minute', False)
        except ac.AccessError as e:
            check('resend waits a minute', e.status == 429)
        with dbb.connect(DB) as c:
            c.execute('UPDATE bm_registration_requests SET verification_sent_at=verification_sent_at-120 WHERE email=?', ('ali20@test.local',))
            c.commit()
        n = len(asked)
        ac.resend_registration_code(DB, out2['trackingCode'])
        check('resend asks Supabase again', len(asked) == n + 1 and asked[-1] == 'ali20@test.local')
        ac.verify_registration_email(DB, out2['trackingCode'], '48291736')
        del sent[:]
        rid = [r for r in ac.list_registration_requests(DB) if r['email'] == 'ali20@test.local'][0]['id']
        ac.decide_registration(DB, rid, admin, 'reject', note='Not a BoilerMech employee')
        check('rejected → the person is e-mailed with the note', [m['to'] for m in sent] == ['ali20@test.local'] and 'Not a BoilerMech employee' in sent[0]['text'], sent)

        # Supabase cannot send and no BoilerMech mail account: the administrator confirms the person
        def down(mail, name=''):
            raise sa.AuthMailError('Supabase could not be reached (URLError). Check the internet connection.')
        sa.send_code = down
        saved_file = ed.MAIL_FILE.read_text(encoding='utf-8')
        ed.MAIL_FILE.unlink()
        with dbb.connect(DB) as c:
            c.execute("DELETE FROM bm_app_settings WHERE key='mail'")
            c.commit()
        ms._cache.update(at=0, value=None)
        out3 = ac.register_request(DB, 'tan20@test.local', 'Tan Twenty', 'Passw0rd!Long20', 'Passw0rd!Long20')
        check('Supabase down, no mail account → the administrator confirms instead', out3['status'] == 'pending_approval' and out3['verification'] == 'admin', out3)
        ed.MAIL_FILE.write_text(saved_file, encoding='utf-8')
        # Supabase down but the BoilerMech mail account works → BoilerMech sends its own 6-digit code
        del sent[:]
        out4 = ac.register_request(DB, 'lim20@test.local', 'Lim Twenty', 'Passw0rd!Long20', 'Passw0rd!Long20')
        check('Supabase down → BoilerMech e-mails its own code instead', out4['status'] == 'email_verification_required' and [m['to'] for m in sent] == ['lim20@test.local'], (out4, sent))
        code = re.search(r'\b(\d{6})\b', sent[0]['text']).group(1) if sent else ''
        check('… and that code works', ac.verify_registration_email(DB, out4['trackingCode'], code)['status'] == 'pending_approval')
        log = ed.mail_log(100)
        kinds = {x['kind'] for x in log}
        check('every e-mail is in the mail log: codes, admin notice, decisions', {'sign-up code', 'registration → admin', 'registration decision'} <= kinds, kinds)
        check('… with sent / failed, never the code', all(x['status'] in ('sent', 'failed') for x in log) and not any(code and code in json.dumps(x) for x in log))
        def boom(m):
            raise ed.MailError('Gmail refused the sign-in (test)')
        ed._deliver = boom
        try:
            ed.send_notice('x@test.local', 'BoilerMech · t', 'x')
        except ed.MailError:
            pass
        check('a failed e-mail is logged with its reason', ed.mail_log(1)[0]['status'] == 'failed' and 'refused' in ed.mail_log(1)[0]['detail'])
        sa.send_code, sa.verify = real_send, real_verify
        ed._deliver = real_deliver
    finally:
        ed.MAIL_FILE, ed.DEFAULT_FILE = real_file, real_default
        os.environ.pop('BM_ACCOUNT_MAIL_SYNC', None)
        os.environ.update(saved_env)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print(f'V1C20 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
