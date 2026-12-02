"""V1C·17 — set up the Supabase e-mails from BoilerMech, in one step.

Supabase Authentication sends its own e-mails (Confirm sign up, Invite user, Magic link, Change e-mail address, Reset
password, Reauthentication). Supabase lets a project edit them only once it sends through its own mail account (custom
SMTP), and without one it sends at most a couple of e-mails an hour, only to the project's team members.

This module takes a Supabase personal access token (used once, never stored) and, through the Supabase Management API,
  · switches on custom SMTP with the SAME mail account BoilerMech uses (User Management → E-mail notifications),
  · writes the six BoilerMech-designed templates and their subjects,
  · sets the Site URL to the address people open BoilerMech with (when one is saved).
The project is the one BoilerMech's database belongs to (read from BOILERMECH_DATABASE_URL).
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

import email_delivery
import email_templates

API = 'https://api.supabase.com/v1/projects/{ref}/config/auth'


class SetupError(Exception):
    pass


def project_ref(dsn=None):
    """db.<ref>.supabase.co, or the pooler user postgres.<ref>."""
    dsn = dsn if dsn is not None else os.environ.get('BOILERMECH_DATABASE_URL', '')
    try:
        u = urllib.parse.urlsplit(dsn.strip())
    except ValueError:
        return ''
    host, user = (u.hostname or '').lower(), urllib.parse.unquote(u.username or '')
    m = re.fullmatch(r'db\.([a-z0-9]{15,30})\.supabase\.(?:co|com)', host)
    if m:
        return m.group(1)
    m = re.fullmatch(r'postgres\.([a-z0-9]{15,30})', user)
    return m.group(1) if m and host.endswith(('.supabase.com', '.supabase.co')) else ''


def payload(include_smtp=True):
    c = email_delivery.settings()
    body = {}
    if include_smtp:
        if email_delivery.mode(c) != 'smtp' or not email_delivery.configured():
            raise SetupError('Supabase sends through SMTP: first save a working SMTP account above (and send a test e-mail).')
        body.update({'external_email_enabled': True, 'smtp_admin_email': c['SMTP_FROM'], 'smtp_host': c['SMTP_HOST'],
                     'smtp_port': str(c['SMTP_PORT']), 'smtp_user': c['SMTP_USER'], 'smtp_pass': c['SMTP_PASSWORD'],
                     'smtp_sender_name': c.get('SMTP_SENDER_NAME') or email_delivery.SENDER_NAME})
    for t in email_templates.supabase_templates():
        body[f"mailer_subjects_{t['key']}"] = t['subject']
        body[f"mailer_templates_{t['key']}_content"] = t['html']
    link = (c.get('BM_PUBLIC_URL') or '').strip()
    if link:
        body['site_url'] = link
    return body


def _call(method, ref, token, data=None):
    req = urllib.request.Request(API.format(ref=ref), method=method, data=None if data is None else json.dumps(data).encode(),
                                 headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:   # noqa: S310 — the fixed Supabase API
            return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as exc:
        try:
            msg = json.loads(exc.read() or b'{}').get('message') or ''
        except ValueError:
            msg = ''
        if exc.code == 401:
            raise SetupError('Supabase did not accept the access token. Create a new one at supabase.com → Account → Access Tokens and paste it.') from None
        said = (' Supabase said: “' + str(msg)[:200] + '”.') if msg else ''
        if exc.code == 404:
            raise SetupError('This access token does not see project ' + ref + ' (the project in the database address of this server). '
                             'When you create the token, pick this project under Resource access — its address in Supabase is '
                             'supabase.com/dashboard/project/' + ref + '.' + said) from None
        if exc.code == 403:
            raise SetupError('This access token is not allowed to ' + ('read' if method == 'GET' else 'change') + ' the Authentication settings of project '
                             + ref + '. Create a token for this project with Application services → Auth config: Read and write and '
                             'Project → Read and write (Supabase asks for “project_admin_write” to switch on the mail account).' + said) from None
        raise SetupError(f'Supabase refused the change (HTTP {exc.code}{": " + str(msg)[:160] if msg else ""}).') from None
    except (urllib.error.URLError, OSError) as exc:
        raise SetupError('Supabase could not be reached. Check the internet connection.') from exc


def apply(token, include_smtp=True):
    token = str(token or '').strip()
    if not re.fullmatch(r'sbp_[A-Za-z0-9_\-]{20,200}', token):
        raise SetupError(('That is ' + str(len(token)) + ' characters — not the access token itself. ' if token else '')
                         + 'Paste a Supabase personal access token: about 44 characters, starting with “sbp_”. Supabase shows it only once, '
                         'right after “Generate token” (supabase.com → Account → Access Tokens) — copy it there.')
    ref = project_ref()
    if not ref:
        raise SetupError('The Supabase project could not be read from the database address of this server.')
    body = payload(include_smtp)
    _call('GET', ref, token)     # 1C23: tells "cannot see the project" apart from "cannot change it"
    _call('PATCH', ref, token, body)
    now = _call('GET', ref, token)
    keys = [t['key'] for t in email_templates.supabase_templates()]
    done = [k for k in keys if (now.get(f'mailer_templates_{k}_content') or '').strip() == body[f'mailer_templates_{k}_content'].strip()]
    return {'project': ref, 'smtp': bool(now.get('smtp_host')) if include_smtp else None, 'smtpHost': now.get('smtp_host') or '',
            'sender': now.get('smtp_admin_email') or '', 'templates': len(keys), 'verified': len(done), 'siteUrl': now.get('site_url') or ''}
