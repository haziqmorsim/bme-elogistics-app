"""Local, single-machine authentication and module permissions.
This is section-level access, not tenant isolation. Never expose the local server to the Internet.
"""
import hashlib, hmac, json, os, re, secrets, db_backend as db, time, threading
import math
import email_delivery
import supabase_auth
from datetime import datetime, timezone
from pathlib import Path

# Module alias is needed: many functions use `db` as a database handle argument.
_DB_INTEGRITY_ERROR = db.IntegrityError

MODULES = ('quotation','quotedata','workorder','packing','delivery','verification','journey','supplier','insights','table','invoice','excel','assistant','manage','master','users','review','approve')
# 1C52: 'review' is not a page — 'edit' is the Review right (mark a quotation, invoice review, work order, request or
# quote record as reviewed). An administrator sets it per account; COO accounts have it unless it was taken away.
# 1C95: Quote Data, Work Orders, Packing List and Deliveries each have a right of their own (they all followed Jobs). An
# account saved before has no level for them: it keeps the level it has for Jobs, so nobody gains or loses a page.
FROM_JOBS = ('quotedata','workorder','packing','delivery')
MODULE_NAME = {'quotation':'Jobs','quotedata':'Quote Data','workorder':'Work Orders','packing':'Packing List','delivery':'Deliveries',
               'verification':'AI Verification','journey':'Journey','supplier':'Supplier Quotes','insights':'Insights','table':'Data Table',
               'invoice':'Invoice Intelligence','excel':'Excel Import Center','assistant':'the AI assistant','manage':'Manage Fees',
               'master':'Master List','users':'User Management'}
LEVELS = {'none': 0, 'view': 1, 'edit': 2}
SESSION_SECONDS = 12*3600
# Local-server login throttling (process memory, no passwords or secrets logged).
_AUTH_ATTEMPTS = {}
_AUTH_LOCK = threading.Lock()
_AUTH_MAX_FAILURES = 7
_AUTH_WINDOW = 600
_PASSWORD_CHANGE_ATTEMPTS = {}

# These presets apply to new accounts and to existing accounts that still have
# the untouched V81A preset. Individually customized permissions are preserved.
PREVIOUS_ROLE_DEFAULTS = {
 'user': {'quotation':'edit','verification':'edit','journey':'view','supplier':'view','insights':'view','table':'view','invoice':'view','excel':'none','assistant':'none','manage':'none','master':'view'},
 'manager': {'quotation':'edit','verification':'edit','journey':'view','supplier':'edit','insights':'view','table':'view','invoice':'edit','excel':'view','assistant':'view','manage':'view','master':'view'},
}
ROLE_DEFAULTS = {
 'user': {'quotation':'edit','quotedata':'edit','workorder':'edit','packing':'edit','delivery':'edit','verification':'edit','journey':'view','supplier':'edit','insights':'view','table':'view','invoice':'edit','excel':'edit','assistant':'edit','manage':'none','master':'view','users':'none','review':'none','approve':'none'},
 'manager': {'quotation':'edit','quotedata':'edit','workorder':'edit','packing':'edit','delivery':'edit','verification':'edit','journey':'edit','supplier':'edit','insights':'edit','table':'edit','invoice':'edit','excel':'edit','assistant':'edit','manage':'edit','master':'edit','users':'none','review':'none','approve':'edit'},
 # 1C91: the Approve right stays with the managers — the COO reviews (an administrator can give it to anyone)
 'coo': {**{key:'edit' for key in MODULES},'approve':'none'},
 'admin': {key:'edit' for key in MODULES},
}

def defaults_for_role(role):
    return ROLE_DEFAULTS[role].copy()


class AccessError(Exception):
    def __init__(self, message, status=403):
        super().__init__(message); self.status=status

def utcnow(): return datetime.now(timezone.utc).isoformat()

# 1C33: a signed-in user is looked up at most every 30 s per server process (each page load made dozens of
# identical session look-ups — Supabase round trips and egress). Any change to accounts or sessions made by this
# process clears the memory at once; another process sees it within 30 s.
SESSION_MEMORY_SECONDS=30
_SESSIONS={}
_SESSIONS_LOCK=threading.Lock()
_ACCOUNT_WRITE=re.compile(r'^\s*(UPDATE|DELETE|INSERT)\b[^;]*\b(bm_users|bm_sessions)\b',re.I|re.S)

def forget_sessions():
    with _SESSIONS_LOCK:_SESSIONS.clear()

class _Watched:
    """The connection, clearing the session memory whenever accounts or sessions are written."""
    def __init__(self,conn):object.__setattr__(self,'_conn',conn)
    def __getattr__(self,name):return getattr(self._conn,name)
    def __setattr__(self,name,value):setattr(self._conn,name,value)
    def __enter__(self):self._conn.__enter__();return self
    def __exit__(self,*exc):
        try:return self._conn.__exit__(*exc)
        finally:
            if self.__dict__.get('_wrote'):forget_sessions()
    def execute(self,query,*args):
        if _ACCOUNT_WRITE.match(query or ''):
            object.__setattr__(self,'_wrote',True);forget_sessions()
        return self._conn.execute(query,*args)

def open_db(database):
    conn=db.connect(database,timeout=15)
    conn.row_factory=db.Row
    return _Watched(conn)

ACCESS_SCHEMA_STAMP='access-schema:2026-12-22'   # 1C96: last_sign_in

def initialize(db):
    with open_db(db) as c:
        # Startup speed + safety: ALTER TABLE takes an exclusive table lock even when
        # the column already exists, so it can queue behind another PC's open request
        # on the shared Supabase database. Run the schema upgrade once, then skip it.
        try:c.execute("SET LOCAL lock_timeout = '10s'")
        except Exception:pass
        c.execute('CREATE TABLE IF NOT EXISTS bm_migrations (id TEXT PRIMARY KEY, done_at TEXT NOT NULL, detail TEXT)')
        done=c.execute('SELECT 1 FROM bm_migrations WHERE id=?',(ACCESS_SCHEMA_STAMP,)).fetchone()
        if not done:_upgrade_schema(c)
        _upgrade_role_presets(c)
        c.commit()

def _upgrade_schema(c):
        c.execute('''CREATE TABLE IF NOT EXISTS bm_users (
          id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
          display_name TEXT NOT NULL, password_salt TEXT NOT NULL, password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('admin','user','manager','coo')),
          permissions TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''')
        c.execute('ALTER TABLE bm_users ADD COLUMN IF NOT EXISTS email TEXT')
        c.execute("ALTER TABLE bm_users ADD COLUMN IF NOT EXISTS department TEXT NOT NULL DEFAULT ''")
        c.execute("ALTER TABLE bm_users ADD COLUMN IF NOT EXISTS job_title TEXT NOT NULL DEFAULT ''")
        c.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_bm_users_email_unique ON bm_users(lower(email)) WHERE email IS NOT NULL')
        c.execute('''CREATE TABLE IF NOT EXISTS bm_sessions (
          token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, csrf_hash TEXT NOT NULL,
          expires_at INTEGER NOT NULL, FOREIGN KEY(user_id) REFERENCES bm_users(id))''')
        c.execute('CREATE INDEX IF NOT EXISTS idx_bm_sessions_user ON bm_sessions(user_id)')
        # 1C96: when each person signed in last (epoch seconds); the sign-ins still known from the open sessions are taken over
        c.execute('ALTER TABLE bm_users ADD COLUMN IF NOT EXISTS last_sign_in BIGINT')
        for r in c.execute('SELECT user_id,MAX(expires_at) FROM bm_sessions GROUP BY user_id').fetchall():
            if r[1]:c.execute('UPDATE bm_users SET last_sign_in=? WHERE id=? AND last_sign_in IS NULL',(int(r[1])-SESSION_SECONDS,r[0]))
        c.execute('''CREATE TABLE IF NOT EXISTS bm_password_resets (
          user_id BIGINT PRIMARY KEY, token_hash TEXT NOT NULL,
          expires_at BIGINT NOT NULL, requested_at BIGINT NOT NULL DEFAULT 0, failed_attempts INTEGER NOT NULL DEFAULT 0,
          FOREIGN KEY(user_id) REFERENCES bm_users(id) ON DELETE CASCADE)''')
        c.execute('ALTER TABLE bm_password_resets ADD COLUMN IF NOT EXISTS failed_attempts INTEGER NOT NULL DEFAULT 0')
        c.execute('''CREATE TABLE IF NOT EXISTS bm_registration_requests (
          id BIGSERIAL PRIMARY KEY, username TEXT NOT NULL,
          display_name TEXT NOT NULL, email TEXT NOT NULL,
          password_salt TEXT NOT NULL, password_hash TEXT NOT NULL,
          tracking_hash TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'pending'
          CHECK(status IN ('pending','approved','rejected')),
          requested_at BIGINT NOT NULL, reviewed_at BIGINT,
          reviewed_by BIGINT, review_note TEXT, user_id BIGINT)''')
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_bm_registration_pending_username ON bm_registration_requests(lower(username)) WHERE status='pending'")
        c.execute('ALTER TABLE bm_registration_requests ADD COLUMN IF NOT EXISTS email_verified INTEGER NOT NULL DEFAULT 0')
        c.execute('ALTER TABLE bm_registration_requests ADD COLUMN IF NOT EXISTS verification_hash TEXT')
        c.execute('ALTER TABLE bm_registration_requests ADD COLUMN IF NOT EXISTS verification_salt TEXT')
        c.execute('ALTER TABLE bm_registration_requests ADD COLUMN IF NOT EXISTS verification_expires_at BIGINT')
        c.execute('ALTER TABLE bm_registration_requests ADD COLUMN IF NOT EXISTS verification_attempts INTEGER NOT NULL DEFAULT 0')
        c.execute('ALTER TABLE bm_registration_requests ADD COLUMN IF NOT EXISTS verification_sent_at BIGINT')
        c.execute('CREATE INDEX IF NOT EXISTS idx_bm_registration_status ON bm_registration_requests(status,requested_at)')
        # Older installations used an admin/user-only CHECK constraint. Upgrade just
        # the constraint; existing users, password hashes and sessions are preserved.
        c.execute("ALTER TABLE bm_users DROP CONSTRAINT IF EXISTS bm_users_role_check")
        c.execute("ALTER TABLE bm_users ADD CONSTRAINT bm_users_role_check CHECK (role IN ('admin','user','manager','coo'))")
        c.execute('INSERT INTO bm_migrations(id,done_at,detail) VALUES (?,?,?) ON CONFLICT(id) DO NOTHING',(ACCESS_SCHEMA_STAMP,utcnow(),'account tables and columns'))

def _upgrade_role_presets(c):
        # Upgrade accounts still using an exact previous role preset. If an admin
        # customized even one permission, keep that user's entire configuration.
        for row in c.execute("SELECT id,role,permissions FROM bm_users WHERE role IN ('user','manager')").fetchall():
            try:
                current = check_permissions(json.loads(row['permissions']))
                previous = check_permissions(PREVIOUS_ROLE_DEFAULTS[row['role']])
                if current == previous:
                    c.execute('UPDATE bm_users SET permissions=?,updated_at=? WHERE id=?',
                              (json.dumps(defaults_for_role(row['role'])),utcnow(),row['id']))
                    c.execute('DELETE FROM bm_sessions WHERE user_id=?',(row['id'],))
            except (TypeError, ValueError, KeyError):
                # Do not overwrite any account whose permissions cannot be parsed.
                continue

def needs_setup(db):
    with open_db(db) as c:
        return c.execute('SELECT COUNT(*) FROM bm_users').fetchone()[0]==0

def password_digest(password, salt=None):
    if not isinstance(password,str) or len(password)<8 or len(password)>256: raise AccessError('Password must be 8–256 characters',400)
    salt=salt or secrets.token_bytes(24)
    try:
        encoded = password.encode()
    except UnicodeError:
        raise AccessError('Password contains invalid characters', 400)
    return salt.hex(),hashlib.pbkdf2_hmac('sha256',encoded,salt,350_000).hex()

def valid_email(value, raise_error=True):
    mail=str(value or '').strip()
    ok=len(mail)<=254 and bool(re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",mail))
    if not ok and raise_error:raise AccessError('Enter a valid email address',400)
    return mail if ok else ''

def _code_digest(code, salt):
    return hashlib.pbkdf2_hmac('sha256',code.encode('ascii'),bytes.fromhex(salt),170_000).hex()

def _make_otp():
    code=f'{secrets.randbelow(1_000_000):06d}'
    salt=secrets.token_bytes(16).hex()
    return code,salt,_code_digest(code,salt)

def valid_username(username):
    if not isinstance(username,str) or not (re.fullmatch(r'[A-Za-z0-9_.-]{3,40}',username) or valid_email(username, raise_error=False)):
        raise AccessError('Enter a valid email address (or an existing legacy username)',400)
    return username

def _my_now():
    """1C91: the time in account e-mails is Malaysia's (the server runs in UTC)."""
    from datetime import timedelta
    return datetime.now(timezone(timedelta(hours=8))).strftime('%d %b %Y, %H:%M') + ' (Malaysia time)'


def check_permissions(permissions):
    if not isinstance(permissions,dict):raise AccessError('Permissions must be an object',400)
    if set(permissions)-set(MODULES):raise AccessError('Unknown permission module',400)
    if any(not isinstance(level,str) or level not in LEVELS for level in permissions.values()):raise AccessError('Invalid permission level',400)
    # 1C91: the Approve right is left out when not given — the account's role decides it then (managers approve)
    # 1C95: so are the four pages that followed Jobs — left out, they go on following it (with_jobs)
    return {k:permissions.get(k,('edit' if k=='verification' else 'none')) for k in MODULES if k in permissions or k not in ('approve',)+FROM_JOBS}

def with_jobs(permissions):
    """The saved levels with Quote Data, Work Orders, Packing List and Deliveries filled in from Jobs where none was saved."""
    jobs=permissions.get('quotation','none')
    return {**{k:jobs for k in FROM_JOBS},**permissions}

def safe_user(row):
    return {'id':row['id'],'username':row['username'],'email':row['email'] if 'email' in row.keys() else None,'displayName':row['display_name'],'role':row['role'],
            'permissions':{k:'edit' for k in MODULES} if row['role']=='admin' else {**({'users':'edit'} if row['role']=='coo' and 'users' not in json.loads(row['permissions']) else {}),**({'review':'edit'} if row['role']=='coo' and 'review' not in json.loads(row['permissions']) else {}),**({'verification':'edit'} if 'verification' not in json.loads(row['permissions']) else {}),**({'approve':'edit'} if row['role']=='manager' and 'approve' not in json.loads(row['permissions']) else {}),**with_jobs(json.loads(row['permissions']))},
            'active':bool(row['active'])}

def can_review(user):
    """1C52: the Review right. Administrators always; COO accounts unless an administrator took it away; anyone else
    only when an administrator gave it (User Management → Review records)."""
    if not isinstance(user, dict):
        return False
    if user.get('role') == 'admin':
        return True
    perms = user.get('permissions') if isinstance(user.get('permissions'), dict) else {}
    return perms.get('review', 'edit' if user.get('role') == 'coo' else 'none') == 'edit'


def can_approve(user):
    """1C91: the Approve right — who approves jobs (finalize and lock, return, send on to the COO) and invoice reviews.
    Administrators always; Manager accounts unless an administrator took it away; anyone else only when an
    administrator gave it (User Management → Approve), so the approver need not be a manager."""
    if not isinstance(user, dict):
        return False
    role = user.get('role')
    if role == 'admin':
        return True
    perms = user.get('permissions')
    if isinstance(perms, str):
        try:
            perms = json.loads(perms or '{}')
        except ValueError:
            perms = {}
    level = perms.get('approve') if isinstance(perms, dict) else None
    if level is None:
        return role == 'manager'
    return level == 'edit'


def can_manage_users(user):
    return user['role'] == 'admin' or (user['role'] == 'coo' and allowed(user, 'users', 'edit'))


def _account_manager(conn, actor_id):
    # Serialize role and identity changes across concurrent account requests.
    conn.execute('SELECT pg_advisory_xact_lock(749210111)')
    row = conn.execute('SELECT * FROM bm_users WHERE id=? FOR UPDATE', (actor_id,)).fetchone()
    if not row or not row['active'] or not can_manage_users(safe_user(row)):
        raise AccessError('User management permission required')
    return row['role']


def _check_managed_roles(actor_role, *roles):
    if actor_role != 'admin' and any(role not in ('user', 'manager') for role in roles):
        raise AccessError('Only administrators can manage COO or administrator accounts')


def _check_identity(conn, username, email, *, target_id=0, request_id=0):
    for candidate in {username, email} - {None, ''}:
        if conn.execute('SELECT id FROM bm_users WHERE id<>? AND (lower(username)=lower(?) OR lower(email)=lower(?))',
                        (target_id, candidate, candidate)).fetchone():
            raise AccessError('Login or account email already belongs to another user', 409)
        if conn.execute("""SELECT id FROM bm_registration_requests WHERE id<>? AND status='pending'
                           AND (lower(username)=lower(?) OR lower(email)=lower(?))""",
                        (request_id, candidate, candidate)).fetchone():
            raise AccessError('Email is reserved by a pending registration', 409)


def create_user(db,username,display_name,password,role='user',permissions=None,bootstrap=False,email=None,
                *, actor_id=None, active=True):
    username=valid_username(username)
    email=valid_email(email) if email else (valid_email(username,raise_error=False) or None)
    if not isinstance(role, str) or role not in ROLE_DEFAULTS:raise AccessError('Invalid role',400)
    if not isinstance(active, bool):raise AccessError('Invalid account status',400)
    display_name=_profile_text(username if display_name is None else display_name, 'Display name', 100, True)
    salt,digest=password_digest(password)
    perms=check_permissions(permissions if permissions is not None else defaults_for_role(role))
    with open_db(db) as c:
        if actor_id is None:c.execute('SELECT pg_advisory_xact_lock(749210111)')
        if bootstrap and c.execute('SELECT COUNT(*) FROM bm_users').fetchone()[0]:raise AccessError('Setup already completed',409)
        if actor_id is not None:
            _check_managed_roles(_account_manager(c, actor_id), role)
        _check_identity(c, username, email)
        try:
            cur=c.execute('INSERT INTO bm_users(username,email,display_name,password_salt,password_hash,role,permissions,active,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',
                      (username,email,display_name,salt,digest,role,json.dumps(perms),int(active),utcnow(),utcnow()))
        except _DB_INTEGRITY_ERROR:raise AccessError('Email address or account already exists',409)
        new_id=cur.lastrowid
    if email:_supabase_mirror_later('create',email,display_name,role)
    return get_user(db,new_id)

def get_user(db,user_id):
    with open_db(db) as c:r=c.execute('SELECT * FROM bm_users WHERE id=?',(user_id,)).fetchone()
    if not r:raise AccessError('User not found',404)
    return safe_user(r)

def list_users(db):
    # 1C96: with the last sign-in (epoch seconds, None = not since it is kept)
    with open_db(db) as c: return [dict(safe_user(r),lastSignIn=r['last_sign_in'] if 'last_sign_in' in r.keys() else None) for r in c.execute('SELECT * FROM bm_users ORDER BY id')]

def _login_throttle(username, successful=False):
    # Never expose whether the account exists. This bounds repeated attempts on a
    # local workstation; external deployment additionally needs edge rate limiting.
    key=str(username or '').strip().casefold()[:80]
    now=time.monotonic()
    with _AUTH_LOCK:
        attempts=[t for t in _AUTH_ATTEMPTS.get(key,[]) if now-t<_AUTH_WINDOW]
        if successful:
            _AUTH_ATTEMPTS.pop(key,None)
            return
        if len(attempts)>=_AUTH_MAX_FAILURES:
            wait=max(1,math.ceil((attempts[0]+_AUTH_WINDOW-now)/60))   # 1D21: how long, and the other way in
            raise AccessError('Too many sign-in attempts. Try again in %d minute%s, or use “Forgot password?”.'%(wait,'' if wait==1 else 's'),429)
        attempts.append(now)
        _AUTH_ATTEMPTS[key]=attempts

def _password_matches(row, password):
    if not isinstance(password, str) or not 8 <= len(password) <= 256:
        return False
    try:
        expected = bytes.fromhex(row['password_hash'])
        provided = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(row['password_salt']), 350_000)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(expected, provided)


_BLOCK_MAILED = {}


def _tell_blocked(db, username):
    """1C23: too many wrong passwords — the owner of the account hears it (once per block), the page says nothing more."""
    key=str(username or '').strip().casefold()[:80];now=time.monotonic()
    with _AUTH_LOCK:
        if now-_BLOCK_MAILED.get(key,-1e9)<_AUTH_WINDOW:return
        _BLOCK_MAILED[key]=now
    try:
        with open_db(db) as c:
            row=c.execute('SELECT email,username,display_name FROM bm_users WHERE (lower(username)=lower(?) OR lower(email)=lower(?)) AND active=1',(username,username)).fetchone()
    except Exception:
        return
    if row:
        _account_mail_later(row['email'] or (row['username'] if '@' in str(row['username']) else ''),row['display_name'] or row['username'],
            'sign-in blocked for 10 minutes','someone typed a wrong password for your BoilerMech account too many times, so signing in is blocked for 10 minutes.',
            rows=(('Account',row['email'] or row['username']),('When',_my_now())),
            link=_public_link('/forgot-password.html'),button='Forgot password',
            note='If this was you, wait 10 minutes or use “Forgot password”. If it was not you, tell your administrator.',kind='sign-in blocked')


def authenticate(db, username, password):
    try:_login_throttle(username)
    except AccessError as exc:
        if exc.status==429 and isinstance(username,str):_tell_blocked(db,username)
        raise
    if not isinstance(username, str):
        raise AccessError('Invalid username or password', 401)
    with open_db(db) as c:
        row = c.execute('SELECT * FROM bm_users WHERE lower(username)=lower(?) OR lower(email)=lower(?) FOR UPDATE',
                        (username, username)).fetchone()
        if not row:
            # V1C22: someone who registered and verified the e-mail is sent straight to this page — with the right
            # password, say that the administrator still has to approve (a wrong password says nothing more)
            reg = c.execute("SELECT password_salt,password_hash,email_verified,verification_hash FROM bm_registration_requests "
                            "WHERE lower(email)=lower(?) AND status='pending' ORDER BY requested_at DESC LIMIT 1", (username,)).fetchone()
            if reg and reg['password_hash'] and _password_matches(reg, password):
                # 1D02: registered, but the code from the e-mail was never entered — nobody is waiting for the administrator yet
                if not reg['email_verified'] and reg['verification_hash']:
                    raise AccessError('Your e-mail address is not confirmed yet: the code we e-mailed was not entered. Press Create account and register again with the same e-mail to get a new code — or ask your administrator to approve you.', 403)
                raise AccessError('Your registration is waiting for administrator approval. You will receive an e-mail when your account is active — then sign in here.', 403)
        if row and not row['active'] and _password_matches(row, password):
            # 1D21: the right password of an account that is switched off — it said the password was wrong, and people reset it for nothing
            raise AccessError('This account is switched off. Ask your administrator to switch it on again.', 403)
        if not row or not row['active'] or not _password_matches(row, password):
            raise AccessError('Invalid username or password', 401)
        token = secrets.token_urlsafe(48)
        csrf = secrets.token_urlsafe(32)
        now = int(time.time())
        c.execute('DELETE FROM bm_sessions WHERE expires_at<?', (now,))
        c.execute('INSERT INTO bm_sessions VALUES(?,?,?,?)',
                  (hashlib.sha256(token.encode()).hexdigest(), row['id'], csrf, now+SESSION_SECONDS))
        c.execute('UPDATE bm_users SET last_sign_in=? WHERE id=?', (now, row['id']))   # 1C96
    _login_throttle(username, successful=True)
    return token, csrf

def token_from_cookie(raw):
    from http.cookies import SimpleCookie
    try:
        cookies=SimpleCookie();cookies.load(raw or '');return cookies['bm_session'].value if 'bm_session' in cookies else None
    except Exception:return None

def session_user(db,token):
    if not token:return None
    key=hashlib.sha256(token.encode()).hexdigest()
    now=time.time()
    with _SESSIONS_LOCK:
        hit=_SESSIONS.get(key)
    if hit and now-hit[0]<SESSION_MEMORY_SECONDS and (hit[1] is None or hit[2]>now):
        return dict(hit[1]) if hit[1] else None
    with open_db(db) as c:
        row=c.execute('SELECT u.*,s.csrf_hash,s.expires_at FROM bm_sessions s JOIN bm_users u ON u.id=s.user_id WHERE s.token_hash=?',
            (key,)).fetchone()
    user=None if (not row or not row['active'] or row['expires_at']<=now) else dict(safe_user(row),_csrf_hash=row['csrf_hash'])
    with _SESSIONS_LOCK:
        if len(_SESSIONS)>2000:_SESSIONS.clear()
        _SESSIONS[key]=(now,user,row['expires_at'] if row else 0)
    return dict(user) if user else None

def revoke(db,token):
    if token:
        with open_db(db) as c:c.execute('DELETE FROM bm_sessions WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))

def check_csrf(user,csrf):
    if not csrf or not hmac.compare_digest(csrf,user.get('_csrf_hash','')):raise AccessError('Session verification failed. Refresh and log in again.',403)

def allowed(user,module,level='view'):
    if user['role']=='admin':return True
    return LEVELS.get(user['permissions'].get(module,'none'),0)>=LEVELS[level]

def modules_for(url,method):
    """1C95: the pages an address of the Jobs / Shipping family belongs to — any one of them with the level asked opens it.
    The first is the page itself. Reading is also open to the pages that show the same records as part of their own work
    (Jobs compares the quote rates and shows a job's work orders; a delivery picks its work order). None = not of this family."""
    read=method in ('GET','HEAD')
    if url.startswith('/api/quotation-workorders'):return ('workorder','quotation','delivery') if read else ('workorder',)
    if url.startswith('/api/quote-records'):return ('quotedata','quotation') if read else ('quotedata',)
    if url=='/api/quote-data/export':return ('quotedata',)   # 1D19: the page's tables as an Excel file
    if url.startswith('/api/price-requests'):return ('quotedata',)   # 1D30: prices asked of suppliers with a link
    if url.startswith('/api/quotation-fixed-prices'):return ('quotedata','quotation') if read else ('quotedata',)   # 1D16
    if url.startswith('/api/quotation-lorry-quotes'):return ('quotedata','quotation','packing') if read else ('quotedata',)
    if url.startswith('/api/quotation-trips'):return ('quotation','quotedata','delivery') if read else ('quotation','quotedata')
    if url.startswith('/api/quotation-board/packing-list') or url.startswith('/api/quotation-board/lorry-fleet'):
        return ('packing','quotation') if read and url.endswith('/totals') else ('packing',)
    if url.startswith('/api/deliveries'):
        # 1C59: AI Verification may read it to find the proof
        return ('delivery','verification') if read and (url=='/api/deliveries/find' or '/photo/' in url) else ('delivery',)
    if url.startswith('/api/places/'):return ('quotation','quotedata','workorder','delivery','packing')
    return None

def allowed_any(user,modules,level='view'):
    return any(allowed(user,m,level) for m in modules)

def _profile(row):
    return {**safe_user(row), 'department': row['department'], 'jobTitle': row['job_title']}


def get_profile(database, user_id):
    with open_db(database) as c:
        row = c.execute('SELECT * FROM bm_users WHERE id=? AND active=1', (user_id,)).fetchone()
    if not row:
        raise AccessError('Sign in required', 401)
    return _profile(row)


def _profile_text(value, label, limit, required=False):
    if not isinstance(value, str):
        raise AccessError(label + ' must be text', 400)
    value = value.strip()
    if len(value) > limit or re.search(r'[\x00-\x1f\x7f\ud800-\udfff]', value) or (required and not value):
        raise AccessError(f'Enter a valid {label.lower()} (up to {limit} characters)', 400)
    return value


def _lock_profile_account(conn, user_id, token):
    row = conn.execute('SELECT * FROM bm_users WHERE id=? AND active=1 FOR UPDATE', (user_id,)).fetchone()
    session = conn.execute('SELECT 1 FROM bm_sessions WHERE user_id=? AND token_hash=? AND expires_at>?',
                           (user_id, hashlib.sha256((token or '').encode()).hexdigest(), int(time.time()))).fetchone()
    if not row or not session:
        raise AccessError('Sign in required', 401)
    return row


def update_profile(database, user_id, token, data):
    fields = {'displayName': ('Display name', 'display_name', 100),
              'department': ('Department', 'department', 80),
              'jobTitle': ('Job title', 'job_title', 80)}
    if not data or data.keys() - fields.keys():
        raise AccessError('Choose profile fields to update', 400)
    with open_db(database) as c:
        row = _lock_profile_account(c, user_id, token)
        values = [_profile_text(data[key], label, limit, key == 'displayName') if key in data else row[column]
                  for key, (label, column, limit) in fields.items()]
        updated = c.execute('''UPDATE bm_users SET display_name=?,department=?,job_title=?,updated_at=?
                             WHERE id=? RETURNING *''', (*values, utcnow(), user_id)).fetchone()
        return _profile(updated)


def change_password(database, user_id, token, data):
    if set(data) != {'currentPassword', 'newPassword'}:
        raise AccessError('Enter your current and new passwords', 400)
    new_password = data['newPassword']
    with open_db(database) as c:
        row = _lock_profile_account(c, user_id, token)
        now = time.monotonic()
        with _AUTH_LOCK:
            attempts = [t for t in _PASSWORD_CHANGE_ATTEMPTS.get(user_id, []) if now-t < _AUTH_WINDOW]
        if len(attempts) >= _AUTH_MAX_FAILURES:
            raise AccessError('Too many wrong passwords. Try again in 10 minutes.', 429)
        if not _password_matches(row, data['currentPassword']):
            with _AUTH_LOCK:
                _PASSWORD_CHANGE_ATTEMPTS[user_id] = [*attempts, now]
            raise AccessError('Current password is incorrect', 400)
        if new_password == data['currentPassword']:
            raise AccessError('Choose a password different from your current password', 400)
        salt, digest = password_digest(new_password)
        c.execute('UPDATE bm_users SET password_salt=?,password_hash=?,updated_at=? WHERE id=?',
                  (salt, digest, utcnow(), user_id))
        c.execute('DELETE FROM bm_password_resets WHERE user_id=?', (user_id,))
        c.execute('DELETE FROM bm_sessions WHERE user_id=?', (user_id,))
    with _AUTH_LOCK:
        _PASSWORD_CHANGE_ATTEMPTS.pop(user_id, None)
    _tell_password_changed(row, 'on My Profile')


def update_user(db,target_id,payload,actor_id):
    if not isinstance(payload,dict) or set(payload)-{'username','email','displayName','role','permissions','active','password'}:
        raise AccessError('Invalid account fields',400)
    with open_db(db) as c:
        actor_role=_account_manager(c, actor_id)
        row=c.execute('SELECT * FROM bm_users WHERE id=? FOR UPDATE',(target_id,)).fetchone()
        if not row:raise AccessError('User not found',404)
        role=payload.get('role',row['role']);active=payload.get('active',bool(row['active']))
        if not isinstance(role,str) or role not in ROLE_DEFAULTS:raise AccessError('Invalid role',400)
        if not isinstance(active,bool):raise AccessError('Invalid account status',400)
        _check_managed_roles(actor_role,row['role'],role)
        if target_id==actor_id and (role!=row['role'] or not active):raise AccessError('Cannot change your own role or deactivate your account',409)
        if target_id==actor_id and 'password' in payload:raise AccessError('Use My Profile to change your password',409)
        if row['role']=='admin' and row['active'] and (role!='admin' or not active):
            if c.execute("SELECT COUNT(*) FROM bm_users WHERE role='admin' AND active=1").fetchone()[0]<=1:raise AccessError('Cannot deactivate the last active administrator',409)
        display=_profile_text(payload.get('displayName',row['display_name']), 'Display name', 100, True)
        # Login identity is editable by an authorized account administrator.
        # Existing legacy usernames remain valid until explicitly changed.
        current_username=row['username']
        username=payload.get('username',current_username)
        if username!=current_username:username=valid_email(username)
        old_email=row['email'] if 'email' in row.keys() else None
        if 'email' in payload:
            new_email=valid_email(payload['email']) if payload['email'] else None
        else:
            new_email=old_email
        # Keep login and password recovery aligned for new email-first users;
        # a separately supplied recovery email remains an intentional override.
        if username!=current_username and 'email' not in payload and (not old_email or old_email.casefold()==current_username.casefold()):
            new_email=username
        identity_changed=username!=current_username or new_email!=old_email
        if identity_changed:_check_identity(c,username,new_email,target_id=target_id)
        old_perms=check_permissions(safe_user(row)['permissions'])
        perms=check_permissions(payload.get('permissions', defaults_for_role(role) if role != row['role'] else old_perms))
        if role=='admin':perms=defaults_for_role(role)
        if 'password' in payload:
            salt,digest=password_digest(payload['password'])
        else:salt,digest=row['password_salt'],row['password_hash']
        try:
            updated=c.execute('UPDATE bm_users SET username=?,display_name=?,email=?,password_salt=?,password_hash=?,role=?,permissions=?,active=?,updated_at=? WHERE id=? RETURNING *',
                      (username,display,new_email,salt,digest,role,json.dumps(perms),int(active),utcnow(),target_id)).fetchone()
        except _DB_INTEGRITY_ERROR:
            raise AccessError('Login or account email already in use',409)
        if not active or role!=row['role'] or 'password' in payload or perms!=old_perms or identity_changed:
            c.execute('DELETE FROM bm_sessions WHERE user_id=?',(target_id,))
        if not active or 'password' in payload or identity_changed:
            c.execute('DELETE FROM bm_password_resets WHERE user_id=?',(target_id,))
    # 1C23: the person hears what the administrator changed on the account
    changes=[]
    if role!=row['role']:changes.append(('Role',ROLE_NAME.get(row['role'],row['role'])+' → '+ROLE_NAME.get(role,role)))
    if bool(row['active'])!=active:changes.append(('Account','Active again' if active else 'Blocked (you cannot sign in)'))
    if 'password' in payload:changes.append(('Password','Set by the administrator — ask them for it, then change it on My Profile'))
    if identity_changed:changes.append(('Sign-in e-mail',new_email or username))
    elif perms!=old_perms:changes.append(('Access','The modules you can open changed'))
    if changes:
        _account_mail_later(new_email or (username if '@' in username else ''),display,'your account was changed',
            'an administrator changed your BoilerMech account.'+(' You were signed out; sign in again.' if active else ''),
            rows=tuple(changes),link=_public_link('/login.html') if active else '',button='Sign in',kind='account changed')
    # V1C22: Supabase Authentication follows a new e-mail, name or role
    if identity_changed or display!=row['display_name'] or role!=row['role']:
        _supabase_mirror_later('create',new_email or username,display,role,old=(old_email or current_username) if identity_changed else '')
    return safe_user(updated)

def delete_user(db,target_id,actor_id):
    if target_id==actor_id:raise AccessError('Cannot delete your own account',409)
    with open_db(db) as c:
        if _account_manager(c,actor_id)!='admin':raise AccessError('Only administrators can permanently delete accounts')
        row=c.execute('SELECT role,active,email,username FROM bm_users WHERE id=? FOR UPDATE',(target_id,)).fetchone()
        if not row:raise AccessError('User not found',404)
        if row['role']=='admin' and row['active'] and c.execute("SELECT COUNT(*) FROM bm_users WHERE role='admin' AND active=1").fetchone()[0]<=1:
            raise AccessError('Cannot delete the last administrator',409)
        c.execute('DELETE FROM bm_sessions WHERE user_id=?',(target_id,))
        c.execute('DELETE FROM bm_users WHERE id=?',(target_id,))
    _supabase_mirror_later('delete',row['email'] or row['username'])   # V1C22: Supabase Authentication follows
    return {'ok':True}


# Email recovery: codes are mailed to the verified account email, never returned to the caller.
# Legacy users without email must have an administrator add their email in User Management.
def reset_mail_ready():
    """1C23: a password-reset code can be e-mailed — by Supabase (login e-mails) or else by BoilerMech itself."""
    return _supabase_signup() or email_delivery.configured()

def request_password_reset(database, email, base=''):
    mail=valid_email(email,raise_error=False)
    if not mail or not reset_mail_ready():return
    now=int(time.time())
    with open_db(database) as c:
        row=c.execute('SELECT id,email,display_name,username FROM bm_users WHERE lower(email)=lower(?) AND active=1 FOR UPDATE',(mail,)).fetchone()
        if not row:return
        existing=c.execute('SELECT requested_at FROM bm_password_resets WHERE user_id=?',(row['id'],)).fetchone()
        if existing and existing['requested_at']>now-60:return
        # 1C23: login e-mails (sign-up and password-reset codes) come from Supabase Authentication, through the same
        # mailbox as every other BoilerMech e-mail; BoilerMech sends the code itself only when Supabase is not set up
        if _supabase_signup():
            c.execute('INSERT INTO bm_password_resets(user_id,token_hash,expires_at,requested_at,failed_attempts) VALUES(?,?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET token_hash=excluded.token_hash,expires_at=excluded.expires_at,requested_at=excluded.requested_at,failed_attempts=0',(row['id'],'supabase',now+3600,now))
            supa=(row['email'] or mail,row['display_name'] or row['username'])
        else:supa=None
        if not supa:
            code,salt,digest=_make_otp()
            c.execute('INSERT INTO bm_password_resets(user_id,token_hash,expires_at,requested_at,failed_attempts) VALUES(?,?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET token_hash=excluded.token_hash,expires_at=excluded.expires_at,requested_at=excluded.requested_at,failed_attempts=0',(row['id'],salt+':'+digest,now+600,now))
    if supa:
        try:supabase_auth.send_code(*supa,purpose='password reset');return
        except supabase_auth.AuthMailError as exc:
            with open_db(database) as c:c.execute("DELETE FROM bm_password_resets WHERE user_id=? AND token_hash='supabase'",(row['id'],))
            if not email_delivery.configured():raise email_delivery.MailError(str(exc))
        # Supabase could not send (for example its hourly limit): BoilerMech sends its own code from the same mailbox
        code,salt,digest=_make_otp()
        with open_db(database) as c:c.execute('INSERT INTO bm_password_resets(user_id,token_hash,expires_at,requested_at,failed_attempts) VALUES(?,?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET token_hash=excluded.token_hash,expires_at=excluded.expires_at,requested_at=excluded.requested_at,failed_attempts=0',(row['id'],salt+':'+digest,now+600,now))
    try:email_delivery.send_code(row['email'] or mail,code,'password_reset',name=row['display_name'] or row['username'],base=base)   # V1C·20: the address as it is saved on the account
    except email_delivery.MailError:
        with open_db(database) as c:c.execute('DELETE FROM bm_password_resets WHERE user_id=? AND token_hash=?',(row['id'],salt+':'+digest))
        raise

def pending_reset_requests(database):
    return [] # no administrator involvement: email delivery replaces the manual queue

def issue_reset_code(database, target_id, actor_id):
    """V136A: without an email server an administrator can hand a one-time 6-digit code to the
    employee in person / by phone. Only a digest is stored; it expires in 30 minutes, allows 5 tries,
    and the administrator never learns the new password."""
    if target_id==actor_id:raise AccessError('Use My Profile to change your password',409)
    # V1C·20: also when e-mail is set up — a company mail filter can hold the e-mailed code back
    now=int(time.time())
    with open_db(database) as c:
        actor_role=_account_manager(c,actor_id)
        row=c.execute('SELECT id,email,active,role FROM bm_users WHERE id=? FOR UPDATE',(target_id,)).fetchone()
        if not row or not row['active']:raise AccessError('User not found or inactive',404)
        _check_managed_roles(actor_role,row['role'])
        if not row['email']:raise AccessError('This user has no recovery email; set one first.',409)
        code,salt,digest=_make_otp()
        c.execute('INSERT INTO bm_password_resets(user_id,token_hash,expires_at,requested_at,failed_attempts) VALUES(?,?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET token_hash=excluded.token_hash,expires_at=excluded.expires_at,requested_at=excluded.requested_at,failed_attempts=0',(row['id'],salt+':'+digest,now+1800,now))
    return {'ok':True,'code':code,'email':row['email'],'expiresInMinutes':30,
            'message':'Give this code to the employee privately. They enter it on Forgot password → I have a code.'}

def reset_password_with_code(database, email, code, password):
    salt,digest=password_digest(password)
    error=AccessError('Invalid or expired reset code',400)
    mail=valid_email(email,raise_error=False)
    if not mail or not isinstance(code,str) or not re.fullmatch(r'[0-9]{6,10}',code):raise error
    now=int(time.time())
    with open_db(database) as c:
        user=c.execute('SELECT id,email,username,display_name FROM bm_users WHERE lower(email)=lower(?) AND active=1 FOR UPDATE',(mail,)).fetchone()
        if not user:raise error
        row=c.execute('SELECT user_id AS id,token_hash,expires_at,failed_attempts FROM bm_password_resets WHERE user_id=?',(user['id'],)).fetchone()
        if not row or row['expires_at']<=now or row['failed_attempts']>=5:raise error
        if row['token_hash']=='supabase':          # 1C23: the code was e-mailed by Supabase — Supabase checks it
            try:match=supabase_auth.verify(mail,code)
            except supabase_auth.AuthMailError as exc:raise AccessError(str(exc),503)
        else:
            try:stored_salt,stored_hash=row['token_hash'].split(':',1);match=hmac.compare_digest(stored_hash,_code_digest(code,stored_salt))
            except ValueError:match=False
        if not match:
            c.execute('UPDATE bm_password_resets SET failed_attempts=failed_attempts+1 WHERE user_id=?',(row['id'],))
            c.commit();raise error
        c.execute('UPDATE bm_users SET password_salt=?,password_hash=?,updated_at=? WHERE id=?',(salt,digest,utcnow(),row['id']))
        c.execute('DELETE FROM bm_password_resets WHERE user_id=?',(row['id'],))
        c.execute('DELETE FROM bm_sessions WHERE user_id=?',(row['id'],))
    _tell_password_changed(user, 'with a code from “Forgot password”')

# V59A self-registration: submission is NOT an active account.
# Registration passwords stay hashed, tracker is a bearer secret stored only by digest.
_REG_LOCK = threading.Lock()
_REG_ATTEMPTS = {}

def _registration_limit(key):
    now=time.monotonic()
    with _REG_LOCK:
        attempts=[t for t in _REG_ATTEMPTS.get(key,[]) if now-t<3600]
        if len(attempts)>=5:raise AccessError('Too many registration requests. Try again later.',429)
        attempts.append(now)
        _REG_ATTEMPTS[key]=attempts

def _supabase_signup():
    # 1C23: with Power Automate every e-mail — codes included — goes through the flow of the sender mailbox;
    # Supabase then only keeps the data (accounts, the mail log), it does not send
    try:return supabase_auth.enabled() and email_delivery.mode()!='flow'
    except Exception:return False


def _mail_later(job):
    """Account e-mails go out in the background: a slow mail server never holds up the page."""
    if not email_delivery.configured():return False
    def run():
        try:job()
        except Exception as exc:print('Account e-mail not sent:',type(exc).__name__,str(exc)[:120])
    if os.environ.get('BM_ACCOUNT_MAIL_SYNC')=='1' or os.environ.get('BM_HOSTED')=='1':run()
    else:threading.Thread(target=run,daemon=True,name='bm-account-mail').start()
    return True


def _tell_admins_later(database, event, mail, name):
    """1C26: a new registration is e-mailed to the BoilerMech sender mailbox (autopro@…) only — not to each
    administrator's own mailbox. Administrators see it in User Management."""
    own=str(email_delivery.settings().get('SMTP_FROM') or '').strip()
    if '@' not in own:return False
    admins=[(own,'BoilerMech team')]
    link=_public_link('/admin.html')
    def job():
        import email_templates
        for to,admin_name in admins:
            title='New registration: '+str(name)+(' (e-mail verified)' if event=='verified' else '')
            html=email_templates.account_request(admin_name,name,mail,event=='verified',link)
            email_delivery.send_notice(to,'Action needed · '+title,
                f'Hello {admin_name},\n\n{name} <{mail}> registered for BoilerMech'+(' and verified the e-mail address' if event=='verified' else '')
                +'.\nOpen User Management to approve (choose the role) or reject.\n\n'+(link+'\n' if link else ''),html,kind='registration → admin')
    return _mail_later(job)


def _tell_applicant_later(mail, name, approved, role='', note=''):
    link=_public_link('/login.html')
    def job():
        import email_templates
        subject=('Your BoilerMech account is active' if approved else 'Your BoilerMech registration')
        text=(f'Hello {name},\n\n'+(f'Your BoilerMech account is approved ({role}). Sign in with your e-mail and the password you chose.' if approved
              else 'Your registration was not approved.'+(' Note: '+note if note else '')+' Please contact your administrator.')+('\n\n'+link if link and approved else ''))
        email_delivery.send_notice(mail,'BoilerMech · '+subject,text,email_templates.account_decision(name,approved,role,note,link),kind='registration decision')
    return _mail_later(job)


def _public_link(path):
    base=(os.environ.get('BM_PUBLIC_URL') or email_delivery.settings().get('BM_PUBLIC_URL') or '').rstrip('/')   # 1C26: the cloud address wins
    return base+path if base else ''


ROLE_NAME={'user':'User','manager':'Manager','coo':'COO','admin':'Administrator'}


def _account_mail_later(to, name, title, intro, rows=(), link='', button='Open BoilerMech', note='', kind='account'):
    """1C23: one account e-mail (through the same flow as every BoilerMech e-mail), in the background."""
    to=str(to or '').strip()
    if not to or '@' not in to:return False
    def job():
        import email_templates
        text=f'Hello {name},\n\n{intro}\n'+''.join(f'{k}: {v}\n' for k,v in rows if v)+(f'\n{button}: {link}\n' if link else '')+(f'\n{note}\n' if note else '')
        email_delivery.send_notice(to,'BoilerMech · '+title,text,email_templates.account(title,name,intro,rows,link,button,note),kind=kind)
    return _mail_later(job)


def _tell_password_changed(row, how):
    _account_mail_later(row['email'] or (row['username'] if '@' in str(row['username']) else ''), row['display_name'] or row['username'],
        'your password was changed', 'the password of your BoilerMech account was just changed '+how+'. You were signed out everywhere; sign in again with the new password.',
        rows=(('Account', row['email'] or row['username']), ('When', _my_now())),
        link=_public_link('/login.html'), button='Sign in',
        note='If this was not you, tell your administrator at once — they can block the account and set a new password.', kind='password changed')


def register_request(database, email, display_name, password, confirmation=None, base=''):
    mail=valid_email(email)
    name=str(display_name or '').strip()
    if not 2<=len(name)<=100:raise AccessError('Full name must be 2–100 characters',400)
    if confirmation is not None and password!=confirmation:raise AccessError('Passwords do not match',400)
    supa=_supabase_signup()   # V1C·20: Supabase Authentication e-mails the code (boilermechnotify via Supabase SMTP)
    mail_ready=supa or email_delivery.configured()
    salt,digest=password_digest(password)
    _registration_limit(mail)
    token=secrets.token_urlsafe(24);tracking_hash=hashlib.sha256(token.encode()).hexdigest()
    code,code_salt,code_hash=_make_otp();now=int(time.time())
    with open_db(database) as c:
        c.execute('SELECT pg_advisory_xact_lock(749210111)')
        if c.execute('SELECT id FROM bm_users WHERE lower(username)=lower(?) OR lower(email)=lower(?)',(mail,mail)).fetchone():
            raise AccessError('Email already registered. Use Sign In or Forgot Password.',409)
        waiting=c.execute("SELECT id,email_verified,verification_hash FROM bm_registration_requests WHERE lower(email)=lower(?) AND status='pending'",(mail,)).fetchone()
        if waiting and (waiting['email_verified'] or not waiting['verification_hash']):
            raise AccessError('Your registration was already received and is waiting for your administrator. You will get an e-mail when the account is active.',409)
        if waiting:   # 1D02: the code was never entered (the page was closed): registering again starts afresh, with a new code
            c.execute("DELETE FROM bm_registration_requests WHERE id=? AND status='pending' AND email_verified=0",(waiting['id'],))
        try:
            if supa:
                c.execute("""INSERT INTO bm_registration_requests
                (username,display_name,email,password_salt,password_hash,tracking_hash,requested_at,email_verified,verification_hash,verification_salt,verification_expires_at,verification_attempts,verification_sent_at)
                VALUES(?,?,?,?,?,?,?,0,'supabase','supabase',?,0,?) RETURNING id""",(mail,name,mail,salt,digest,tracking_hash,now,now+3600,now))
            elif mail_ready:
                c.execute("""INSERT INTO bm_registration_requests
                (username,display_name,email,password_salt,password_hash,tracking_hash,requested_at,email_verified,verification_hash,verification_salt,verification_expires_at,verification_attempts,verification_sent_at)
                VALUES(?,?,?,?,?,?,?,0,?,?,?,0,?) RETURNING id""",(mail,name,mail,salt,digest,tracking_hash,now,code_hash,code_salt,now+600,now))
            else:
                # V136A: no email server. No code exists (verification_hash NULL); the administrator
                # confirms the person's identity directly and approval marks the email as verified.
                c.execute("""INSERT INTO bm_registration_requests
                (username,display_name,email,password_salt,password_hash,tracking_hash,requested_at,email_verified,verification_hash,verification_salt,verification_expires_at,verification_attempts,verification_sent_at)
                VALUES(?,?,?,?,?,?,?,0,NULL,NULL,NULL,0,NULL) RETURNING id""",(mail,name,mail,salt,digest,tracking_hash,now))
        except _DB_INTEGRITY_ERROR:raise AccessError('An application already exists for this email.',409)
    if not mail_ready:
        _tell_admins_later(database,'new',mail,name)
        return {'ok':True,'trackingCode':token,'status':'pending_approval','verification':'admin',
                'message':'Application received. Your administrator will confirm your identity and activate your account. Keep your tracking code to check the status.'}
    if supa:
        try:
            supabase_auth.send_code(mail,name)
            return {'ok':True,'trackingCode':token,'status':'email_verification_required','codeSource':'supabase',
                    'message':'A verification code was sent to your email by BoilerMech (Supabase). Enter it to finish, then your administrator activates the account.'}
        except supabase_auth.AuthMailError as exc:
            print('Supabase sign-up e-mail failed:',str(exc)[:160])
            if not email_delivery.configured():
                with open_db(database) as c:   # nobody can e-mail a code: the administrator confirms the person instead
                    c.execute("UPDATE bm_registration_requests SET verification_hash=NULL,verification_salt=NULL,verification_expires_at=NULL,verification_sent_at=NULL WHERE tracking_hash=?",(tracking_hash,))
                _tell_admins_later(database,'new',mail,name)
                return {'ok':True,'trackingCode':token,'status':'pending_approval','verification':'admin',
                        'message':'Application received, but the code e-mail could not be sent ('+str(exc)[:120]+'). Your administrator will confirm your identity and activate your account.'}
            with open_db(database) as c:
                c.execute('UPDATE bm_registration_requests SET verification_hash=?,verification_salt=?,verification_expires_at=? WHERE tracking_hash=?',(code_hash,code_salt,now+600,tracking_hash))
    try:email_delivery.send_code(mail,code,'registration',name=name,base=base)
    except email_delivery.MailError:
        # No code was delivered: remove this new unverified request so the user can retry.
        with open_db(database) as c:
            c.execute('DELETE FROM bm_registration_requests WHERE tracking_hash=? AND email_verified=0',(tracking_hash,))
        raise
    return {'ok':True,'trackingCode':token,'status':'email_verification_required','message':'A 6-digit verification code was sent to your email. Verify before administrator approval.'}

def verify_registration_email(database, token, code):
    error=AccessError('Invalid or expired verification code',400)
    code=str(code or '').strip() if isinstance(code,str) else code
    if not isinstance(token,str) or not 16<=len(token)<=128 or not isinstance(code,str) or not re.fullmatch(r'[0-9]{6,10}',code):raise error
    digest=hashlib.sha256(token.encode()).hexdigest();now=int(time.time())
    with open_db(database) as c:
        row=c.execute('SELECT id,email,display_name,email_verified,status,verification_hash,verification_salt,verification_expires_at,verification_attempts FROM bm_registration_requests WHERE tracking_hash=? FOR UPDATE',(digest,)).fetchone()
        if not row or row['status']!='pending':raise error
        if row['email_verified']:return {'ok':True,'status':'pending_approval'}
        if not row['verification_expires_at'] or row['verification_expires_at']<=now or row['verification_attempts']>=5:raise error
        if row['verification_hash']=='supabase':
            # V1C·20: Supabase Authentication checks the code it e-mailed
            try:good=supabase_auth.verify(row['email'],code)
            except supabase_auth.AuthMailError as exc:raise AccessError(str(exc),503)
        else:
            good=len(code)==6 and hmac.compare_digest(row['verification_hash'] or '',_code_digest(code,row['verification_salt']))
        if not good:
            c.execute('UPDATE bm_registration_requests SET verification_attempts=verification_attempts+1 WHERE id=?',(row['id'],))
            c.commit();raise error
        c.execute('UPDATE bm_registration_requests SET email_verified=1,verification_hash=NULL,verification_salt=NULL WHERE id=?',(row['id'],))
        who=(row['email'],row['display_name'])
    _tell_admins_later(database,'verified',*who)
    # 1C23: the person who registered hears that the request arrived and what happens next
    _account_mail_later(who[0],who[1],'registration received — waiting for approval',
        'your e-mail address is confirmed and your registration was sent to the administrator. You will get an e-mail as soon as it is approved — then sign in with your e-mail and the password you chose.',
        rows=(('E-mail',who[0]),('Status','Waiting for administrator approval')),kind='registration received')
    return {'ok':True,'status':'pending_approval','message':'Email verified. Administrator approval is now pending.'}

def resend_registration_code(database, token):
    if not isinstance(token,str) or not 16<=len(token)<=128:raise AccessError('Invalid tracking code',400)
    digest=hashlib.sha256(token.encode()).hexdigest();now=int(time.time())
    with open_db(database) as c:
        row=c.execute('SELECT id,email,display_name,email_verified,verification_sent_at,verification_hash,status FROM bm_registration_requests WHERE tracking_hash=? FOR UPDATE',(digest,)).fetchone()
        if not row or row['status']!='pending' or row['email_verified']:raise AccessError('Registration cannot be resent',400)
        if row['verification_sent_at'] and row['verification_sent_at']>now-60:raise AccessError('Wait 60 seconds before requesting another code',429)
        if row['verification_hash']=='supabase' and _supabase_signup():
            c.execute('UPDATE bm_registration_requests SET verification_expires_at=?,verification_sent_at=?,verification_attempts=0 WHERE id=?',(now+3600,now,row['id']))
            supa_row=(row['email'],row['display_name'])
        else:
            supa_row=None
            email_delivery.ensure_configured()
    if supa_row:
        try:supabase_auth.send_code(*supa_row)
        except supabase_auth.AuthMailError as exc:raise AccessError(str(exc),503)
        return {'ok':True,'message':'A new verification code has been sent.'}
    with open_db(database) as c:
        row=c.execute('SELECT id,email FROM bm_registration_requests WHERE tracking_hash=? FOR UPDATE',(digest,)).fetchone()
        code,salt,hashcode=_make_otp()
        c.execute('UPDATE bm_registration_requests SET verification_hash=?,verification_salt=?,verification_expires_at=?,verification_sent_at=?,verification_attempts=0 WHERE id=?',(hashcode,salt,now+600,now,row['id']))
    email_delivery.send_code(row['email'],code,'registration')
    return {'ok':True,'message':'A new verification code has been sent.'}

def registration_status(database, token):
    if not isinstance(token,str) or not 16<=len(token)<=128:raise AccessError('Invalid tracking code',400)
    digest=hashlib.sha256(token.encode()).hexdigest()
    with open_db(database) as c:
        row=c.execute('SELECT status,email_verified,verification_hash,requested_at,reviewed_at,review_note FROM bm_registration_requests WHERE tracking_hash=?',(digest,)).fetchone()
    if not row:raise AccessError('Tracking code not found',404)
    admin_mode=row['status']=='pending' and not row['email_verified'] and not row['verification_hash']
    return {'status':('pending_approval' if admin_mode else 'pending_email_verification' if row['status']=='pending' and not row['email_verified'] else row['status']),
            'verification':'admin' if admin_mode else 'email','requestedAt':row['requested_at'],'reviewedAt':row['reviewed_at'],'note':row['review_note'] if row['status']=='rejected' else None}

def list_registration_requests(database):
    with open_db(database) as c:
        rows=c.execute('''SELECT id,username,display_name,email,email_verified,verification_hash,status,requested_at,reviewed_at,review_note
                FROM bm_registration_requests ORDER BY CASE WHEN status='pending' THEN 0 ELSE 1 END,requested_at DESC LIMIT 300''').fetchall()
    return [{'id':r['id'],'username':r['username'],'displayName':r['display_name'],'email':r['email'],'emailVerified':bool(r['email_verified']),
             'verificationMode':'admin' if (not r['email_verified'] and not r['verification_hash']) else 'email','status':r['status'],'requestedAt':r['requested_at'],'reviewedAt':r['reviewed_at'],'note':r['review_note']} for r in rows]

def decide_registration(database, request_id, actor_id, action, role='user', permissions=None, note='', identity_confirmed=False):
    if action not in ('approve','reject'):raise AccessError('Invalid registration action',400)
    if role not in ('user','manager','coo'):raise AccessError('Invalid registration role',400)
    perms=check_permissions(permissions if permissions is not None else defaults_for_role(role))
    note=str(note or '').strip()[:500]
    now=int(time.time())
    with open_db(database) as c:
        actor_role=_account_manager(c,actor_id)
        if action=='approve':_check_managed_roles(actor_role,role)
        # Row lock ensures two concurrent reviewers cannot approve a request twice.
        r=c.execute('SELECT * FROM bm_registration_requests WHERE id=? FOR UPDATE',(request_id,)).fetchone()
        if not r:raise AccessError('Registration not found',404)
        if r['status']!='pending':raise AccessError('Registration already reviewed',409)
        admin_verified=action=='approve' and not r['email_verified'] and not r['verification_hash']
        # 1D02: the code was never entered — the administrator (nobody else) can say "I know this person" and approve
        if action=='approve' and not r['email_verified'] and r['verification_hash'] and identity_confirmed is True:
            if actor_role!='admin':raise AccessError('Only an administrator can approve a registration whose e-mail is not confirmed',403)
            admin_verified=True;note=note or 'Identity confirmed by the administrator (the e-mail code was not entered)'
        if action=='approve' and not r['email_verified'] and not admin_verified:raise AccessError('Employee must verify their email before approval',409)
        if action=='reject':
            c.execute("UPDATE bm_registration_requests SET status='rejected',reviewed_at=?,reviewed_by=?,review_note=?,password_hash='',password_salt='' WHERE id=?",(now,actor_id,note,request_id))
            _tell_applicant_later(r['email'],r['display_name'],False,note=note)
            return {'ok':True,'status':'rejected'}
        _check_identity(c,r['email'],r['email'],request_id=request_id)
        try:
            cur=c.execute('''INSERT INTO bm_users (username,email,display_name,password_salt,password_hash,role,permissions,active,created_at,updated_at)
                 VALUES(?,?,?,?,?,?,?,1,?,?) RETURNING id''',(r['email'],r['email'],r['display_name'],r['password_salt'],r['password_hash'],role,json.dumps(perms),utcnow(),utcnow()))
            new_id=cur.lastrowid
        except _DB_INTEGRITY_ERROR:raise AccessError('Username already exists',409)
        if admin_verified and not note:note='Identity confirmed by administrator (no email server)'
        c.execute("UPDATE bm_registration_requests SET status='approved',email_verified=1,reviewed_at=?,reviewed_by=?,review_note=?,user_id=?,password_hash='',password_salt='' WHERE id=?",(now,actor_id,note,new_id,request_id))
    _tell_applicant_later(r['email'],r['display_name'],True,role={'user':'User','manager':'Manager','coo':'COO'}.get(role,role))
    _supabase_mirror_later('create',r['email'],r['display_name'],role)
    return {'ok':True,'status':'approved','userId':new_id}


# ───────────────────────── V1C22: invitations ─────────────────────────
# The administrator enters only the e-mail, the name and the role (and module permissions). The person gets an
# invitation e-mail with a link, chooses a password on that page and the account exists — active, with that role.
# Nobody else ever sees or types the password. The link works once and expires after INVITE_DAYS.
INVITE_DAYS = 7
INVITE_TABLE = '''CREATE TABLE IF NOT EXISTS bm_invitations (
  id BIGSERIAL PRIMARY KEY, email TEXT NOT NULL, display_name TEXT NOT NULL, role TEXT NOT NULL,
  permissions TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'pending',
  invited_by BIGINT, invited_at BIGINT NOT NULL, expires_at BIGINT NOT NULL, sent_at BIGINT, accepted_at BIGINT,
  user_id BIGINT, mail_status TEXT)'''


def _invite_table(c):
    c.execute(INVITE_TABLE)


def _token_hash(token):
    return hashlib.sha256(str(token or '').encode('utf-8')).hexdigest()


def _invite_link(base, token):
    root = (_public_link('') or str(base or '')).rstrip('/')
    return root + '/accept-invite.html#t=' + token


def _invite_row(r):
    now = int(time.time())
    status = r['status'] if not (r['status'] == 'pending' and r['expires_at'] < now) else 'expired'
    return {'id': r['id'], 'email': r['email'], 'displayName': r['display_name'], 'role': r['role'], 'status': status,
            'invitedAt': r['invited_at'], 'expiresAt': r['expires_at'], 'sentAt': r['sent_at'], 'mailStatus': r['mail_status'] or ''}


def _send_invitation(email, name, role, link, inviter):
    """Returns '' when the e-mail went out, otherwise why not (the administrator then copies the link)."""
    if not email_delivery.configured():
        return 'E-mail is not set up — copy the link and send it yourself'
    import email_templates
    role_name = {'user': 'User', 'manager': 'Manager', 'coo': 'COO', 'admin': 'Administrator'}.get(role, role)
    try:
        email_delivery.send_notice(
            email, 'BoilerMech · you are invited to BoilerMech Logistics',
            f'Hello {name},\n\n{inviter} invited you to BoilerMech Logistics as {role_name}.\n'
            f'Open this link to choose your password and create your account (it works once, for {INVITE_DAYS} days):\n\n{link}\n\n'
            'After that, sign in with your e-mail address and the password you chose.\n',
            email_templates.invitation(name, inviter, role_name, link, INVITE_DAYS), kind='invitation')
        return ''
    except Exception as exc:   # noqa: BLE001 — the invitation is kept; the administrator can resend or copy the link
        return 'Not sent: ' + str(exc)[:160]


def create_invitation(database, email, display_name, role, permissions, actor_id, base=''):
    mail = valid_email(email)
    name = _profile_text(display_name, 'Display name', 100, True)
    if not isinstance(role, str) or role not in ROLE_DEFAULTS:
        raise AccessError('Invalid role', 400)
    perms = check_permissions(permissions if permissions is not None else defaults_for_role(role))
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with open_db(database) as c:
        _invite_table(c)
        actor_role = _account_manager(c, actor_id)
        _check_managed_roles(actor_role, role)
        _check_identity(c, mail, mail)
        inviter = c.execute('SELECT display_name,username FROM bm_users WHERE id=?', (actor_id,)).fetchone()
        inviter = (inviter['display_name'] or inviter['username']) if inviter else 'Your administrator'
        # a new invitation for the same address replaces the old one (its link stops working)
        c.execute("UPDATE bm_invitations SET status='cancelled' WHERE lower(email)=lower(?) AND status='pending'", (mail,))
        inv_id = c.execute('''INSERT INTO bm_invitations (email,display_name,role,permissions,token_hash,status,invited_by,invited_at,expires_at)
                              VALUES (?,?,?,?,?,'pending',?,?,?) RETURNING id''',
                           (mail, name, role, json.dumps(perms), _token_hash(token), actor_id, now, now + INVITE_DAYS * 86400)).fetchone()[0]
    link = _invite_link(base, token)
    why = _send_invitation(mail, name, role, link, inviter)
    with open_db(database) as c:
        c.execute('UPDATE bm_invitations SET sent_at=?, mail_status=? WHERE id=?', (now if not why else None, why or 'sent', inv_id))
    out = {'ok': True, 'id': inv_id, 'email': mail, 'sent': not why, 'message': why or f'Invitation e-mailed to {mail}.'}
    if why:
        out['link'] = link            # only to the administrator who invited, when the e-mail could not go out
    return out


def list_invitations(database):
    with open_db(database) as c:
        _invite_table(c)
        rows = c.execute("SELECT * FROM bm_invitations WHERE status='pending' ORDER BY invited_at DESC").fetchall()
    return [_invite_row(r) for r in rows]


def resend_invitation(database, invitation_id, actor_id, base=''):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with open_db(database) as c:
        _invite_table(c)
        actor_role = _account_manager(c, actor_id)
        r = c.execute('SELECT * FROM bm_invitations WHERE id=? FOR UPDATE', (invitation_id,)).fetchone()
        if not r or r['status'] != 'pending':
            raise AccessError('Invitation not found or already used', 404)
        _check_managed_roles(actor_role, r['role'])
        c.execute('UPDATE bm_invitations SET token_hash=?, invited_at=?, expires_at=? WHERE id=?',
                  (_token_hash(token), now, now + INVITE_DAYS * 86400, invitation_id))
        inviter = c.execute('SELECT display_name,username FROM bm_users WHERE id=?', (actor_id,)).fetchone()
        inviter = (inviter['display_name'] or inviter['username']) if inviter else 'Your administrator'
    link = _invite_link(base, token)
    why = _send_invitation(r['email'], r['display_name'], r['role'], link, inviter)
    with open_db(database) as c:
        c.execute('UPDATE bm_invitations SET sent_at=?, mail_status=? WHERE id=?', (now if not why else None, why or 'sent', invitation_id))
    out = {'ok': True, 'sent': not why, 'message': why or f'Invitation e-mailed again to {r["email"]} (the old link no longer works).'}
    if why:
        out['link'] = link
    return out


def cancel_invitation(database, invitation_id, actor_id):
    with open_db(database) as c:
        _invite_table(c)
        actor_role = _account_manager(c, actor_id)
        r = c.execute('SELECT role,status FROM bm_invitations WHERE id=? FOR UPDATE', (invitation_id,)).fetchone()
        if not r:
            raise AccessError('Invitation not found', 404)
        _check_managed_roles(actor_role, r['role'])
        c.execute("UPDATE bm_invitations SET status='cancelled' WHERE id=? AND status='pending'", (invitation_id,))
    return {'ok': True}


def _pending_invitation(c, token):
    r = c.execute("SELECT * FROM bm_invitations WHERE token_hash=? AND status='pending'", (_token_hash(token),)).fetchone() \
        if token and len(str(token)) >= 20 else None
    if not r:
        raise AccessError('This invitation link is not valid any more. Ask your administrator to send a new one.', 404)
    if r['expires_at'] < int(time.time()):
        raise AccessError('This invitation has expired. Ask your administrator to send a new one.', 410)
    return r


def invitation_info(database, token):
    """What the invitation page shows before the person chooses a password."""
    with open_db(database) as c:
        _invite_table(c)
        r = _pending_invitation(c, token)
    return {'email': r['email'], 'displayName': r['display_name'],
            'role': {'user': 'User', 'manager': 'Manager', 'coo': 'COO', 'admin': 'Administrator'}.get(r['role'], r['role'])}


def accept_invitation(database, token, password, confirmation=None, display_name=None):
    """Creates the account from the invitation: e-mail and role as invited, the password the person chose."""
    if confirmation is not None and password != confirmation:
        raise AccessError('Passwords do not match', 400)
    now = int(time.time())
    with open_db(database) as c:
        _invite_table(c)
        c.execute('SELECT pg_advisory_xact_lock(749210111)')
        r = _pending_invitation(c, token)
        name = _profile_text(display_name or r['display_name'], 'Display name', 100, True)
        _check_identity(c, r['email'], r['email'])
        salt, digest = password_digest(password)
        try:
            new_id = c.execute('''INSERT INTO bm_users (username,email,display_name,password_salt,password_hash,role,permissions,active,created_at,updated_at)
                                  VALUES (?,?,?,?,?,?,?,1,?,?) RETURNING id''',
                               (r['email'], r['email'], name, salt, digest, r['role'], r['permissions'], utcnow(), utcnow())).lastrowid
        except _DB_INTEGRITY_ERROR:
            raise AccessError('An account with this e-mail already exists — sign in instead', 409)
        c.execute("UPDATE bm_invitations SET status='accepted', accepted_at=?, user_id=? WHERE id=?", (now, new_id, r['id']))
        inviter = c.execute('SELECT email,username,display_name FROM bm_users WHERE id=? AND active=1', (r['invited_by'],)).fetchone() if r['invited_by'] else None
    _supabase_mirror_later('create', r['email'], name, r['role'])
    # 1C23: welcome e-mail to the new person
    role_name = ROLE_NAME.get(r['role'], r['role'])
    _account_mail_later(r['email'], name, 'your account is ready', 'your BoilerMech account is ready. Sign in with your e-mail address and the password you just chose.',
                        rows=(('Account', r['email']), ('Role', role_name)), link=_public_link('/login.html'), button='Sign in', kind='welcome')
    # 1D05: that somebody accepted goes to the sender mailbox (autopro@…), not to the administrator who invited
    own = str(email_delivery.settings().get('SMTP_FROM') or '').strip()
    if '@' in own:
        by = (inviter['display_name'] or inviter['username']) if inviter else ''
        _account_mail_later(own, 'BoilerMech team', f'{name} accepted the invitation',
                            f'{name} accepted the invitation and the account is now active.', rows=(('Account', r['email']), ('Role', role_name), ('Invited by', by)),
                            link=_public_link('/admin.html'), button='Open User Management', kind='invitation accepted')
    return {'ok': True, 'email': r['email'], 'message': 'Your account is ready. Sign in with your e-mail address and your new password.'}


# ───────────────────────── V1C22: Supabase Authentication mirrors the BoilerMech accounts ─────────────────────────
def _supabase_mirror_later(action, email, name='', role='', old=''):
    """Keep Supabase → Authentication → Users the same as BoilerMech's accounts (needs the project's secret key)."""
    try:
        import supabase_admin
        if not supabase_admin.enabled():
            return False
    except Exception:
        return False

    def run():
        try:
            if action == 'create':
                if old and str(old).strip().lower() != str(email or '').strip().lower():
                    supabase_admin.delete_user(old)
                supabase_admin.ensure_user(email, name, role)
            elif action == 'delete':
                supabase_admin.delete_user(email)
        except Exception as exc:   # noqa: BLE001 — the BoilerMech account change already happened
            print('Supabase Authentication not updated:', type(exc).__name__, str(exc)[:160])
    if os.environ.get('BM_ACCOUNT_MAIL_SYNC') == '1':
        run()
    else:
        threading.Thread(target=run, daemon=True, name='bm-supabase-mirror').start()
    return True
