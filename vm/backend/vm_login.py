"""The shared login service of the AutoPro VM (VM-REQUIREMENTS.md, sections 6 and 7).

The service checks passwords and keeps the accounts; what a person may do in this app stays in this app's own database
(bm_users.permissions). An account that came over from the old system is found by its e-mail address the first time the
person signs in, so everybody keeps their rights and their name on earlier records."""
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import parse_qs, urlsplit


class ServiceError(Exception):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


class Login:
    def __init__(self, server, conf, safe_return):
        self.server, self.access, self.conf, self.safe_return = server, server.access, conf, safe_return
        self.url = str(conf.get('AUTH_SERVICE_URL') or 'http://127.0.0.1:3090').rstrip('/')
        self.token, self.app, self.base = conf['AUTH_SERVICE_TOKEN'], conf['_app'], conf['_base']
        host = urlsplit(self.url)
        if host.scheme != 'http' or host.hostname not in ('127.0.0.1', 'localhost'):
            raise SystemExit('AUTH_SERVICE_URL must be on this server (http://127.0.0.1:3090)')
        self._open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open     # never through a proxy
        self._lock = threading.Lock()
        with server.db.connect(server.DB, timeout=15) as c:
            c.execute('ALTER TABLE bm_users ADD COLUMN IF NOT EXISTS auth_id TEXT')
            c.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_bm_users_auth_id ON bm_users(auth_id) WHERE auth_id IS NOT NULL')
            c.commit()

    # ── the service ──
    def call(self, method, path, body=None):
        req = urllib.request.Request(self.url + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={'Authorization': 'Bearer ' + self.token, 'Accept': 'application/json',
                                              **({'Content-Type': 'application/json'} if body is not None else {})})
        try:
            with self._open(req, timeout=15) as r:
                raw = r.read(2_000_000)
                return r.status, (json.loads(raw) if raw.strip() else {})
        except urllib.error.HTTPError as exc:
            return exc.code, {}
        except (OSError, ValueError) as exc:
            print('Login service:', method, re.sub(r'\d+', ':id', path), type(exc).__name__)
            raise ServiceError('The login service does not answer right now. Try again shortly.')

    def people(self):
        status, data = self.call('GET', '/internal/users')
        if status != 200:
            raise ServiceError('The login service refused the list of users (%d).' % status)
        rows = data if isinstance(data, list) else data.get('users') or []
        return {str(r.get('id')): r for r in rows if isinstance(r, dict) and r.get('id') is not None}

    # ── sign-in ──
    def callback(self, h):
        q = parse_qs(urlsplit(h.path).query)
        code, back = (q.get('code') or [''])[0], self.safe_return((q.get('returnTo') or [''])[0], self.base)
        try:
            if not re.fullmatch(r'[A-Za-z0-9_.~+/=-]{16,512}', code):
                raise ServiceError('no usable code')
            status, who = self.call('POST', '/internal/exchange', {'code': code, 'app': self.app})
            if status != 200 or who.get('id') is None:
                raise ServiceError({400: 'the code is wrong, used or expired', 401: 'the service token is wrong'}.get(status, 'answer %d' % status))
            uid = self.user_for(str(who['id'])[:100], str(who.get('name') or '')[:100])
            token, _csrf = self.new_session(uid)
        except Exception as exc:  # noqa: BLE001 — back to the sign-in page; the reason is in the log, without the code
            print('Sign-in not finished:', str(exc)[:200] if isinstance(exc, ServiceError) else type(exc).__name__)
            h.send_response(302)
            h.send_header('Location', self.base + '/login?failed=1')
            h.send_header('Cache-Control', 'no-store')
            h.send_header('Content-Length', '0')
            return h.end_headers()
        h.send_response(302)
        h.send_header('Set-Cookie', 'bm_session=' + token + '; HttpOnly; Path=/; SameSite=Strict; Secure')
        h.send_header('Location', back)
        h.send_header('Cache-Control', 'no-store')
        h.send_header('Content-Length', '0')
        return h.end_headers()

    def user_for(self, auth_id, name):
        """This app's own row for the person: known already, taken over by e-mail address, or new without any right."""
        a = self.access
        with a.open_db(self.server.DB) as c:
            row = c.execute('SELECT id,active FROM bm_users WHERE auth_id=?', (auth_id,)).fetchone()
        if row:
            if not row['active']:
                raise ServiceError('this account was switched off in the app')
            return row['id']
        person = self.people().get(auth_id)
        if not person:
            raise ServiceError('the login service does not list this person for the app')
        return self.link(auth_id, person, name)

    def link(self, auth_id, person, name='', role='user', permissions=None):
        a = self.access
        mail = a.valid_email(person.get('email'), raise_error=False) or None
        login = str(person.get('username') or mail or ('user-' + auth_id)).strip()[:100]
        shown = (str(person.get('name') or name or login).strip() or login)[:100]
        with self._lock, a.open_db(self.server.DB) as c:
            c.execute('SELECT pg_advisory_xact_lock(749210111)')
            row = c.execute('SELECT id FROM bm_users WHERE auth_id=?', (auth_id,)).fetchone()
            if not row and mail:
                row = c.execute('SELECT id FROM bm_users WHERE auth_id IS NULL AND (lower(email)=lower(?) OR lower(username)=lower(?)) ORDER BY active DESC,id LIMIT 1',
                                (mail, mail)).fetchone()
            if not row:
                row = c.execute('SELECT id FROM bm_users WHERE auth_id IS NULL AND lower(username)=lower(?)', (login,)).fetchone()
            if row:
                c.execute('UPDATE bm_users SET auth_id=? WHERE id=?', (auth_id, row['id']))
                if permissions is not None:
                    c.execute('UPDATE bm_users SET role=?,permissions=?,active=1,updated_at=? WHERE id=?', (role, json.dumps(permissions), a.utcnow(), row['id']))
                return row['id']
            nothing = {k: 'none' for k in a.MODULES}
            cur = c.execute('INSERT INTO bm_users(username,email,display_name,password_salt,password_hash,role,permissions,active,created_at,updated_at) '
                            "VALUES(?,?,?,'','',?,?,1,?,?)", (login, mail, shown, role, json.dumps(permissions if permissions is not None else nothing), a.utcnow(), a.utcnow()))
            c.execute('UPDATE bm_users SET auth_id=? WHERE id=?', (auth_id, cur.lastrowid))
            return cur.lastrowid

    def new_session(self, user_id):
        import hashlib
        import secrets
        token, csrf, now = secrets.token_urlsafe(48), secrets.token_urlsafe(32), int(time.time())
        with self.access.open_db(self.server.DB) as c:
            c.execute('DELETE FROM bm_sessions WHERE expires_at<?', (now,))
            c.execute('INSERT INTO bm_sessions VALUES(?,?,?,?)', (hashlib.sha256(token.encode()).hexdigest(), user_id, csrf, now + self.access.SESSION_SECONDS))
            c.execute('UPDATE bm_users SET last_sign_in=? WHERE id=?', (now, user_id))
        return token, csrf

    # ── User Management ──
    GONE = ('/api/auth/login', '/api/auth/setup', '/api/auth/register', '/api/auth/verify-email', '/api/auth/resend-verification',
            '/api/auth/registration-status', '/api/auth/forgot-password', '/api/auth/reset-password', '/api/auth/invitation-info',
            '/api/auth/accept-invitation', '/api/auth/change-password')

    def route(self, h, method, url):
        """True when this request was answered here."""
        if url in self.GONE:
            h.respond(410, {'error': 'Passwords and accounts are kept by the shared login service. Use the sign-in page.'})
            return True
        mine = (url in ('/api/auth/users', '/api/auth/invitations') or re.fullmatch(r'/api/auth/users/\d+(/reset-code)?', url)
                or re.fullmatch(r'/api/auth/invitations/[^/]{1,100}/(resend|cancel)', url)
                or url.startswith(('/api/auth/registration-requests', '/api/auth/supabase')))
        if not mine:
            return False
        a, srv = self.access, self.server
        user = h._current_user()
        if not user:
            h.respond(401, {'error': 'Sign in required'})
            return True
        if not a.can_manage_users(user):
            h.respond(403, {'error': 'User management permission required'})
            return True
        try:
            if method != 'GET':
                a.check_csrf(user, h.headers.get('X-BM-CSRF', ''))
            self._manage(h, method, url, user)
        except (a.AccessError, ServiceError) as exc:
            h.respond(exc.status, {'error': str(exc)})
        return True

    def _auth_ids(self):
        with self.access.open_db(self.server.DB) as c:
            return {r['id']: r['auth_id'] for r in c.execute('SELECT id,auth_id FROM bm_users').fetchall()}

    def _manage(self, h, method, url, user):
        a, DB = self.access, self.server.DB
        if url == '/api/auth/registration-requests' and method == 'GET':
            return h.respond(200, {'requests': []})
        if url == '/api/auth/supabase-users' and method == 'GET':
            return h.respond(200, {'enabled': False, 'reason': 'not used on this server'})
        if url.startswith(('/api/auth/registration-requests', '/api/auth/supabase')):
            return h.respond(410, {'error': 'Not used with the shared login service.'})
        if url == '/api/auth/users' and method == 'GET':
            people, ids = self.people(), self._auth_ids()
            rows = []
            for u in a.list_users(DB):
                p = people.get(ids.get(u['id']) or '')
                rows.append(dict(u, active=u['active'] and bool(p) and p.get('status') != 'DISABLED',
                                 loginStatus=(p or {}).get('status') or 'NO_ACCESS'))
            return h.respond(200, {'users': rows, 'defaults': a.ROLE_DEFAULTS})
        if url == '/api/auth/invitations' and method == 'GET':
            back = {v: k for k, v in self._auth_ids().items() if v}
            local = {u['id']: u for u in a.list_users(DB)}
            out = [{'id': i, 'email': p.get('email'), 'displayName': p.get('name'), 'role': (local.get(back.get(i)) or {}).get('role', 'user'),
                    'status': 'pending', 'mailStatus': 'sent', 'sentAt': None, 'expiresAt': None} for i, p in self.people().items() if p.get('status') == 'INVITED']
            return h.respond(200, {'invitations': out})
        m = re.fullmatch(r'/api/auth/invitations/([^/]+)/(resend|cancel)', url)
        if m and method == 'POST':
            pid = urllib.parse.unquote(m.group(1))
            people = self.people()
            if pid not in people or people[pid].get('status') != 'INVITED':
                raise a.AccessError('This invitation is not waiting any more', 404)
            path = '/internal/users/' + urllib.parse.quote(pid, safe='')
            status, _ = self.call('POST', path + '/invite', {}) if m.group(2) == 'resend' else self.call('DELETE', path + '/access')
            if status not in (200, 202, 204):
                raise ServiceError('The login service did not accept this (%d).' % status, 502)
            self._note('invitation ' + m.group(2), pid, user)
            return h.respond(200, {'ok': True, 'sent': True, 'message': 'A new invitation is on its way (the old link no longer works).' if m.group(2) == 'resend' else 'Invitation cancelled.'})
        if url in ('/api/auth/users', '/api/auth/invitations') and method == 'POST':
            data = h._read_auth_json()
            if data is None:
                return None
            mail = a.valid_email(data.get('email') or data.get('username'))
            name = a._profile_text(data.get('displayName'), 'Display name', 100, True)
            role = data.get('role', 'user')
            if role not in a.ROLE_DEFAULTS:
                raise a.AccessError('Invalid role', 400)
            with a.open_db(DB) as c:
                a._check_managed_roles(a._account_manager(c, user['id']), role)
            perms = a.check_permissions(data['permissions'] if data.get('permissions') is not None else a.defaults_for_role(role))
            status, out = self.call('POST', '/internal/users', {'username': mail.lower(), 'name': name, 'email': mail})
            if status == 409:
                raise a.AccessError('This e-mail address already belongs to another account of the login service', 409)
            if status != 200 or out.get('id') is None:
                raise ServiceError('The login service did not make the account (%d).' % status, 502)
            self.link(str(out['id']), {'username': mail, 'email': mail, 'name': name}, name, role, perms)
            self._note('user added (%s)' % role, str(out['id']), user)
            words = {'INVITED': 'Invitation e-mailed to %s.', 'ACCESS_ADDED': '%s already has a company login: they sign in with the password they have.',
                     'ALREADY_HAS_ACCESS': '%s could sign in already; the rights are saved.'}.get(out.get('outcome'), '%s was added.')
            return h.respond(201, {'ok': True, 'sent': out.get('outcome') == 'INVITED', 'email': mail, 'message': words % mail})
        m = re.fullmatch(r'/api/auth/users/(\d+)', url)
        if m and method == 'POST':
            data = h._read_auth_json()
            if data is None:
                return None
            target = int(m.group(1))
            if set(data) & {'username', 'email', 'displayName', 'password', 'active'}:
                raise a.AccessError('Name, e-mail, password and switching an account off are changed in the login service (they affect every app). Here you change the role and the rights.', 409)
            if target == user['id']:
                raise a.AccessError('Nobody can change their own rights. Ask another administrator.', 409)
            changed = a.update_user(DB, target, data, user['id'])
            self._note('rights changed', str(target), user)
            return h.respond(200, {'user': changed})
        if m and method == 'DELETE':
            target = int(m.group(1))
            auth_id = self._auth_ids().get(target)
            if target == user['id']:
                raise a.AccessError('Cannot remove your own account', 409)
            with a.open_db(DB) as c:         # the checks of the program itself, before anything is changed
                if a._account_manager(c, user['id']) != 'admin':
                    raise a.AccessError('Only administrators can remove an account')
                row = c.execute('SELECT role,active FROM bm_users WHERE id=?', (target,)).fetchone()
                if not row:
                    raise a.AccessError('User not found', 404)
                if row['role'] == 'admin' and row['active'] and c.execute("SELECT COUNT(*) FROM bm_users WHERE role='admin' AND active=1").fetchone()[0] <= 1:
                    raise a.AccessError('Cannot remove the last administrator', 409)
            if auth_id:
                status, _ = self.call('DELETE', '/internal/users/' + urllib.parse.quote(auth_id, safe='') + '/access')
                if status not in (200, 202, 204, 404):
                    raise ServiceError('The login service did not remove the access (%d).' % status, 502)
            a.delete_user(DB, target, user['id'])
            self._note('user removed', str(target), user)
            return h.respond(200, {'ok': True})
        raise a.AccessError('This is done in the login service', 410)

    def _note(self, what, whom, by):
        """Who, whom, what and when (section 7.2)."""
        print('Accounts: %s · user %s · by %s (%s)' % (what, whom, by.get('id'), time.strftime('%Y-%m-%d %H:%M:%S')))
        try:
            with self.access.open_db(self.server.DB) as c:
                c.execute('CREATE TABLE IF NOT EXISTS bm_account_changes (id BIGSERIAL PRIMARY KEY, at TEXT NOT NULL, by_user BIGINT, whom TEXT, what TEXT)')
                c.execute('INSERT INTO bm_account_changes(at,by_user,whom,what) VALUES(?,?,?,?)', (self.access.utcnow(), by.get('id'), whom, what))
        except Exception as exc:  # noqa: BLE001
            print('Account change not written down:', type(exc).__name__)
