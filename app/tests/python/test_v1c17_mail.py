"""V1C·17: e-mail that really goes out — the final version.

  · SMTP end to end against a small mail server run here (STARTTLS, sign-in, the message itself): the approval e-mail of
    AI Verification and of Quotation reaches the manager / COO with its subject, the BoilerMech sender name, the designed
    HTML and a link that opens the record.
  · every refusal is explained in words the person can act on (Microsoft 365: Authenticated SMTP off, wrong password,
    Security defaults, no "Send as"; a server that does not answer).
  · Microsoft 365 through Microsoft Graph (app registration) — token, sendMail, and its refusals.
  · Supabase e-mails set up in one step through the Supabase Management API (same account, six templates, Site URL).
Synthetic accounts and a temporary mail file only; nothing leaves this machine (the network calls are stand-ins).
"""
import io
import json
import os
import smtplib
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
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
        print('FAIL', name, '<-', str(info)[:400])


import email_delivery as ed   # noqa: E402
import email_templates as et   # noqa: E402

TMP = Path(tempfile.mkdtemp())
REAL_FILE = ed.MAIL_FILE
ed.MAIL_FILE = TMP / '.env.mail'
for k in list(os.environ):
    if k.startswith(('SMTP_', 'GRAPH_', 'MAIL_')):
        os.environ.pop(k)


# ── a small SMTP server with STARTTLS, as Microsoft 365 / Gmail speak it ────────────────────────────
class Box:
    def __init__(self):
        self.mails, self.auth_reply = [], b'235 2.7.0 Authentication successful'
        self.logins = []


def serve(box, certfile, keyfile):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('127.0.0.1', 0))
    srv.listen(5)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile, keyfile)

    def one(conn):
        f = conn.makefile('rwb')
        send = lambda line: (f.write(line + b'\r\n'), f.flush())   # noqa: E731
        send(b'220 test ESMTP')
        tls, frm, rcpt = False, None, []
        while True:
            line = f.readline()
            if not line:
                return
            cmd = line.strip().upper()
            if cmd.startswith(b'EHLO') or cmd.startswith(b'HELO'):
                f.write(b'250-test\r\n' + (b'250-AUTH LOGIN PLAIN\r\n' if tls else b'250-STARTTLS\r\n') + b'250 SIZE 10000000\r\n')
                f.flush()
            elif cmd == b'STARTTLS':
                send(b'220 2.0.0 ready')
                conn = ctx.wrap_socket(conn, server_side=True)
                f = conn.makefile('rwb')
                tls = True
            elif cmd.startswith(b'AUTH'):
                parts = line.strip().split()
                if parts[1].upper() == b'PLAIN':
                    import base64
                    raw = parts[2] if len(parts) > 2 else None
                    if raw is None:
                        send(b'334 ')
                        raw = f.readline().strip()
                    box.logins.append(base64.b64decode(raw).split(b'\0')[1:])
                else:
                    import base64
                    send(b'334 VXNlcm5hbWU6')
                    u = base64.b64decode(f.readline().strip())
                    send(b'334 UGFzc3dvcmQ6')
                    p = base64.b64decode(f.readline().strip())
                    box.logins.append([u, p])
                send(box.auth_reply)
            elif cmd.startswith(b'MAIL FROM'):
                import re as _re
                frm = (_re.search(rb'<([^>]*)>', line) or _re.search(rb':\s*(\S+)', line)).group(1)
                send(b'250 OK')
            elif cmd.startswith(b'RCPT TO'):
                import re as _re
                rcpt.append((_re.search(rb'<([^>]*)>', line) or _re.search(rb':\s*(\S+)', line)).group(1))
                send(b'250 OK')
            elif cmd == b'DATA':
                send(b'354 go')
                data = b''
                while True:
                    l2 = f.readline()
                    if l2 in (b'.\r\n', b'.\n', b''):
                        break
                    data += l2
                import email as _em
                from email import policy as _pol
                msg = _em.message_from_bytes(data, policy=_pol.default)
                text = data.decode('utf-8', 'replace') + '\n' + '\n'.join(part.get_content() for part in msg.walk() if part.get_content_maintype() == 'text')
                box.mails.append({'from': frm, 'to': rcpt, 'data': text, 'subject': str(msg['Subject']), 'tls': tls})
                rcpt = []
                send(b'250 2.0.0 queued')
            elif cmd == b'QUIT':
                send(b'221 bye')
                return
            else:
                send(b'250 OK')

    def loop():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            threading.Thread(target=lambda: (one(c), c.close()), daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()
    return srv


cert, key = TMP / 'c.pem', TMP / 'k.pem'
made = subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(key), '-out', str(cert), '-days', '2',
                       '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1,DNS:localhost'], capture_output=True).returncode == 0
if made:
    os.environ['SSL_CERT_FILE'] = str(cert)   # trust the test server's certificate, as a real one is trusted
    box = Box()
    srv = serve(box, str(cert), str(key))
    port = srv.getsockname()[1]
    s = ed.save_settings({'mode': 'smtp', 'host': '127.0.0.1', 'port': str(port), 'security': 'starttls', 'user': 'shiulj@boilermech.com',
                          'password': 'pw-16-test', 'from': 'shiulj@boilermech.com', 'senderName': 'BoilerMech Logistics'})
    check('saved and set up', s['configured'] and s['mode'] == 'smtp' and s['from'] == 'shiulj@boilermech.com' and 'pw-16' not in json.dumps(s))
    ed.send_notice('manager@example.test', 'BoilerMech · test', 'plain text', et.layout('Test', 'Hello', rows=(('A', 'B'),)))
    m = box.mails[-1] if box.mails else {}
    check('SMTP: the e-mail went out over TLS after signing in', m.get('tls') and box.logins and box.logins[-1][0] == b'shiulj@boilermech.com', (box.logins, m.get('tls')))
    check('… from the sender with the BoilerMech name, to the recipient', m.get('from') == b'shiulj@boilermech.com' and m.get('to') == [b'manager@example.test']
          and 'From: BoilerMech Logistics <shiulj@boilermech.com>' in m.get('data', ''), m.get('data', '')[:300])
    check('… with a date, a message id and "auto-generated" (no out-of-office replies back)', all(h in m.get('data', '') for h in ('Date: ', 'Message-ID: ', 'Auto-Submitted: auto-generated')))
    check('… plain text and the designed HTML side by side', 'text/plain' in m.get('data', '') and 'text/html' in m.get('data', ''))

    # the approval e-mails themselves, through the real path (notification → e-mail)
    if os.environ.get('BM_V157A_DB_TESTS') == '1':
        os.environ['BM_TEST_SQLITE'] = str(TMP / 'v1c17.sqlite')
        import access_control as ac   # noqa: E402
        import workflow_notify as wn   # noqa: E402
        DB = wn.DB
        ac.initialize(DB)
        ids = {'admin': ac.create_user(DB, 'a17@test.local', 'Admin 17', 'Passw0rd!Long17', 'admin', bootstrap=True)['id']}
        for n, r in (('u17', 'user'), ('m17', 'manager'), ('c17', 'coo')):
            ids[r] = ac.create_user(DB, n + '@test.local', n.upper(), 'Passw0rd!Long17', r, actor_id=ids['admin'])['id']
        wn.SYNC = True
        try:
            before = len(box.mails)
            n = wn.notify('verification', 'rv-17', 'MANAGER_REVIEW', {'id': ids['user'], 'role': 'user', 'displayName': 'U17'},
                          {'label': 'INV-2617/001', 'supplier': 'Example Haulage', 'amount': 'RM 4,820.00'}, creator_id=ids['user'], base_url='http://127.0.0.1:18765')
            got = [x for x in box.mails[before:] if x['to'] == [b'm17@test.local']]
            check('AI Verification → Manager: e-mailed (the user gets a confirmation)', len(got) == 1 and len(box.mails[before:]) == 2 and n['recipients'][0]['emailStatus'] == 'queued', (n, got))
            body = got[0]['data'] if got else ''
            check('… subject says what waits', got and 'INV-2617/001' in got[0]['subject'] and 'waiting for your check' in got[0]['subject'], got and got[0]['subject'])
            check('… the button opens the invoice review', 'index.html#open=verification:rv-17' in body)
            check('… the bell shows it as e-mailed', wn.list_for(ids['manager'])['items'][0]['email'] == 'sent')
            before = len(box.mails)
            wn.notify('quotation', 'q-17', 'COO Review', {'id': ids['manager'], 'role': 'manager', 'displayName': 'M17'}, {'label': 'Q-117', 'project': 'MP0815'},
                      creator_id=ids['user'], base_url='http://127.0.0.1:18765')
            got = [x for x in box.mails[before:] if x['to'] == [b'c17@test.local']]
            check('Quotation → COO: e-mailed with a link to the quotation', len(got) == 1 and 'index.html#open=quotation:q-17' in got[0]['data'], got)
            check('… the manager (confirmation) and the preparer (status) too', sorted(x['to'][0] for x in box.mails[before:]) == [b'c17@test.local', b'm17@test.local', b'u17@test.local'])
            before = len(box.mails)
            wn.notify('quotation', 'q-17', 'Finalized', {'id': ids['coo'], 'role': 'coo', 'displayName': 'C17'}, {'label': 'Q-117'}, creator_id=ids['user'])
            check('Quotation finalized: the preparer and whoever approved it are e-mailed (1D05)', sorted(x['to'][0] for x in box.mails[before:]) == [b'c17@test.local', b'u17@test.local'], [x['to'] for x in box.mails[before:]])
        finally:
            wn.SYNC = False

    # refusals, explained
    box.auth_reply = b'535 5.7.139 Authentication unsuccessful, SmtpClientAuthentication is disabled for the Tenant.'
    try:
        ed.send_notice('x@example.test', 's', 't')
        check('Authenticated SMTP off is explained', False)
    except ed.MailError as e:
        check('Authenticated SMTP off is explained', 'Authenticated SMTP' in str(e) and 'Manage email apps' in str(e) and 'pw-16' not in str(e), e)
    box.auth_reply = b'235 2.7.0 ok'
    try:
        srv.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    srv.close()
    try:
        ed.send_notice('x@example.test', 's', 't')
        check('a server that does not answer is explained', False)
    except ed.MailError as e:
        check('a server that does not answer is explained', 'did not answer' in str(e) or 'firewall' in str(e), e)
else:
    print('(openssl missing: the SMTP conversation is skipped)')

# explanations for Microsoft 365, without a server
ms = {'SMTP_HOST': 'smtp.office365.com', 'SMTP_PORT': '587'}
e = lambda exc: ed.explain(exc, ms)   # noqa: E731
check('wrong password / Security defaults (Microsoft 365)', 'Security defaults' in e(smtplib.SMTPAuthenticationError(535, b'5.7.3 Authentication unsuccessful')))
check('basic sign-in retired → Graph', 'Graph' in e(smtplib.SMTPAuthenticationError(535, b'5.7.30 Basic authentication is not supported for Client Submission.')))
check('no "Send as" right', 'Send as' in e(smtplib.SMTPDataError(554, b'5.2.252 SendAsDenied; shiulj@boilermech.com not allowed to send as other@x')))
check('wrong server name', 'server name was not found' in e(socket.gaierror(-2, 'Name or service not known')))
check('port and security that do not match', 'STARTTLS' in e(ssl.SSLError(1, 'wrong version number')))

# ── Microsoft 365 through Graph ─────────────────────────────────────────────────────────────────────
calls = []


def fake_http(url, data, headers, timeout=15):
    calls.append((url, data, headers))
    if 'login.microsoftonline.com' in url:
        return 200, json.dumps({'access_token': 'tok-123', 'expires_in': 3599}).encode()
    if fake_http.fail:
        raise urllib.error.HTTPError(url, fake_http.fail, 'x', {}, io.BytesIO(json.dumps({'error': {'code': 'ErrorAccessDenied', 'message': 'Access is denied.'}}).encode()))
    return 202, b''


fake_http.fail = 0
real_http = ed._http
ed._http = fake_http
try:
    s = ed.save_settings({'mode': 'graph', 'from': 'shiulj@boilermech.com', 'tenant': 'boilermech.onmicrosoft.com',
                          'clientId': '11111111-2222-3333-4444-555555555555', 'secret': 'sec~ret-17'})
    check('Graph saved and set up (no SMTP password needed)', s['configured'] and s['mode'] == 'graph' and s['hasSecret'] and 'sec~ret' not in json.dumps(s))
    ed.send_notice('coo@example.test', 'BoilerMech · Quotation Q-1 — waiting for your approval', 'plain', '<p>designed</p>')
    tok = [c for c in calls if 'login.microsoftonline.com/boilermech.onmicrosoft.com/oauth2/v2.0/token' in c[0]]
    send = [c for c in calls if c[0] == 'https://graph.microsoft.com/v1.0/users/shiulj@boilermech.com/sendMail']
    check('Graph: app sign-in, then sendMail as the sender', tok and send and b'client_credentials' in tok[0][1] and send[0][2]['Authorization'] == 'Bearer tok-123')
    body = json.loads(send[0][1]) if send else {}
    check('… the designed HTML to the recipient', body.get('message', {}).get('body', {}).get('contentType') == 'HTML' and body['message']['body']['content'].strip() == '<p>designed</p>'
          and body['message']['toRecipients'] == [{'emailAddress': {'address': 'coo@example.test'}}] and body['saveToSentItems'] is False)
    n = len(calls)
    ed.send_notice('coo@example.test', 's', 't')
    check('… the sign-in is reused while it is valid', len(calls) == n + 1)
    fake_http.fail = 403
    try:
        ed.send_notice('coo@example.test', 's', 't')
        check('Graph without Mail.Send is explained', False)
    except ed.MailError as exc:
        check('Graph without Mail.Send is explained', 'Mail.Send' in str(exc) and 'admin consent' in str(exc), exc)
    for bad, why in (({'mode': 'graph', 'from': 'a@b.c', 'tenant': '', 'clientId': '11111111-2222-3333-4444-555555555555', 'secret': 'x'}, 'tenant'),
                     ({'mode': 'graph', 'from': 'a@b.c', 'tenant': 't.onmicrosoft.com', 'clientId': 'nope', 'secret': 'x'}, 'client ID')):
        try:
            ed.save_settings(bad)
            check('Graph refuses a missing ' + why, False)
        except ed.MailError:
            check('Graph refuses a missing ' + why, True)
finally:
    ed._http = real_http
    fake_http.fail = 0

# ── Supabase e-mails in one step ────────────────────────────────────────────────────────────────────
import supabase_email_setup as sb   # noqa: E402
check('project from the pooler address', sb.project_ref('postgresql://postgres.ovfqhqwbfhjnxmtcktnh:pw@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres') == 'ovfqhqwbfhjnxmtcktnh')
check('project from the direct address', sb.project_ref('postgresql://postgres:pw@db.abcdefghijklmnopqrst.supabase.co:5432/postgres') == 'abcdefghijklmnopqrst')
check('not a Supabase database: no project', sb.project_ref('postgresql://u:p@localhost:5432/postgres') == '')
ed.save_settings({'mode': 'smtp', 'host': 'smtp.office365.com', 'port': '587', 'security': 'starttls', 'user': 'shiulj@boilermech.com',
                  'password': 'pw-supa-17', 'from': 'shiulj@boilermech.com', 'senderName': 'BoilerMech Logistics', 'link': 'http://192.168.1.20:18765'})
sent = []


class FakeResp:
    def __init__(self, b):
        self.b = b

    def read(self):
        return self.b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_open(req, timeout=25):
    sent.append((req.get_method(), req.full_url, req.headers.get('Authorization'), json.loads(req.data) if req.data else None))
    if req.get_method() == 'PATCH':
        fake_open.state = json.loads(req.data)
    return FakeResp(json.dumps(fake_open.state).encode())


fake_open.state = {}
real_open = sb.urllib.request.urlopen
sb.urllib.request.urlopen = fake_open
os.environ['BOILERMECH_DATABASE_URL_SAVE'] = os.environ.get('BOILERMECH_DATABASE_URL', '')
os.environ['BOILERMECH_DATABASE_URL'] = 'postgresql://postgres.ovfqhqwbfhjnxmtcktnh:pw@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres'
try:
    try:
        sb.apply('not-a-token')
        check('a wrong token is refused before anything is sent', False)
    except sb.SetupError:
        check('a wrong token is refused before anything is sent', not sent)
    r = sb.apply('sbp_' + 'a1' * 20)
    patch = next((x for x in sent if x[0] == 'PATCH'), None)
    body = patch[3] if patch else {}
    check('one PATCH to the project behind this database', patch and patch[1] == 'https://api.supabase.com/v1/projects/ovfqhqwbfhjnxmtcktnh/config/auth' and patch[2] == 'Bearer sbp_' + 'a1' * 20)
    check('… custom SMTP with the same account and the BoilerMech name', body.get('external_email_enabled') is True and body.get('smtp_host') == 'smtp.office365.com'
          and body.get('smtp_port') == '587' and body.get('smtp_user') == 'shiulj@boilermech.com' and body.get('smtp_pass') == 'pw-supa-17'
          and body.get('smtp_admin_email') == 'shiulj@boilermech.com' and body.get('smtp_sender_name') == 'BoilerMech Logistics')
    keys = ('confirmation', 'invite', 'magic_link', 'email_change', 'recovery', 'reauthentication')
    check('… all six templates and subjects', all(body.get(f'mailer_templates_{k}_content') and body.get(f'mailer_subjects_{k}') for k in keys))
    check('… the Supabase variables kept as Supabase expects', '{{ .Token }}' in body['mailer_templates_confirmation_content'] and '{{ .Token }}' in body['mailer_templates_reauthentication_content']
          and '{{ .NewEmail }}' in body['mailer_templates_email_change_content'])
    check('… and the Site URL', body.get('site_url') == 'http://192.168.1.20:18765')
    check('the result says what was done', r['project'] == 'ovfqhqwbfhjnxmtcktnh' and r['smtp'] and r['templates'] == 6 and r['verified'] == 6, r)
    check('the token is not written anywhere', 'sbp_' not in ed.MAIL_FILE.read_text())
    ed.save_settings({'mode': 'graph', 'from': 'shiulj@boilermech.com', 'tenant': 't.onmicrosoft.com', 'clientId': '11111111-2222-3333-4444-555555555555', 'secret': 's'})
    try:
        sb.apply('sbp_' + 'a1' * 20)
        check('Supabase needs an SMTP account (Graph cannot be used by Supabase)', False)
    except sb.SetupError as exc:
        check('Supabase needs an SMTP account (Graph cannot be used by Supabase)', 'SMTP' in str(exc))
    r = sb.apply('sbp_' + 'a1' * 20, include_smtp=False)
    check('… or the templates only', r['templates'] == 6 and r['smtp'] is None)
finally:
    sb.urllib.request.urlopen = real_open
    os.environ['BOILERMECH_DATABASE_URL'] = os.environ.pop('BOILERMECH_DATABASE_URL_SAVE')
    ed.MAIL_FILE = REAL_FILE

# ── the page ────────────────────────────────────────────────────────────────────────────────────────
html = open(os.path.join(ROOT, 'web/admin.html'), encoding='utf-8').read()
js = open(os.path.join(ROOT, 'web/admin_mail.js'), encoding='utf-8').read()
check('one button saves and sends the test', 'id="mailSaveTest"' in html and 'await save();' in js and 'await test()' in js)
# 1C23: Power Automate only — the mail account, Graph and “Supabase e-mails” choices are gone from the page
check('Power Automate only on the page', 'id="mailFlow"' in html and 'value="smtp"' not in html and 'value="graph"' not in html and 'id="mailTenant"' not in html)
check('no Supabase e-mail setup on the page any more', 'id="supaToken"' not in html and "api('supabase-email'" not in js)
srv_py = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
check('the Supabase setup is behind user management', srv_py.index("url=='/api/auth/supabase-email'") > srv_py.index("if not access.can_manage_users(user):return self.respond(403"))

# ── V1C·18: what the person setting it up sees, and e-mails that Outlook draws correctly ────────────────
g = {'SMTP_HOST': 'smtp.gmail.com', 'SMTP_PASSWORD': 'my-gmail-pw13'}
msg = ed.explain(smtplib.SMTPAuthenticationError(535, b'5.7.8 Username and Password not accepted'), g)
check('Gmail with the normal password: says an App password is needed, and that 13 characters is not one', 'App password' in msg and '13 characters' in msg and 'my-gmail' not in msg, msg)
msg = ed.explain(smtplib.SMTPAuthenticationError(535, b'5.7.139 Authentication unsuccessful, SmtpClientAuthentication is disabled for the Tenant.'), {'SMTP_HOST': 'smtp.office365.com', 'SMTP_USER': 'autopro@boilermech.com'})
check('Microsoft 365 switched off for the whole company: says the password is fine and who must switch it on', 'whole company' in msg and 'password and the server are fine' in msg and 'autopro@boilermech.com' in msg, msg)
class Drop(smtplib.SMTP):
    pass
class FakeServer:
    def login(self, u, p):
        raise smtplib.SMTPServerDisconnected('Connection unexpectedly closed')
try:
    ed._login(FakeServer(), {'SMTP_USER': 'a', 'SMTP_PASSWORD': 'b'})
    check('a server that hangs up while signing in counts as a refused sign-in', False)
except smtplib.SMTPAuthenticationError:
    check('a server that hangs up while signing in counts as a refused sign-in', True)
import supabase_email_setup as sb2   # noqa: E402
try:
    sb2.apply('x' * 13)
except sb2.SetupError as exc:
    check('a wrong token: says how many characters were pasted', '13 characters' in str(exc) and 'sbp_' in str(exc), exc)
h = et.notice('Mr Tan', 'Invoice review INV-1 — waiting for your check', 'Invoice review: INV-1\nSupplier: ACME', 'http://127.0.0.1:18765/index.html#open=verification:x')
check('Outlook: a fixed 560 px frame for Word, cells with bgcolor, no padding on the link of the button', '<!--[if mso]><table role="presentation" width="560"' in h and 'bgcolor="#0d9488"' in h
      and 'padding:13px 26px' in h and 'display:inline-block;padding:' not in h and '<div style="padding' not in h, h[:200])
check('… every text cell has an exact line height', h.count('mso-line-height-rule:exactly') >= 6)
for t in et.supabase_templates():
    check('Supabase template keeps its variables: ' + t['key'], ('{{ .ConfirmationURL }}' in t['html'] or t['key'] in ('reauthentication', 'confirmation', 'magic_link')) and ('{{ .Token }}' in t['html'] if t['key'] in ('confirmation', 'magic_link', 'reauthentication') else True))

print(f'V1C17 MAIL TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
