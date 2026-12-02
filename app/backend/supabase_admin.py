"""V1C22 — Supabase → Authentication → Users kept the same as BoilerMech's own accounts.

BoilerMech keeps its accounts (and the hashed passwords) in its own table bm_users. Supabase Authentication is only
used to e-mail codes, so until now its Users page showed only the people who once asked for a code. With the
project's secret key, every BoilerMech account is also a (confirmed) Supabase user with the same e-mail, name and
role, and deleting the account in BoilerMech deletes it there too. Passwords are never sent: the Supabase user gets
a random one nobody knows, so nobody signs in through Supabase directly.

The secret key is read from the environment (BM's .env files): SUPABASE_SECRET_KEY (sb_secret_…) or the older
SUPABASE_SERVICE_ROLE_KEY. Without it nothing here runs and User Management says so.
"""
import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request

import supabase_auth


class AdminError(Exception):
    pass


def _key():
    k = (os.environ.get('SUPABASE_SECRET_KEY') or os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or '').strip()
    return k if re.fullmatch(r'sb_secret_[A-Za-z0-9_\-]{10,200}|eyJ[A-Za-z0-9_\-.]{40,2000}', k) else ''


def _url():
    # the project address only (not the sign-up switch BM_SUPABASE_SIGNUP, which is about who e-mails the codes)
    url = str(os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')   # 1C26: cloud host (Vercel) Environment Variable
    if not url:
        try:
            url = str(json.loads(supabase_auth.PUBLIC_FILE.read_text(encoding='utf-8')).get('url') or '').strip().rstrip('/')
        except (OSError, ValueError, AttributeError):
            return ''
    if not re.fullmatch(r'https://[a-z0-9]{15,30}\.supabase\.co', url):
        # 1C26: the project is also named in the database address (postgres.<ref>@…pooler… or db.<ref>.supabase.co)
        dsn = str(os.environ.get('BOILERMECH_DATABASE_URL') or '')
        m = re.search(r'//postgres\.([a-z0-9]{15,30})[:@]', dsn) or re.search(r'@db\.([a-z0-9]{15,30})\.supabase\.co', dsn)
        url = f'https://{m.group(1)}.supabase.co' if m else url
    return url if re.fullmatch(r'https://[a-z0-9]{15,30}\.supabase\.co', url) else ''


def enabled():
    return bool(_key() and _url())


def status():
    if not _url():
        return {'enabled': False, 'reason': 'Supabase project not set up (supabase_public.json)'}
    if not _key():
        return {'enabled': False, 'reason': 'Add SUPABASE_SECRET_KEY to .env.supabase.postgres (Supabase → Project Settings → API Keys → Secret keys)'}
    return {'enabled': True, 'reason': ''}


def _call(method, path, body=None, timeout=20):
    key, url = _key(), _url()
    if not key or not url:
        raise AdminError(status()['reason'])
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(url + '/auth/v1/admin/' + path, data=data, method=method,
                                 headers={'apikey': key, 'Authorization': 'Bearer ' + key,
                                          'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read() or b'{}'
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as exc:
        try:
            out = json.loads(exc.read() or b'{}')
        except ValueError:
            out = {}
        if exc.code in (401, 403):
            raise AdminError('Supabase refused the secret key (check SUPABASE_SECRET_KEY)') from None
        return exc.code, out
    except (urllib.error.URLError, OSError) as exc:
        raise AdminError('Supabase could not be reached (' + type(exc).__name__ + ')') from None


def list_users():
    users, page = [], 1
    while page <= 20:
        st, out = _call('GET', 'users?page=%d&per_page=200' % page)
        if st >= 300:
            raise AdminError('Supabase answered %s' % st)
        batch = out.get('users') if isinstance(out, dict) else out
        batch = batch or []
        users.extend(batch)
        if len(batch) < 200:
            break
        page += 1
    return users


def _find(email):
    email = str(email or '').strip().lower()
    return next((u for u in list_users() if str(u.get('email') or '').lower() == email), None)


def _meta(name, role):
    return {'full_name': str(name or '')[:100], 'boilermech_role': str(role or ''), 'source': 'BoilerMech account'}


def ensure_user(email, name='', role='', existing=None):
    """Create the Supabase user for this account (confirmed, random password) or bring its name / role up to date."""
    email = str(email or '').strip()
    if not email or '@' not in email:
        return 'skipped'
    u = existing.get(email.lower()) if existing is not None else _find(email)
    if u:
        meta = dict(u.get('user_metadata') or {})
        want = _meta(name, role)
        if all(meta.get(k) == v for k, v in want.items()) and u.get('email_confirmed_at'):
            return 'same'
        meta.update(want)
        st, _ = _call('PUT', 'users/' + urllib.parse.quote(u['id']), {'user_metadata': meta, 'email_confirm': True})
        if st >= 300:
            raise AdminError('Supabase did not update %s (%s)' % (email, st))
        return 'updated'
    st, out = _call('POST', 'users', {'email': email, 'email_confirm': True, 'password': secrets.token_urlsafe(32),
                                      'user_metadata': _meta(name, role)})
    if st >= 300:
        raise AdminError('Supabase did not create %s (%s: %s)' % (email, st, str(out.get('msg') or out.get('message') or '')[:120]))
    return 'created'


def delete_user(email):
    u = _find(email)
    if not u:
        return 'absent'
    st, _ = _call('DELETE', 'users/' + urllib.parse.quote(u['id']))
    if st >= 300 and st != 404:
        raise AdminError('Supabase did not delete %s (%s)' % (email, st))
    return 'deleted'


def sync(accounts, pending_emails=()):
    """Every BoilerMech account → a Supabase user. Supabase users with no BoilerMech account are reported (people
    still registering are told apart), never deleted here."""
    have = {str(u.get('email') or '').lower(): u for u in list_users()}
    created, updated, failed = [], [], []
    for a in accounts:
        email = str(a.get('email') or (a.get('username') if '@' in str(a.get('username') or '') else '') or '').strip()
        if not email:
            continue
        try:
            r = ensure_user(email, a.get('displayName') or a.get('display_name') or '', a.get('role') or '', existing=have)
            if r == 'created':
                created.append(email)
            elif r == 'updated':
                updated.append(email)
        except AdminError as exc:
            failed.append('%s: %s' % (email, exc))
    known = {str(a.get('email') or a.get('username') or '').lower() for a in accounts}
    pend = {str(e).lower() for e in pending_emails}
    extra = [{'email': e, 'registering': e in pend} for e in sorted(have) if e and e not in known]
    return {'created': created, 'updated': updated, 'failed': failed, 'onlyInSupabase': extra}


def _account_email(a):
    return str(a.get('email') or (a.get('username') if '@' in str(a.get('username') or '') else '') or '').strip().lower()


def compare(accounts, pending_emails=()):
    """Read-only: which BoilerMech accounts are missing in Supabase and which Supabase users have no account."""
    out = status()
    if not out['enabled']:
        return out
    try:
        have = {str(u.get('email') or '').lower() for u in list_users()}
    except AdminError as exc:
        return {'enabled': True, 'reason': str(exc), 'error': True}
    mine = {_account_email(a) for a in accounts} - {''}
    pend = {str(e).lower() for e in pending_emails}
    out.update(supabaseUsers=len(have - {''}), accounts=len(mine), missingInSupabase=sorted(mine - have),
               onlyInSupabase=[{'email': e, 'registering': e in pend} for e in sorted(have - mine) if e])
    out['inSync'] = not out['missingInSupabase']
    return out
