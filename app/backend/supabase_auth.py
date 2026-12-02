"""V1C·20 — sign-up e-mails through Supabase Authentication.

When someone registers, Supabase Authentication sends the verification code (Authentication → Emails → "Confirm sign
up" / "Magic link or OTP" templates, from boilermechnotify@gmail.com through the SMTP set in Supabase). The person types
the code in BoilerMech; Supabase checks it. Only then does the administrator see the registration as verified.

Supabase is used only to prove the e-mail address belongs to the person: the BoilerMech password stays in BoilerMech
(hashed), and the account is still activated by the administrator. Needs only the project's public values
(supabase_public.json: URL and publishable key — made to be public; the tables are not readable with it).
"""
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

PUBLIC_FILE = Path(__file__).resolve().parent.parent / 'data'/'supabase_public.json'


class AuthMailError(Exception):
    pass


def config():
    c = {}
    try:
        c = json.loads(PUBLIC_FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        c = {}
    url = os.environ.get('SUPABASE_URL', c.get('url', '')).strip().rstrip('/')
    key = os.environ.get('SUPABASE_PUBLISHABLE_KEY', os.environ.get('SUPABASE_ANON_KEY', c.get('publishableKey', ''))).strip()
    if os.environ.get('BM_SUPABASE_SIGNUP', '0') != '1':   # 1C23: codes come from BoilerMech (Power Automate); Supabase only keeps the data
        return {}
    if not re.fullmatch(r'https://[a-z0-9]{15,30}\.supabase\.co', url) or not re.fullmatch(r'(sb_publishable_[A-Za-z0-9_\-]{10,120}|eyJ[A-Za-z0-9_\-.]{40,1200})', key):
        return {}
    return {'url': url, 'key': key}


def enabled():
    return bool(config())


def _call(path, body, timeout=20):
    c = config()
    if not c:
        raise AuthMailError('Supabase Authentication is not set up.')
    req = urllib.request.Request(c['url'] + '/auth/v1/' + path, data=json.dumps(body).encode('utf-8'), method='POST',
                                 headers={'apikey': c['key'], 'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read() or b'{}'
            try:
                return r.status, json.loads(raw)
            except ValueError:
                return r.status, {}
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read() or b'{}')
        except ValueError:
            data = {}
        return exc.code, data
    except (urllib.error.URLError, OSError) as exc:
        raise AuthMailError('Supabase could not be reached (' + type(exc).__name__ + '). Check the internet connection.') from None


def _reason(status, data):
    msg = str(data.get('msg') or data.get('message') or data.get('error_description') or data.get('error') or '')[:200]
    code = str(data.get('error_code') or data.get('code') or '')
    if status == 429 or 'rate' in code or 'rate limit' in msg.lower():
        return 'Too many codes were sent just now. Wait a minute and press “Resend code”.'
    if 'sending' in msg.lower() or code in ('unexpected_failure',) or status >= 500:
        return ('Supabase could not send the e-mail (' + (msg or f'error {status}') + '). The administrator checks Supabase → '
                'Authentication → Emails → SMTP Settings (Gmail App password).')
    if 'signup' in msg.lower() and 'not allowed' in msg.lower():
        return 'Sign-up is switched off in Supabase (Authentication → Sign In / Providers → Allow new users to sign up).'
    return msg or f'Supabase answered {status}.'


def send_code(email, name='', purpose='sign-up'):
    """Ask Supabase to e-mail a one-time code to this address (creates the Supabase sign-in user the first time)."""
    status, data = _call('otp', {'email': email, 'create_user': True, 'data': {'full_name': str(name or '')[:100]}})
    try:
        import email_delivery
        email_delivery.log_mail(email, 'Your BoilerMech verification code', f'{purpose} code (Supabase)', 'sent' if status < 300 else 'failed',
                                '' if status < 300 else _reason(status, data))
    except Exception:   # noqa: BLE001
        pass
    if status >= 300:
        raise AuthMailError(_reason(status, data))
    return True


def verify(email, code):
    """True when Supabase accepts the code for this address."""
    code = str(code or '').strip()
    if not re.fullmatch(r'[0-9]{6,10}', code):
        return False
    for kind in ('email', 'signup'):
        status, data = _call('verify', {'type': kind, 'email': email, 'token': code})
        if status < 300 and (data.get('access_token') or data.get('user')):
            return True
        if status >= 500:
            raise AuthMailError(_reason(status, data))
    return False
