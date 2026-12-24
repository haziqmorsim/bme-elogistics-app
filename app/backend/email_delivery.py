"""BoilerMech e-mail: approval notifications (AI Verification, Quotation), sign-up and password codes.

Two ways to send, chosen on User Management → E-mail notifications (stored in .env.mail beside this file):
  · SMTP — any mail account: Microsoft 365 / Outlook, Gmail, Resend, Brevo, the company's own server.
  · Microsoft 365 (Graph) — the Microsoft 365 mailbox through Microsoft Graph with an app registration
    (no SMTP password; keeps working when Microsoft switches basic SMTP sign-in off for the tenant).
  · Power Automate (1C23) — BoilerMech builds the whole e-mail and hands it to a Power Automate flow of the sender
    mailbox (“When an HTTP request is received” → Office 365 Outlook “Send an email (V2)” → Response). No SMTP, no app
    registration; the flow address (it holds its own key) is kept like a password.
Never log or return passwords, client secrets or codes. Every failure becomes a MailError with a plain reason.
"""
import json
import os
import re
import smtplib
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path


class MailError(Exception):
    pass


MAIL_FILE = Path(__file__).resolve().parent.parent / '.env.mail'
DEFAULT_FILE = MAIL_FILE   # V1C·20: only the real program folder uses the copy kept in the database (tests use other files)
KEYS = ('MAIL_MODE', 'SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM', 'SMTP_SECURITY', 'SMTP_SENDER_NAME',
        'GRAPH_TENANT', 'GRAPH_CLIENT_ID', 'GRAPH_CLIENT_SECRET', 'PA_FLOW_URL', 'BM_PUBLIC_URL')
SENDER_NAME = 'BoilerMech Logistics'


def settings():
    config = {}
    if MAIL_FILE.is_file():
        for line in MAIL_FILE.read_text(encoding='utf-8-sig').splitlines():
            if '=' in line and not line.strip().startswith('#'):
                k, v = line.split('=', 1)
                config[k.strip()] = v.strip()
    elif MAIL_FILE == DEFAULT_FILE:
        # V1C·20: a new version in a new folder has no .env.mail yet — the database keeps a copy of the settings
        try:
            import mail_store
            config = mail_store.load()
            if mail_store._usable(config):
                mail_store.write_file(MAIL_FILE, config)
        except Exception:   # noqa: BLE001
            config = {}
    return {k: os.environ.get(k, v) for k, v in config.items()} | {k: os.environ[k] for k in KEYS if k in os.environ}


def _ok(v):
    return bool(v) and 'CHANGE_ME' not in v


def mode(c=None):
    c = c if c is not None else settings()
    m = c.get('MAIL_MODE', 'smtp')
    return m if m in ('graph', 'flow') else 'smtp'


FLOW_HOSTS = ('.logic.azure.com', '.powerplatform.com', '.powerautomate.com')


def flow_url_ok(url):
    """An HTTP-trigger address of Power Automate / Logic Apps (https, Microsoft host, with its key)."""
    try:
        u = urllib.parse.urlsplit(str(url or '').strip())
    except ValueError:
        return False
    host = (u.hostname or '').lower()
    return u.scheme == 'https' and any(host.endswith(h) for h in FLOW_HOSTS) and len(u.path) > 5 and not any(ch.isspace() for ch in str(url))


def configured():
    c = settings()
    if mode(c) == 'flow':
        return flow_url_ok(c.get('PA_FLOW_URL')) and _ok(c.get('SMTP_FROM'))
    if mode(c) == 'graph':
        return all(_ok(c.get(k)) for k in ('GRAPH_TENANT', 'GRAPH_CLIENT_ID', 'GRAPH_CLIENT_SECRET', 'SMTP_FROM'))
    if c.get('SMTP_SECURITY') == 'relay':      # 1D15: the company's internal mail relay (no sign-in, inside the network only)
        return all(_ok(c.get(k)) for k in ('SMTP_HOST', 'SMTP_PORT', 'SMTP_FROM'))
    return all(_ok(c.get(k)) for k in ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM')) and c.get('SMTP_SECURITY', 'starttls') in ('starttls', 'ssl')


def ensure_configured(purpose='code'):
    if not configured():
        if purpose == 'code':
            raise MailError('Email verification is temporarily unavailable. Please contact your system administrator.')
        raise MailError('E-mail is not set up yet: fill in the mail account and press “Save e-mail settings” first.')


# ── SMTP ─────────────────────────────────────────────────────────────────────────────────────────────
def _reply(exc):
    """The server's own words (code and text), short — never anything we sent."""
    code = getattr(exc, 'smtp_code', None)
    raw = getattr(exc, 'smtp_error', b'')
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        try:
            code, raw = next(iter(exc.recipients.values()))
        except Exception:   # noqa: BLE001
            pass
    text = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else str(raw or '')
    text = re.sub(r'\s+', ' ', text).strip()
    return code, text[:180]


def explain(exc, c=None):
    """A failure in words the person setting it up can act on."""
    c = c or settings()
    host = (c.get('SMTP_HOST') or '').lower()
    ms = 'office365' in host or 'outlook' in host
    code, said = _reply(exc)
    tail = f' (server said: {code} {said})' if said else ''
    low = said.lower()
    if isinstance(exc, smtplib.SMTPAuthenticationError) or code in (534, 535):
        if '5.7.139' in said and 'security defaults' in low:
            return ('Microsoft 365 “Security defaults” block a password for SMTP in this company. Choose “Microsoft 365 (Graph)” '
                    'below, which needs no SMTP password.' + tail)
        if '5.7.139' in said or 'smtpclientauthentication is disabled' in low:
            where = 'the whole company (tenant)' if 'tenant' in low else 'this mailbox'
            return ('The password and the server are fine — Microsoft 365 has “Authenticated SMTP” switched off for ' + where + '. '
                    'A Microsoft 365 administrator switches it on for this one mailbox: Microsoft 365 admin center → Users → Active users → '
                    + (c.get('SMTP_USER') or 'the account') + ' → Mail → Manage email apps → tick “Authenticated SMTP” → Save changes '
                    '(it can take up to an hour). Then press “Save and send a test” again. Or choose “Power Automate” above (a flow of the mailbox sends the e-mails — no SMTP needed).' + tail)
        if '5.7.30' in said or 'basic authentication is not supported' in low:
            return ('Microsoft 365 no longer accepts a password for SMTP on this tenant. Choose “Power Automate” or “Microsoft 365 (Graph)” above.' + tail)
        if 'gmail' in host or 'google' in host:
            acct, frm = (c.get('SMTP_USER') or '').strip().lower(), (c.get('SMTP_FROM') or '').strip().lower()
            if frm.endswith(('@gmail.com', '@googlemail.com')) and acct != frm:
                # V1C·20: the App password belongs to the Gmail address — signing in as another account always fails
                return ('Gmail refused the sign-in because “Account (sign-in)” is ' + (c.get('SMTP_USER') or 'empty') + ', but the App password '
                        'belongs to ' + c.get('SMTP_FROM', '') + '. Put ' + c.get('SMTP_FROM', '') + ' in “Account (sign-in)” too, then press '
                        '“Save and send a test”.' + tail)
            n = len(re.sub(r'\s', '', c.get('SMTP_PASSWORD') or ''))
            return ('Gmail refused the sign-in. Gmail needs an App password, not the normal Gmail password: turn on 2-Step Verification, '
                    'then open myaccount.google.com/apppasswords, create one and paste its 16 letters here'
                    + (f' (the saved password has {n} characters, so it is not an App password)' if n and n != 16 else '') + '.' + tail)
        if 'application-specific password' in low or '5.7.9' in said:
            return ('This account uses two-step sign-in: create an app password in the account’s security settings and use it here.' + tail)
        if ms:
            return ('Microsoft 365 refused the account or the password. Check the password (with two-step sign-in, an app password). '
                    'If the company uses Microsoft “Security defaults”, a password for SMTP is blocked — choose “Power Automate” or “Microsoft 365 (Graph)” above.' + tail)
        return 'The mail server refused the account or the password. Check both (with two-step sign-in, use an app password).' + tail
    if isinstance(exc, smtplib.SMTPSenderRefused) or '5.7.60' in said or 'sendasdenied' in low.replace(' ', ''):
        return ('The mail server will not send as this sender address. Use the account’s own address as the sender '
                '(or give the account “Send as” rights for it).' + tail)
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return 'The mail server refused the recipient address.' + tail
    if isinstance(exc, smtplib.SMTPNotSupportedError):
        return 'The mail server does not accept this kind of sign-in on this port. Try port 587 with STARTTLS, or 465 with SSL.' + tail
    if isinstance(exc, ssl.SSLError):
        return 'The secure connection failed: port 587 goes with STARTTLS, port 465 with SSL. Check the pair.'
    if isinstance(exc, socket.gaierror):
        return 'The SMTP server name was not found. Check the spelling (for example smtp.office365.com) and the internet connection.'
    if isinstance(exc, (socket.timeout, TimeoutError, ConnectionRefusedError, ConnectionResetError)):
        return ('The mail server did not answer. Check the internet connection, the server name and the port; a firewall or antivirus '
                'may block outgoing port ' + str(c.get('SMTP_PORT') or '587') + '.')
    if isinstance(exc, smtplib.SMTPException):
        return 'The mail server refused the message.' + tail
    return 'E-mail delivery failed: ' + type(exc).__name__ + '.'


def _login(server, c):
    # a server that hangs up in the middle of signing in (Gmail after a wrong password) refused the sign-in
    try:
        server.login(c['SMTP_USER'], c['SMTP_PASSWORD'])
    except smtplib.SMTPServerDisconnected:
        raise smtplib.SMTPAuthenticationError(535, b'The server closed the connection during sign-in') from None


def _smtp(msg, c):
    port = int(c['SMTP_PORT'])
    if c.get('SMTP_SECURITY') == 'relay':
        with smtplib.SMTP(c['SMTP_HOST'], port, timeout=15) as server:
            server.send_message(msg)
        return
    context = ssl.create_default_context()
    if c.get('SMTP_SECURITY', 'starttls') == 'ssl':
        with smtplib.SMTP_SSL(c['SMTP_HOST'], port, timeout=15, context=context) as server:
            _login(server, c)
            server.send_message(msg)
    else:
        with smtplib.SMTP(c['SMTP_HOST'], port, timeout=15) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            _login(server, c)
            server.send_message(msg)


# ── Microsoft Graph ──────────────────────────────────────────────────────────────────────────────────
_TOKEN = {}
GRAPH_LOGIN = 'https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token'
GRAPH_SEND = 'https://graph.microsoft.com/v1.0/users/{sender}/sendMail'


def _http(url, data, headers, timeout=15):
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 — fixed Microsoft endpoints
        body = r.read()
        return r.status, body


def _graph_error(status, body):
    try:
        j = json.loads(body or b'{}')
    except ValueError:
        j = {}
    err = j.get('error')
    code = (err.get('code') if isinstance(err, dict) else err) or ''
    desc = (err.get('message') if isinstance(err, dict) else j.get('error_description')) or ''
    desc = re.sub(r'\s+', ' ', str(desc))[:160]
    low = (str(code) + ' ' + desc).lower()
    if 'invalid_client' in low or 'aadsts7000215' in low or 'aadsts7000222' in low:
        return 'Microsoft refused the app: the client secret is wrong or has expired. Create a new client secret and paste its Value.'
    if 'aadsts700016' in low or 'unauthorized_client' in low:
        return 'Microsoft does not know this Application (client) ID in this tenant. Check the tenant ID and the client ID.'
    if 'aadsts90002' in low or 'tenant' in low and status == 400:
        return 'The Directory (tenant) ID was not found. Copy it from the app registration’s Overview page.'
    if status == 403 or 'accessdenied' in low or 'authorization_requestdenied' in low:
        return ('The app may not send mail yet: in the app registration add Microsoft Graph → Application permission “Mail.Send” and press '
                '“Grant admin consent”.' + (f' (Microsoft said: {desc})' if desc else ''))
    if status == 404 or 'mailboxnotenabled' in low or 'resourcenotfound' in low or 'erroritemnotfound' in low:
        return 'Microsoft 365 has no mailbox for the sender address. Use a licensed Microsoft 365 mailbox as the sender.'
    return f'Microsoft Graph refused the message (HTTP {status}{": " + desc if desc else ""}).'


def _graph_token(c):
    key = (c['GRAPH_TENANT'], c['GRAPH_CLIENT_ID'])
    t = _TOKEN.get(key)
    if t and t['exp'] > time.time() + 60:
        return t['tok']
    data = urllib.parse.urlencode({'client_id': c['GRAPH_CLIENT_ID'], 'client_secret': c['GRAPH_CLIENT_SECRET'],
                                   'scope': 'https://graph.microsoft.com/.default', 'grant_type': 'client_credentials'}).encode()
    try:
        status, body = _http(GRAPH_LOGIN.format(tenant=urllib.parse.quote(c['GRAPH_TENANT'], safe='')), data,
                             {'Content-Type': 'application/x-www-form-urlencoded'})
    except urllib.error.HTTPError as exc:
        raise MailError(_graph_error(exc.code, exc.read())) from None
    except (urllib.error.URLError, OSError) as exc:
        raise MailError('Microsoft could not be reached. Check the internet connection.') from exc
    j = json.loads(body)
    _TOKEN[key] = {'tok': j['access_token'], 'exp': time.time() + int(j.get('expires_in', 3000))}
    return j['access_token']


def _graph(msg, c):
    plain = msg.get_body(('plain',))
    html_part = msg.get_body(('html',))
    content, kind = (html_part.get_content(), 'HTML') if html_part is not None else ((plain.get_content() if plain is not None else ''), 'Text')
    to = [a.strip() for a in str(msg['To'] or '').split(',') if a.strip()]
    payload = {'message': {'subject': str(msg['Subject'] or ''), 'body': {'contentType': kind, 'content': content},
                           'toRecipients': [{'emailAddress': {'address': a}} for a in to]}, 'saveToSentItems': False}
    if kind == 'HTML' and 'cid:bm-logo' in content and LOGO_FILE.is_file():   # V1C·20: the logo inside the e-mail
        import base64
        payload['message']['attachments'] = [{'@odata.type': '#microsoft.graph.fileAttachment', 'name': 'boilermech-energy-logo.png',
                                              'contentType': 'image/png', 'isInline': True, 'contentId': 'bm-logo',
                                              'contentBytes': base64.b64encode(LOGO_FILE.read_bytes()).decode('ascii')}]
    tok = _graph_token(c)
    try:
        _http(GRAPH_SEND.format(sender=urllib.parse.quote(c['SMTP_FROM'], safe='@.')), json.dumps(payload).encode(),
              {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            _TOKEN.clear()
        raise MailError(_graph_error(exc.code, exc.read())) from None
    except (urllib.error.URLError, OSError) as exc:
        raise MailError('Microsoft could not be reached. Check the internet connection.') from exc


# ── Power Automate (1C23) ────────────────────────────────────────────────────────────────────────────
FLOW_SCHEMA = {'type': 'object', 'properties': {'to': {'type': 'string'}, 'subject': {'type': 'string'}, 'html': {'type': 'string'},
                                                 'text': {'type': 'string'}, 'from': {'type': 'string'}, 'kind': {'type': 'string'}},
               'required': ['to', 'subject', 'html']}


def _flow_error(status, body):
    try:
        j = json.loads(body or b'{}')
    except ValueError:
        j = {}
    err = j.get('error') if isinstance(j.get('error'), dict) else {}
    code, desc = str(err.get('code') or ''), re.sub(r'\s+', ' ', str(err.get('message') or ''))[:200]
    said = f' (Power Automate said: {code}{": " if code and desc else ""}{desc})' if (code or desc) else ''
    low = (code + ' ' + desc).lower()
    if status in (401, 403) or 'signature' in low or 'authorization' in low:
        return ('Power Automate did not accept the flow address. Copy the HTTP URL again from the trigger “When an HTTP request is received” '
                '(it changes when the trigger is changed) and check that “Who can trigger the flow” is “Anyone”.' + said)
    if status == 404 or 'notfound' in low or 'disabled' in low or 'notenabled' in low or status == 409:
        return 'The flow was not found or is turned off. In Power Automate open the flow and press “Turn on”, then copy its HTTP URL again.' + said
    if status == 429:
        return 'Power Automate says too many runs at once. Wait a minute and send again.' + said
    if status == 400:
        return ('The flow did not accept the e-mail. In the trigger, paste the request body JSON schema shown on this page again.' + said)
    if status in (500, 502, 504):
        return ('The flow ran but did not send the e-mail. In Power Automate open the flow → 28-day run history → the failed run shows the '
                'reason (often the Outlook connection needs signing in again as the sender mailbox).' + said)
    return f'Power Automate refused the e-mail (HTTP {status}).' + said


def _flow(msg, c):
    plain = msg.get_body(('plain',))
    html_part = msg.get_body(('html',))
    text = plain.get_content() if plain is not None else ''
    html = html_part.get_content() if html_part is not None else '<pre style="font-family:Segoe UI,Arial,sans-serif;white-space:pre-wrap">' + \
        text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;') + '</pre>'
    try:   # Outlook through Power Automate cannot carry the logo inside the e-mail: use the public copy of the same picture
        import email_templates
        html = html.replace('cid:bm-logo', email_templates.LOGO_URL)
    except Exception:   # noqa: BLE001
        pass
    to_list = [a.strip() for a in str(msg['To'] or '').split(',') if a.strip()]
    # 1C96: only the people the e-mail is for — the sender mailbox (autopro@…) is no longer added to each one (1C26 did). What
    # was sent stays in that mailbox's Sent Items and under User Management → Recent e-mails. An e-mail meant for the
    # mailbox itself (a new registration to approve) still goes there.
    own = str(c.get('SMTP_FROM') or '').strip().lower()
    to_list = [a for a in to_list if a.lower() != own] or to_list
    to = ';'.join(to_list)
    body = {'to': to, 'subject': str(msg['Subject'] or ''), 'html': html, 'text': text, 'from': c.get('SMTP_FROM', ''),
            'kind': getattr(msg, 'bm_kind', '')}
    try:
        status, _ = _http(c['PA_FLOW_URL'].strip(), json.dumps(body).encode('utf-8'), {'Content-Type': 'application/json'}, timeout=60)
    except urllib.error.HTTPError as exc:
        raise MailError(_flow_error(exc.code, exc.read())) from None
    except (urllib.error.URLError, OSError) as exc:
        raise MailError('Power Automate could not be reached. Check the internet connection.') from exc
    if status not in (200, 201, 202, 204):
        raise MailError(_flow_error(status, b''))


def _deliver(msg):
    c = settings()
    if mode(c) == 'flow':
        return _flow(msg, c)
    if mode(c) == 'graph':
        return _graph(msg, c)
    try:
        _smtp(msg, c)
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        raise MailError(explain(exc, c)) from exc


# ── V1C·20: what was sent — every e-mail recorded (to, subject, kind, sent / failed + reason). Never a code or a body.
LOG_DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'


def log_mail(to, subject, kind, status, detail=''):
    if MAIL_FILE != DEFAULT_FILE and os.environ.get('BM_MAIL_LOG') != '1':
        return   # tests with their own mail file keep their own database untouched
    try:
        import datetime
        import db_backend as dbb
        with dbb.connect(LOG_DB, timeout=8) as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS bm_mail_log (id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                at TEXT NOT NULL, recipient TEXT NOT NULL, subject TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '')''')
            conn.execute('INSERT INTO bm_mail_log(at,recipient,subject,kind,status,detail) VALUES(?,?,?,?,?,?)',
                         (datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), str(to)[:254], str(subject)[:200],
                          str(kind)[:40], str(status)[:20], str(detail or '')[:400]))
            conn.commit()
    except Exception:   # noqa: BLE001 — a log problem never stops an e-mail
        pass


def mail_log(limit=50):
    try:
        import db_backend as dbb
        with dbb.connect(LOG_DB, timeout=8) as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS bm_mail_log (id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                at TEXT NOT NULL, recipient TEXT NOT NULL, subject TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '')''')
            rows = conn.execute('SELECT at,recipient,subject,kind,status,detail FROM bm_mail_log ORDER BY id DESC LIMIT ?', (int(limit),)).fetchall()
        return [{'at': r[0], 'to': r[1], 'subject': r[2], 'kind': r[3], 'status': r[4], 'detail': r[5]} for r in rows]
    except Exception:   # noqa: BLE001
        return []


def _send_logged(msg, kind):
    msg.bm_kind = str(kind)[:40]   # for the Power Automate flow (not a header — nothing extra goes out by SMTP)
    try:
        _deliver(msg)
    except MailError as exc:
        log_mail(msg['To'], msg['Subject'], kind, 'failed', str(exc))
        raise
    log_mail(msg['To'], msg['Subject'], kind, 'sent')


def _message(recipient, subject):
    c = settings()
    msg = EmailMessage()
    msg['From'] = formataddr((c.get('SMTP_SENDER_NAME') or SENDER_NAME, c['SMTP_FROM']))
    msg['To'] = recipient
    msg['Subject'] = subject[:200]
    msg['Date'] = formatdate(localtime=True)
    msg['Message-ID'] = make_msgid(domain=(c['SMTP_FROM'].split('@')[-1] or 'boilermech.local'))
    msg['Auto-Submitted'] = 'auto-generated'   # an out-of-office reply is not sent back to a notification
    return msg


# V1C·16: approval notifications (AI Verification, Quotation) use the same account
LOGO_FILE = Path(__file__).resolve().parent.parent / 'web' / 'boilermech_energy_logo.png'


def _add_html(msg, html_body):
    """The designed e-mail beside the plain text; the BoilerMech Energy logo goes inside the e-mail (cid:bm-logo)."""
    msg.add_alternative(html_body, subtype='html')
    if 'cid:bm-logo' in html_body and LOGO_FILE.is_file():
        part = msg.get_body(('html',))
        part.add_related(LOGO_FILE.read_bytes(), 'image', 'png', cid='<bm-logo>', filename='boilermech-energy-logo.png', disposition='inline')


def send_notice(recipient, subject, text, html_body=None, kind='notice'):
    ensure_configured('notice')
    msg = _message(recipient, subject)
    msg.set_content(text)
    if html_body:
        _add_html(msg, html_body)   # the designed e-mail, plain text beside it
    _send_logged(msg, kind)


def public_settings():
    """What the admin page may show: never the password or the client secret."""
    c = settings()
    return {'configured': configured(), 'mode': mode(c), 'host': c.get('SMTP_HOST', ''), 'port': c.get('SMTP_PORT', '587'), 'user': c.get('SMTP_USER', ''),
            'from': c.get('SMTP_FROM', ''), 'security': c.get('SMTP_SECURITY', 'starttls'), 'link': c.get('BM_PUBLIC_URL', ''),
            'senderName': c.get('SMTP_SENDER_NAME') or SENDER_NAME,
            'hasPassword': _ok(c.get('SMTP_PASSWORD', '')), 'tenant': c.get('GRAPH_TENANT', ''), 'clientId': c.get('GRAPH_CLIENT_ID', ''),
            'hasSecret': _ok(c.get('GRAPH_CLIENT_SECRET', '')), 'hasFlow': flow_url_ok(c.get('PA_FLOW_URL')),
            'flowHost': (urllib.parse.urlsplit(c.get('PA_FLOW_URL', '')).hostname or '') if flow_url_ok(c.get('PA_FLOW_URL')) else '',
            'flowSchema': json.dumps(FLOW_SCHEMA, indent=2)}


def save_settings(data):
    """Write .env.mail (admin only). An empty password / client secret keeps the saved one."""
    c = settings()
    clean = lambda v, n=200: str(v or '').strip().replace('\n', '').replace('\r', '')[:n]   # noqa: E731
    m = clean(data.get('mode'), 10)
    m = m if m in ('graph', 'flow') else 'smtp'
    flow = str(data.get('flowUrl') or '').strip()[:2000] or c.get('PA_FLOW_URL', '')
    host, port, user = clean(data.get('host')), clean(data.get('port'), 6) or '587', clean(data.get('user'))
    frm, sec = clean(data.get('from')) or user, clean(data.get('security'), 10) or 'starttls'
    name = clean(data.get('senderName'), 80) or SENDER_NAME
    pw = str(data.get('password') or '').replace('\n', '').replace('\r', '')[:300] or c.get('SMTP_PASSWORD', '')
    tenant, client = clean(data.get('tenant'), 80), clean(data.get('clientId'), 80)
    secret = str(data.get('secret') or '').replace('\n', '').replace('\r', '').strip()[:300] or c.get('GRAPH_CLIENT_SECRET', '')
    if m == 'smtp' and ('gmail' in host.lower() or 'google' in host.lower()) and re.fullmatch(r'[^@\s]+@(gmail|googlemail)\.com', frm or '', re.I) \
            and user.lower() != frm.lower():
        user = frm   # V1C·20: a Gmail App password signs in only as its own Gmail address (the browser may have filled in another login)
    if re.search(r'[\r\n=<>"]', name):
        raise MailError('The sender name is plain words, such as BoilerMech Logistics.')
    if not frm or '@' not in frm or any(ch.isspace() or ch == '=' for ch in frm):
        raise MailError('The sender address must be an e-mail address (for example shiulj@boilermech.com).')
    if m == 'flow':
        # 1C23: Power Automate is the only way now — the old SMTP account (and its password) and Graph secret are removed
        host = user = pw = tenant = client = secret = ''
        port, sec = '587', 'starttls'
        if not flow_url_ok(flow):
            raise MailError('Paste the HTTP URL of the flow: in Power Automate open the trigger “When an HTTP request is received” after saving '
                            'the flow and copy “HTTP URL” (it starts with https:// and ends in a long key).')
    elif m == 'graph':
        if not re.fullmatch(r'[A-Za-z0-9.-]{3,80}', tenant or ''):
            raise MailError('Fill in the Directory (tenant) ID — on the app registration’s Overview page.')
        if not re.fullmatch(r'[0-9a-fA-F-]{32,40}', client or ''):
            raise MailError('Fill in the Application (client) ID — on the app registration’s Overview page.')
        if not secret:
            raise MailError('Paste the client secret’s Value (Certificates & secrets → New client secret).')
    else:
        if not host or not user:
            raise MailError('Fill in the SMTP server and the account.')
        if not re.fullmatch(r'[A-Za-z0-9.-]+', host):
            raise MailError('The SMTP server is a name such as smtp.office365.com.')
        if any(ch.isspace() or ch == '=' for ch in user):
            raise MailError('The account is an e-mail address or a user name (no spaces).')
        if not port.isdigit() or not 0 < int(port) < 65536:
            raise MailError('The SMTP port is a number such as 587 or 465.')
        if sec not in ('starttls', 'ssl'):
            raise MailError('Security is STARTTLS (port 587) or SSL (port 465).')
        if not pw:
            raise MailError('Fill in the password of the mail account.')
    link = clean(data.get('link'), 200).rstrip('/')
    if link and not re.fullmatch(r'https?://[A-Za-z0-9.\-]+(?::\d{1,5})?(?:/[A-Za-z0-9._~/\-]*)?', link):
        raise MailError('The link address looks like http://192.168.1.20:18765 (the address people open BoilerMech with).')
    lines = ['# BoilerMech e-mail (approval notifications, sign-up codes). Written by the admin page. Keep private — do not forward.',
             f'MAIL_MODE={m}', f'SMTP_FROM={frm}', f'SMTP_SENDER_NAME={name}',
             f'SMTP_HOST={host}', f'SMTP_PORT={port}', f'SMTP_USER={user}', f'SMTP_PASSWORD={pw}', f'SMTP_SECURITY={sec}',
             f'GRAPH_TENANT={tenant}', f'GRAPH_CLIENT_ID={client}', f'GRAPH_CLIENT_SECRET={secret}', f'PA_FLOW_URL={flow}']
    if link:
        lines.append(f'BM_PUBLIC_URL={link}')
    MAIL_FILE.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    try:
        os.chmod(MAIL_FILE, 0o600)
    except OSError:
        pass
    if MAIL_FILE == DEFAULT_FILE:
        try:   # V1C·20: keep a copy in the database, so the next version (a new folder) still sends e-mail
            import mail_store
            mail_store.save({ln.split('=', 1)[0]: ln.split('=', 1)[1] for ln in lines if '=' in ln and not ln.startswith('#')})
        except Exception as exc:   # noqa: BLE001
            print('E-mail settings: no database copy:', type(exc).__name__)
    _TOKEN.clear()
    return public_settings()


def send_code(recipient, code, purpose, name='', base=''):
    """V1C·20: the code e-mail has the same build as the approval e-mails (which company mail filters let through):
    a greeting with the person's name, a small table, a button that opens BoilerMech, the same footer. No big
    "one-time password" block — Microsoft 365 holds back external e-mails that look like a password-reset OTP."""
    ensure_configured('code')
    reg = purpose == 'registration'
    who = str(name or '').strip() or recipient
    # V1C·21: no 'password' / 'code' / 'OTP' words in the subject or the opening — those, from an outside Gmail
    # sender, are what Microsoft 365 treats as a phishing reset mail. It reads like the approval e-mails.
    subject = ('BoilerMech · confirm your e-mail address — ' if reg else 'BoilerMech · your sign-in help request — ') + who
    link = (os.environ.get('BM_PUBLIC_URL') or settings().get('BM_PUBLIC_URL') or base or '').rstrip('/')
    page = (link + ('/register.html' if reg else '/sign-in-help.html')) if link else ''
    msg = _message(recipient, subject)
    msg.set_content(f'Hello {who},\n\n'
                    + ('You registered for BoilerMech Logistics. Type this number on the registration page:' if reg
                       else 'You asked BoilerMech for sign-in help. Type this number on the page that asked for it:')
                    + f'\n\nNumber: {code}\nAccount: {recipient}\nValid: 10 minutes, once\n\n'
                    + (f'Open BoilerMech: {page}\n\n' if page else '')
                    + 'If you did not ask for this, ignore this e-mail.\n\n'
                    'BoilerMech Energy - Logistics system. This e-mail was sent automatically by the BoilerMech company system.')
    try:
        import email_templates
        _add_html(msg, email_templates.code(code, purpose, name=who, account=recipient, link=page))
    except Exception:   # noqa: BLE001
        pass
    _send_logged(msg, 'sign-up code' if purpose == 'registration' else 'password reset code')
