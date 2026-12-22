"""1C23: e-mail through a Power Automate flow of the sender mailbox (autopro@boilermech.com).

  · BoilerMech writes the whole e-mail (subject, designed HTML, text) and POSTs it to the flow's HTTP trigger;
    the flow sends it with Office 365 Outlook. No SMTP password, no app registration.
  · The flow address holds its own key: never shown again, kept encrypted like a password.
  · With the flow, codes (sign-up, password reset) are sent by BoilerMech too — Supabase only keeps the data.
Stand-ins for Power Automate and Supabase only; nothing leaves this machine.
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
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c23pa.sqlite')
import email_delivery as ed   # noqa: E402
import mail_store as ms   # noqa: E402
import email_templates as et   # noqa: E402

URL = 'https://prod-12.southeastasia.logic.azure.com:443/workflows/abc123/triggers/manual/paths/invoke?api-version=2016-06-01&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=SeCrEtSiGnAtUrE123'
URL2 = 'https://defaultabc.12.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/abc/triggers/manual/paths/invoke?api-version=1&sig=OtHeRsIg456'

check('Power Automate address accepted (logic.azure.com)', ed.flow_url_ok(URL))
check('… and the new powerplatform.com address', ed.flow_url_ok(URL2))
for bad in ('http://prod-12.logic.azure.com/workflows/x', 'https://evil.example.com/logic.azure.com/x', 'https://logic.azure.com.evil.io/workflows/x', '', 'https://prod-1.logic.azure.com/x y'):
    check('refused: ' + bad[:40], not ed.flow_url_ok(bad))

saved_env = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith(('SMTP_', 'GRAPH_', 'MAIL_', 'PA_'))}
real_file, real_default, real_http = ed.MAIL_FILE, ed.DEFAULT_FILE, ed._http
ed.MAIL_FILE = ed.DEFAULT_FILE = Path(tempfile.mkdtemp()) / '.env.mail'
os.environ['BM_MAIL_LOG'] = '0'
posts = []
reply = {'status': 200, 'error': None}


def fake_http(url, data, headers, timeout=15):
    posts.append({'url': url, 'body': json.loads(data), 'headers': headers, 'timeout': timeout})
    if reply['error']:
        code, body = reply['error']
        raise urllib.error.HTTPError(url, code, 'x', {}, io.BytesIO(body))
    return reply['status'], b'{}'


try:
    ed._http = fake_http
    try:
        ed.save_settings({'mode': 'flow', 'from': 'autopro@boilermech.example', 'flowUrl': 'not a url'})
        check('a wrong flow address is refused with the way to find it', False)
    except ed.MailError as e:
        check('a wrong flow address is refused with the way to find it', 'HTTP URL' in str(e), e)
    s = ed.save_settings({'mode': 'flow', 'from': 'autopro@boilermech.example', 'flowUrl': URL, 'senderName': 'BoilerMech Logistics'})
    check('saved: Power Automate is set up', s['configured'] and s['mode'] == 'flow' and s['hasFlow'], s)
    check('… the key in the address is never shown again', 'SeCrEtSiGnAtUrE123' not in json.dumps(s) and s['flowHost'].endswith('logic.azure.com'))
    check('… the schema for the trigger is offered', json.loads(s['flowSchema'])['required'] == ['to', 'subject', 'html'])
    check('… no SMTP password needed', not s['hasPassword'])
    s2 = ed.save_settings({'mode': 'flow', 'from': 'autopro@boilermech.example', 'flowUrl': ''})
    check('saving again with an empty address keeps the saved one', s2['configured'] and 'PA_FLOW_URL=' + URL in ed.MAIL_FILE.read_text())
    check('the database copy is usable in a new folder', ms._usable({'MAIL_MODE': 'flow', 'PA_FLOW_URL': URL, 'SMTP_FROM': 'a@b.c'}))
    check('… and is sealed (the key not readable)', 'SeCrEtSiGnAtUrE' not in ms.seal({'PA_FLOW_URL': URL}))

    ed.send_notice('boss@boilermech.example', 'BoilerMech · Action needed · Quotation Q-1', 'Plain words', et.layout('Quotation Q-1', 'Please approve.') if hasattr(et, 'layout') else '<p>x</p>', kind='quotation')
    b = posts[-1]['body'] if posts else {}
    check('the e-mail goes to the flow address', posts and posts[-1]['url'] == URL)
    check('… with to, subject, designed HTML and text', b.get('to') == 'boss@boilermech.example' and b.get('subject', '').startswith('BoilerMech · Action needed') and '<' in b.get('html', '') and b.get('text') == 'Plain words\n', b)
    check('… from autopro, kind quotation', b.get('from') == 'autopro@boilermech.example' and b.get('kind') == 'quotation', b)
    check('… the logo is the public picture, not an attachment Outlook cannot show', 'cid:bm-logo' not in b.get('html', ''))
    check('… JSON, a long wait for the flow', posts[-1]['headers'].get('Content-Type') == 'application/json' and posts[-1]['timeout'] >= 60)

    ed.send_code('new@boilermech.example', '483920', 'registration', name='New Person')
    b = posts[-1]['body']
    check('codes go through the flow too', b['to'] == 'new@boilermech.example' and '483920' in b['html'] and b['kind'] == 'sign-up code', b.get('kind'))
    ed.send_notice('a@x.example, b@x.example', 'BoilerMech · t', 'x')
    check('several people: Outlook form a;b', posts[-1]['body']['to'] == 'a@x.example;b@x.example')
    ed.send_notice('a@x.example, autopro@boilermech.example', 'BoilerMech · t', 'x')
    check('1C96: the sender mailbox is left out when the e-mail is for somebody else', posts[-1]['body']['to'] == 'a@x.example')
    ed.send_notice('Autopro@boilermech.example', 'BoilerMech · t', 'x')
    check('1C96: an e-mail for the sender mailbox itself still goes there', posts[-1]['body']['to'] == 'Autopro@boilermech.example')
    check('a text-only e-mail still has HTML for Outlook', '<pre' in posts[-1]['body']['html'])

    for code, body, want in ((401, b'{"error":{"code":"DirectApiAuthorizationRequired","message":"x"}}', 'Anyone'),
                             (404, b'{"error":{"code":"WorkflowNotFound","message":"gone"}}', 'Turn on'),
                             (400, b'{"error":{"code":"InvalidRequestContent","message":"schema"}}', 'schema'),
                             (502, b'{"error":{"code":"NoResponse","message":"Send an email (V2) failed"}}', 'run history'),
                             (429, b'', 'too many')):
        reply['error'] = (code, body)
        try:
            ed.send_notice('boss@boilermech.example', 'BoilerMech · t', 'x')
            check(f'HTTP {code} explained', False)
        except ed.MailError as e:
            check(f'HTTP {code} explained', want in str(e) and 'SeCrEtSiGnAtUrE' not in str(e), e)
    reply['error'] = None
    reply['status'] = 202
    ed.send_notice('boss@boilermech.example', 'BoilerMech · t', 'x')
    check('202 (flow without a Response step) counts as handed over', True)

    # with the flow, BoilerMech sends the codes itself — Supabase does not
    import supabase_auth as sa   # noqa: E402
    import access_control as ac   # noqa: E402
    real_enabled = sa.enabled
    sa.enabled = lambda: True
    check('flow → codes are sent by BoilerMech, not Supabase', not ac._supabase_signup())
    ed.save_settings({'mode': 'smtp', 'host': 'smtp.office365.com', 'port': '587', 'user': 'autopro@boilermech.example', 'password': 'abcdefghijkl', 'from': 'autopro@boilermech.example'})
    check('SMTP → codes are sent by Supabase with the same account', ac._supabase_signup())
    check('switching back to SMTP keeps the saved flow address', 'PA_FLOW_URL=' + URL in ed.MAIL_FILE.read_text())
    ed.save_settings({'mode': 'flow', 'from': 'autopro@boilermech.example', 'flowUrl': ''})
    check('saving the flow removes the old SMTP password', 'abcdefghijkl' not in ed.MAIL_FILE.read_text() and 'SMTP_HOST=\n' in ed.MAIL_FILE.read_text())
    sa.enabled = real_enabled

    if os.environ.get('BM_V157A_DB_TESTS') == '1':
        os.environ['BM_ACCOUNT_MAIL_SYNC'] = '1'   # account e-mails in this thread (the test database is a single file)
        import db_backend as dbb   # noqa: E402
        ed.save_settings({'mode': 'flow', 'from': 'autopro@boilermech.example', 'flowUrl': URL})
        sa.enabled = lambda: True
        sent = []
        sa.send_code = lambda *a, **k: sent.append('supabase') or True
        DB = Path(ROOT) / 'postgresql_connection'
        ac.initialize(DB)
        ac.create_user(DB, 'pa23@test.local', 'Pa TwentyThree', 'Passw0rd!Long23', 'admin', bootstrap=True, email='pa23@test.local')
        n = len(posts)
        ac.request_password_reset(DB, 'pa23@test.local')
        b = posts[-1]['body'] if len(posts) > n else {}
        check('forgot password with the flow → BoilerMech code through the flow', sent == [] and b.get('to', '').split(';')[0] == 'pa23@test.local' and b.get('kind') == 'password reset code', (sent, b.get('kind')))
        code = re.search(r'\b(\d{6})\b', b.get('text', '')).group(1)
        ac.reset_password_with_code(DB, 'pa23@test.local', code, 'NewPassw0rd!Long23')
        check('… and the code works', ac.authenticate(DB, 'pa23@test.local', 'NewPassw0rd!Long23'))
        sa.enabled = real_enabled
finally:
    ed._http = real_http
    ed.MAIL_FILE, ed.DEFAULT_FILE = real_file, real_default
    os.environ.pop('BM_MAIL_LOG', None)
    os.environ.pop('BM_ACCOUNT_MAIL_SYNC', None)
    os.environ.update(saved_env)

html, js = read('web/admin.html'), read('web/admin_mail.js')
check('admin: only the flow address field (a password field), no other way to send', 'id="mailFlow" type="password"' in html and 'name="mailMode"' not in html and 'id="mailHost"' not in html)
check('admin: step-by-step flow with Anyone, schema, Send an email (V2), Response', all(w in html for w in ('When an HTTP request is received', 'Anyone', 'mailFlowSchema', 'Send an email (V2)', 'Response')))
check('admin: “Supabase e-mails” removed', 'mailSupabase' not in html and 'supa' not in js.lower())
check('admin script always saves the flow', "mode:'flow'" in js)
check('admin script version', 'admin_mail.js?v=1C23' in html)

print(f'V1C23 POWER AUTOMATE TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
