"""1C23: one mailbox, no split — login e-mails from Supabase, everything else from BoilerMech.

  · Forgot password: Supabase Authentication e-mails the code (same mailbox as BoilerMech), Supabase checks it.
  · Supabase cannot send → BoilerMech sends its own code from the same mailbox; neither → 503 as before.
  · Quotation, AI verification, invitations and registration decisions stay with BoilerMech (same sender).
Synthetic accounts and stand-ins for Supabase only; nothing leaves this machine.
"""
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
        print('FAIL', name, '<-', str(info)[:500])


def read(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


# ── source checks (always) ──
ac_src, srv, fp, adm, rd = read('backend/access_control.py'), read('server.py'), read('web/forgot-password.html'), read('web/admin.html'), read('../docs/CHANGELOG_zh.txt')
check('forgot password works when only Supabase can send', "if not access.reset_mail_ready():return self.respond(503" in srv)
check('reset_mail_ready = Supabase or BoilerMech mail', 'return _supabase_signup() or email_delivery.configured()' in ac_src)
check('reset page takes 6–10 digit codes', 'pattern="[0-9]{6,10}"' in fp and 'maxlength="10"' in fp)
check('reset page follows signupMail', 'MAIL=!!(s.signupMail??s.mailConfigured)' in fp)
check('admin page says every e-mail goes through the flow of autopro', 'Power Automate flow' in adm and 'autopro' in adm and 'forgot password' in adm)
check('README: Power Automate only, Supabase does not send', 'BM_SUPABASE_SIGNUP=0），不再用 Gmail' not in rd and 'Supabase 不再寄任何 Email' in rd)

# ── "Set up Supabase e-mails": say which permission is missing, with Supabase's own words ──
import io, urllib.error   # noqa: E402
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
import supabase_email_setup as ses   # noqa: E402
_seen = []


def _fake(code, msg):
    def op(req, timeout=0):
        _seen.append(req.get_method())
        raise urllib.error.HTTPError(req.full_url, code, 'x', {}, io.BytesIO(('{"message":"%s"}' % msg).encode()))
    return op


_real_open = ses.urllib.request.urlopen
try:
    for code, want in ((404, 'Resource access'), (403, 'Project → Read and write')):
        ses.urllib.request.urlopen = _fake(code, 'Insufficient privileges')
        try:
            ses._call('GET', 'abcdefghijklmnopqrst', 'sbp_x')
            check(f'HTTP {code} explained', False)
        except ses.SetupError as e:
            check(f'HTTP {code} explained', want in str(e) and 'Insufficient privileges' in str(e), e)
finally:
    ses.urllib.request.urlopen = _real_open
check('setup reads before it changes', "_call('GET', ref, token)     # 1C23" in read('backend/supabase_email_setup.py'))

os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c23mail.sqlite')
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import email_delivery as ed   # noqa: E402
    import mail_store as ms   # noqa: E402
    import supabase_auth as sa   # noqa: E402
    import access_control as ac   # noqa: E402
    import db_backend as dbb   # noqa: E402
    saved_env = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith(('SMTP_', 'GRAPH_', 'MAIL_'))}
    real_file, real_default = ed.MAIL_FILE, ed.DEFAULT_FILE
    ed.MAIL_FILE = ed.DEFAULT_FILE = Path(tempfile.mkdtemp()) / '.env.mail'
    DB = ac.DB if hasattr(ac, 'DB') else Path(ROOT) / 'postgresql_connection'
    real = (sa.send_code, sa.verify, sa.enabled, ed._deliver)
    sent, asked, good = [], [], {'code': '73915204'}
    try:
        ed._deliver = lambda m: sent.append({'to': str(m['To']), 'from': str(m['From']), 'subject': str(m['Subject']), 'text': m.get_body(('plain',)).get_content()})
        sa.send_code = lambda mail, name='', purpose='sign-up': asked.append((mail, purpose)) or True
        sa.verify = lambda mail, code: code == good['code']
        sa.enabled = lambda: True
        ac.initialize(DB)
        ac.create_user(DB, 'boss23@test.local', 'Boss TwentyThree', 'Passw0rd!Long23', 'admin', bootstrap=True, email='boss23@test.local')
        ac.create_user(DB, 'siti23@test.local', 'Siti TwentyThree', 'Passw0rd!Long23', 'manager', email='siti23@test.local')

        def age():
            with dbb.connect(DB) as c:
                c.execute('UPDATE bm_password_resets SET requested_at=requested_at-120')
                c.commit()

        # no BoilerMech mail account at all: Supabase alone is enough
        ms._cache.update(at=0, value=None)
        check('no BoilerMech mail account', not ed.configured())
        check('… reset still possible through Supabase', ac.reset_mail_ready())
        ac.request_password_reset(DB, 'SITI23@test.local')
        check('forgot password → Supabase e-mails the code', asked == [('siti23@test.local', 'password reset')] and sent == [], (asked, sent))
        ac.request_password_reset(DB, 'nobody23@test.local')
        check('unknown address → nothing sent, no hint', len(asked) == 1)
        try:
            ac.reset_password_with_code(DB, 'siti23@test.local', '11111111', 'NewPassw0rd!Long23')
            check('a wrong code is refused', False)
        except ac.AccessError:
            check('a wrong code is refused', True)
        with dbb.connect(DB) as c:
            n = c.execute("SELECT failed_attempts FROM bm_password_resets WHERE token_hash='supabase'").fetchone()[0]
        check('… and counted', n == 1, n)
        ac.reset_password_with_code(DB, 'siti23@test.local', good['code'], 'NewPassw0rd!Long23')
        check('the 8-digit Supabase code sets the new password', ac.authenticate(DB, 'siti23@test.local', 'NewPassw0rd!Long23'))
        try:
            ac.reset_password_with_code(DB, 'siti23@test.local', good['code'], 'Other0Passw0rd!23')
            check('the code works once', False)
        except ac.AccessError:
            check('the code works once', True)

        # Supabase cannot send, BoilerMech can → BoilerMech sends its own code, same mailbox
        ed.save_settings({'host': 'smtp.office365.com', 'port': '587', 'user': 'autopro@boilermech.example', 'password': 'abcdefghijklmnop',
                          'from': 'autopro@boilermech.example', 'link': 'http://192.168.1.20:18765'})
        ms._cache.update(at=0, value=None)

        def down(mail, name='', purpose='sign-up'):
            raise sa.AuthMailError('Supabase: too many codes. Wait a minute.')
        sa.send_code = down
        age()
        ac.request_password_reset(DB, 'siti23@test.local')
        check('Supabase down → BoilerMech e-mails its own code', [m['to'] for m in sent] == ['siti23@test.local'], sent)
        check('… from the same mailbox', sent and 'autopro@boilermech.example' in sent[0]['from'], sent)
        code = re.search(r'\b(\d{6})\b', sent[0]['text']).group(1) if sent else ''
        ac.reset_password_with_code(DB, 'siti23@test.local', code, 'Third0Passw0rd!23')
        check('… and that code works', True)

        # neither can send → the error reaches the page
        sa.enabled = lambda: False
        ed.MAIL_FILE.unlink()
        with dbb.connect(DB) as c:
            c.execute("DELETE FROM bm_app_settings WHERE key='mail'")
            c.commit()
        ms._cache.update(at=0, value=None)
        check('nothing can send → reset_mail_ready is False (page shows the admin code way)', not ac.reset_mail_ready())
    finally:
        sa.send_code, sa.verify, sa.enabled, ed._deliver = real
        ed.MAIL_FILE, ed.DEFAULT_FILE = real_file, real_default
        os.environ.update(saved_env)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print(f'V1C23 LOGIN MAIL TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
