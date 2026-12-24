#!/usr/bin/env python3
"""BoilerMech Logistics on the company's own Windows server (AutoPro VM), behind IIS at /<app>/.

The same program as on Vercel (app/server.py), started here as a Windows service on 127.0.0.1. This file only adds what
the VM needs, so the program itself stays one and the same:
  · settings come from the .env beside this file
  · every address lives under /<app>/ (IIS passes it on as it is)
  · the session cookie is <app>_session, signed, for /<app> only, and ends after SESSION_IDLE_MINUTES without activity
  · people sign in through the shared login service (LOGIN_MODE=shared) or, until that service is ready, with their
    BoilerMech account (LOGIN_MODE=own)
  · /<app>/api/health answers {"status":"ok","version":…,"db":"ok"}
  · the log is one JSON line per entry on stdout (WinSW keeps it in C:\\apps\\logs\\<app>)
The program folder is read-only for the service account, and a deploy replaces it. The program writes some files next to
itself, so it runs from a copy in DATA_DIR (made once per version). Everything worth keeping is in PostgreSQL and in
DATA_DIR\\files."""
import datetime
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import sys
import threading
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent


# ── settings ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def read_env(path):
    out = {}
    try:
        text = Path(path).read_text(encoding='utf-8-sig')
    except OSError:
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
            v = v[1:-1]
        out[k.strip()] = v
    return out


class Stop(SystemExit):
    pass


def settings(env=None):
    """The checked settings. Stops with a plain sentence when something is missing (it is then in the error log)."""
    e = dict(read_env(HERE / '.env'))
    e.update({k: v for k, v in os.environ.items() if k in e or k.startswith(('DB_', 'SESSION_', 'AUTH_', 'AI_GATEWAY'))})
    e.update(env or {})
    get = lambda k, d='': str(e.get(k) or d).strip()
    missing = [k for k in ('PORT', 'BASE_PATH', 'DB_NAME', 'DB_USER', 'DB_PASSWORD', 'SESSION_SECRET', 'DATA_DIR', 'PUBLIC_ORIGIN')
               if not get(k) or get(k).startswith('<')]
    if missing:
        raise Stop('The .env file is not complete: ' + ', '.join(missing))
    base = '/' + get('BASE_PATH').strip('/')
    if not re.fullmatch(r'/[a-z0-9-]{1,40}', base):
        raise Stop('BASE_PATH must be one short name, for example /elogistic')
    if get('HOST', '127.0.0.1') != '127.0.0.1':
        raise Stop('HOST must be 127.0.0.1: only IIS on this server may reach the program')
    if get('DB_SERVER', '127.0.0.1') not in ('127.0.0.1', 'localhost'):
        raise Stop('DB_SERVER must be 127.0.0.1')
    if len(get('SESSION_SECRET')) < 32:
        raise Stop('SESSION_SECRET is too short (32 characters or more)')
    mode = get('LOGIN_MODE', 'own')
    if mode not in ('own', 'shared'):
        raise Stop('LOGIN_MODE must be own or shared')
    if mode == 'shared' and (not get('AUTH_SERVICE_TOKEN') or get('AUTH_SERVICE_TOKEN').startswith('<')):
        raise Stop('LOGIN_MODE=shared needs AUTH_SERVICE_TOKEN')
    try:
        idle = max(5, min(24 * 60, int(get('SESSION_IDLE_MINUTES', '30'))))
        port = int(get('PORT'))
    except ValueError:
        raise Stop('PORT and SESSION_IDLE_MINUTES must be numbers')
    e.update(_base=base, _app=base[1:], _idle=idle, _port=port, _mode=mode, _origin=get('PUBLIC_ORIGIN').rstrip('/'))
    return e


def program_environment(c):
    """What app/ reads from its environment."""
    get = lambda k, d='': str(c.get(k) or d).strip()
    real = lambda k: '' if get(k).startswith('<') else get(k)
    q = lambda s: urllib.parse.quote(s, safe='')
    data = Path(get('DATA_DIR'))
    env = {
        'BM_VM': '1', 'BM_OFFLINE': '1', 'BM_AI_WEB': '0', 'BM_EGRESS_METER': '0', 'BM_IMPORT_LCL2026_ON_START': '0',
        'BM_HOST': '127.0.0.1', 'BM_PORT': str(c['_port']), 'BM_BASE_PATH': c['_base'],
        'BM_PUBLIC_URL': c['_origin'] + c['_base'], 'BM_ALLOWED_ORIGINS': c['_origin'],
        'BM_TRUST_PROXY': '1', 'BM_SECURE_COOKIES': '1',
        'BOILERMECH_DATABASE_URL': 'postgresql://%s:%s@127.0.0.1:%s/%s' % (q(get('DB_USER')), q(get('DB_PASSWORD')), get('DB_PORT', '5432'), q(get('DB_NAME'))),
        'BM_STORAGE_DIR': str(data / 'files'),
        'PYTHONUTF8': '1', 'OMP_THREAD_LIMIT': '1',
    }
    tess = HERE / 'tesseract' / 'tesseract.exe'
    if tess.is_file():
        env.update(TESSERACT_CMD=str(tess), TESSDATA_PREFIX=str(tess.parent / 'tessdata'))
    if real('SMTP_HOST'):
        env.update(MAIL_MODE='smtp', SMTP_HOST=get('SMTP_HOST'), SMTP_PORT=get('SMTP_PORT', '25'), SMTP_SECURITY='relay',
                   SMTP_FROM=get('SMTP_FROM', 'autopro@boilermech.com'), SMTP_SENDER_NAME=get('SMTP_SENDER_NAME', 'BoilerMech Logistics'))
    elif real('PA_FLOW_URL'):        # the Power Automate flow of the old system: only where the server may reach Microsoft
        env.update(MAIL_MODE='flow', PA_FLOW_URL=get('PA_FLOW_URL'), SMTP_FROM=get('SMTP_FROM', 'autopro@boilermech.com'),
                   SMTP_SENDER_NAME=get('SMTP_SENDER_NAME', 'BoilerMech Logistics'))
    # Claude: through the AI gateway of this server (when its address for messages is known: AI_GATEWAY_PATH), or with a
    # Claude key of the app's own (ANTHROPIC_API_KEY)
    if real('AI_GATEWAY_TOKEN') and real('AI_GATEWAY_PATH'):
        env.update(BM_AI_API_URL=get('AI_GATEWAY_URL', 'http://127.0.0.1:3100').rstrip('/') + '/' + get('AI_GATEWAY_PATH').lstrip('/'),
                   BM_AI_GATEWAY_TOKEN=get('AI_GATEWAY_TOKEN'), BM_AI_DISABLED='0')
    elif real('ANTHROPIC_API_KEY'):
        env.update(ANTHROPIC_API_KEY=get('ANTHROPIC_API_KEY'), BM_AI_DISABLED='0')
        if real('HTTPS_PROXY'):          # the company's outbound proxy, for Claude only — never for this server's own services
            env.update(HTTPS_PROXY=get('HTTPS_PROXY'), NO_PROXY='127.0.0.1,localhost')
    else:
        env['BM_AI_DISABLED'] = '1'
    env.update({k: v for k, v in c.items() if k.startswith('BM_') and v})
    return env


# ── the log ──────────────────────────────────────────────────────────────────────────────────────────────────────────
class JsonLines(io.TextIOBase):
    """Every printed line becomes one JSON line (level, time, msg); nothing is lost and nothing is held back."""

    def __init__(self, out, level):
        self._out, self._level, self._rest, self._lock = out, level, '', threading.Lock()

    def writable(self):
        return True

    def write(self, s):
        with self._lock:
            text = self._rest + str(s)
            *lines, self._rest = text.split('\n')
            for line in lines:
                if line.strip():
                    self._one(line.rstrip())
        return len(s)

    def _one(self, line):
        self.entry({'msg': line[:4000]})

    def entry(self, d):
        row = {'level': self._level, 'time': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')}
        row.update(d)
        try:
            self._out.write(json.dumps(row, ensure_ascii=True) + '\n')
            self._out.flush()
        except (OSError, ValueError):
            pass

    def flush(self):
        try:
            self._out.flush()
        except (OSError, ValueError):
            pass


# ── the copy the program runs from ───────────────────────────────────────────────────────────────────────────────────
def version():
    return json.loads((HERE / 'package.json').read_text(encoding='utf-8'))['version']


def _fingerprint(src):
    h = hashlib.sha256()
    for p in sorted(src.rglob('*')):
        if p.is_file():
            st = p.stat()
            h.update(('%s|%d|%d\n' % (p.relative_to(src).as_posix(), st.st_size, int(st.st_mtime))).encode())
    return h.hexdigest()[:10]


def working_copy(data):
    """DATA_DIR\\run\\<version>-<fingerprint>: made the first time this version starts; older copies are removed."""
    src, run = HERE / 'app', Path(data) / 'run'
    run.mkdir(parents=True, exist_ok=True)
    dst = run / ('%s-%s' % (version(), _fingerprint(src)))
    if not (dst / '.complete').is_file():
        shutil.rmtree(dst, ignore_errors=True)
        part = run / ('part-%d' % os.getpid())
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(src, part, ignore=shutil.ignore_patterns('.env*'), copy_function=shutil.copyfile)
        for p in part.rglob('*'):            # the program folder is read-only; its copy must not be
            try:
                os.chmod(p, 0o755 if p.is_dir() else 0o644)
            except OSError:
                pass
        (part / '.complete').write_text(version(), encoding='utf-8')
        os.replace(part, dst)
    for old in run.iterdir():
        if old != dst:
            shutil.rmtree(old, ignore_errors=True)
    return dst


# ── addresses ────────────────────────────────────────────────────────────────────────────────────────────────────────
def safe_return(value, base):
    """The page to open after signing in: only inside this app, never the sign-in page or the API."""
    home = base + '/'
    value = value if isinstance(value, str) else ''
    if not value.startswith(home) or '\\' in value or len(value) > 1500 or re.search(r'[\x00-\x20\x7f]', value):
        return home
    u = urllib.parse.urlsplit(value)
    path = urllib.parse.unquote(u.path)
    if u.scheme or u.netloc or '..' in path.split('/') or '//' in path or '\\' in path or not path.startswith(home):
        return home
    if re.match(re.escape(base) + r'/(login|activate|api)(\.html)?(/|$)', path):
        return home
    return value


PAGES = {'/login': '/login.html', '/activate': '/activate.html'}
QUIET = re.compile(r'^/api/(notifications|health|scan/progress|quotation-board/packing-list/progress)$')   # asked by the page itself, not by a person


class Pictures:
    """Pictures made in the browser (a photo chosen, a drawing), kept for a short time so that a page can show them from an
    address of this app — the page policy takes no others. In memory, only for the person who sent them."""
    KINDS = {'image/png', 'image/jpeg', 'image/webp', 'image/gif', 'image/bmp', 'image/svg+xml', 'application/pdf'}
    ONE, ALL, SECONDS = 50 * 1024 * 1024, 160 * 1024 * 1024, 3600

    def __init__(self):
        self.items, self.lock = {}, threading.Lock()

    def put(self, owner, kind, data):
        now, pid = time.time(), secrets.token_urlsafe(18)
        with self.lock:
            for k in [k for k, v in self.items.items() if now - v[0] > self.SECONDS]:
                del self.items[k]
            total = sum(len(v[3]) for v in self.items.values()) + len(data)
            for k in list(self.items):                    # the oldest make room
                if total <= self.ALL:
                    break
                total -= len(self.items.pop(k)[3])
            self.items[pid] = (now, owner, kind, data)
        return pid

    def get(self, owner, pid):
        with self.lock:
            v = self.items.get(pid)
        return (v[2], v[3]) if v and v[1] == owner and time.time() - v[0] <= self.SECONDS else None


def make_handler(server, conf, login):
    access, base, app = server.access, conf['_base'], conf['_app']
    cookie, secret, idle = app + '_session', conf['SESSION_SECRET'].encode(), conf['_idle'] * 60
    access.SESSION_SECONDS = idle
    seen, seen_lock = {}, threading.Lock()
    number, shown = version(), Pictures()

    def sign(token):
        return token + '.' + hmac.new(secret, b'session:' + token.encode(), hashlib.sha256).hexdigest()[:40]

    def unsign(value):
        token, _, mark = str(value or '').rpartition('.')
        return token if token and hmac.compare_digest(sign(token), token + '.' + mark) else ''

    class VMHandler(server.Handler):
        server_version, sys_version = 'BoilerMech', ''

        # -- the request, as the program knows it (without /<app>, with its own cookie names)
        def parse_request(self):
            self._vm_id = secrets.token_hex(6)
            self._vm_t0 = time.time()
            self._vm_out = True              # until this request is known, addresses in answers are left alone
            if not server.SimpleHTTPRequestHandler.parse_request(self):
                return False
            fwd = (self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
            m = re.fullmatch(r'\[?([0-9A-Fa-f:.]+?)\]?(?::\d+)?', fwd) if fwd.count(':') < 2 or fwd.startswith('[') else re.fullmatch(r'([0-9A-Fa-f:]+)', fwd)
            self._vm_ip = m.group(1) if m else self.client_address[0]     # IIS writes 10.0.0.5:51234
            path, _, query = self.path.partition('?')
            if path == base:
                self.path = '/' + ('?' + query if query else '')
            elif path.startswith(base + '/'):
                path = path[len(base):]
                path = PAGES.get(path, path)
                self.path = path + ('?' + query if query else '')
            else:
                self.send_error(404, 'Not found')
                return False
            jar = [x.strip() for x in (self.headers.get('Cookie') or '').split(';')]
            keep = [x for x in jar if x and not x.startswith(('bm_session=', cookie + '='))]
            token = next((unsign(x.split('=', 1)[1]) for x in jar if x.startswith(cookie + '=')), '')
            if token:
                keep.append('bm_session=' + token)
            del self.headers['Cookie']
            if keep:
                self.headers['Cookie'] = '; '.join(keep)
            return True

        # -- the answer, as the browser must see it
        def send_header(self, key, value):
            low = key.lower()
            if low == 'location' and str(value).startswith('/') and not str(value).startswith(('//', base + '/')):
                value = str(value)
                if value.split('#')[0].split('?')[0] == '/login.html':
                    here = base + self.path if self.command == 'GET' else base + '/'
                    back = safe_return(here, base)
                    value = '/login' + ('?returnTo=' + urllib.parse.quote(back, safe='') if back != base + '/' else '')
                value = base + value
            elif low == 'set-cookie':
                value = str(value)
                if value.startswith('bm_session='):
                    token, _, rest = value[len('bm_session='):].partition(';')
                    rest = re.sub(r';?\s*Max-Age=(?!0\b)\d+', '', ';' + rest).strip('; ')      # ends with the browser, or when idle
                    value = cookie + '=' + (sign(token) if token else '') + '; ' + rest
                value = value.replace('Path=/;', 'Path=' + base + ';') if 'Path=/;' in value else re.sub(r'Path=/$', 'Path=' + base, value)
            elif low == 'x-frame-options' and str(value).upper() == 'SAMEORIGIN':
                pass
            return super().send_header(key, value)

        def _current_user(self):
            user = super()._current_user()
            if user and not getattr(self, '_vm_touched', False):
                self._vm_touched = True
                if not QUIET.match(self.path.split('?')[0]):
                    token = access.token_from_cookie(self.headers.get('Cookie', '')) or ''
                    key, now = hashlib.sha256(token.encode()).hexdigest(), time.time()
                    with seen_lock:
                        due = now - seen.get(key, 0) > 60
                        if due:
                            if len(seen) > 5000:
                                seen.clear()
                            seen[key] = now
                    if due:
                        try:
                            with access.open_db(server.DB) as c:
                                c.execute('UPDATE bm_sessions SET expires_at=? WHERE token_hash=? AND expires_at>?', (int(now) + idle, key, int(now)))
                        except Exception as exc:  # noqa: BLE001 — the page itself still works
                            print('Session not prolonged:', type(exc).__name__)
            return user

        def handle_one_request(self):
            self._vm_touched = False
            return super().handle_one_request()

        def _auth_api(self, method, url):
            if url == '/api/auth/status' and method == 'GET':
                return self.respond(200, {'setupRequired': conf['_mode'] == 'own' and access.needs_setup(server.DB),
                                          'mailConfigured': server.email_delivery.configured(), 'signupMail': server.email_delivery.configured(),
                                          'loginMode': conf['_mode'], 'idleMinutes': conf['_idle']})
            if url == '/api/auth/me' and method == 'GET':
                self._current_user()
            if login:
                done = login.route(self, method, url)
                if done:
                    return None
            return super()._auth_api(method, url)

        def do_POST(self):
            if self.path.split('?')[0] == '/api/vm/picture':
                return self._picture_in()
            return super().do_POST()

        def _picture_in(self):
            self.close_connection = True                 # what is refused is not read
            user = self._current_user()
            if not user:
                return self.respond(401, {'error': 'Please sign in'})
            if (self.headers.get('Sec-Fetch-Site') or 'same-origin').lower() != 'same-origin':
                return self.respond(403, {'error': 'Not from this app'})
            kind = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            size = self.headers.get('Content-Length') or ''
            if not size.isdigit() or not 0 < int(size) <= shown.ONE:
                return self.respond(413, {'error': 'This picture is too large to show'})
            if kind not in shown.KINDS:
                return self.respond(415, {'error': 'Not a picture'})
            data = self.rfile.read(int(size))
            self.close_connection = False
            return self.respond(200, {'id': shown.put(user['id'], kind, data)})

        def _picture_out(self, pid):
            user = self._current_user()
            got = shown.get(user['id'], pid) if user else None
            if not got:
                return self.respond(404, {'error': 'This picture is no longer kept'})
            self.send_response(200)
            self.send_header('Content-Type', got[0])
            self.send_header('Content-Length', str(len(got[1])))
            self.send_header('Cache-Control', 'private, max-age=3600')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(got[1])
            return None

        def do_GET(self):
            path = self.path.split('?')[0]
            if path == '/api/health':
                return self._health()
            m = re.fullmatch(r'/api/vm/picture/([A-Za-z0-9_-]{20,40})', path)
            if m:
                return self._picture_out(m.group(1))
            if login and path == '/api/auth/callback':
                return login.callback(self)
            if login and path in ('/register.html', '/forgot-password.html', '/accept-invite.html', '/sign-in-help.html'):
                self.send_response(302)
                self.send_header('Location', '/login.html')
                self.send_header('Content-Length', '0')
                return self.end_headers()
            if path == '/activate.html' or path in ('/vm_shell.js', '/vm_policy.js', '/vm_login.js', '/vm_activate.js') or re.fullmatch(r'/(page_(login|register|forgot-password|accept-invite|offline|activate)_\d+\.(js|css)|vmimg_[0-9a-f]{12}\.(svg|png|jpg|gif|webp))', path):
                return server.SimpleHTTPRequestHandler.do_GET(self)
            if path == '/sw.js':
                return self.respond(404, {'error': 'Not used on this server'})
            if not path.startswith('/api/') and '.' not in path.rsplit('/', 1)[-1] and path != '/' and not path.startswith('/driver/'):
                self.send_response(302)            # an address this app does not have: its first page
                self.send_header('Location', '/index.html')
                self.send_header('Content-Length', '0')
                return self.end_headers()
            return super().do_GET()

        def _health(self):
            ok = False
            try:
                with server.db.connect(server.DB, timeout=5) as c:
                    ok = c.execute('SELECT 1').fetchone()[0] == 1
            except Exception as exc:  # noqa: BLE001
                print('Health check: the database does not answer:', type(exc).__name__)
            return self.respond(200 if ok else 503, {'status': 'ok' if ok else 'error', 'version': number, 'db': 'ok' if ok else 'down'})

        def address_string(self):
            return getattr(self, '_vm_ip', self.client_address[0])

        def log_message(self, fmt, *args):
            pass

        def log_request(self, code='-', size='-'):
            path = re.sub(r'(/driver/)[A-Za-z0-9_-]{20,}', r'\1***', (getattr(self, 'path', '') or '').split('?')[0])
            if path == '/api/health' and str(code) in ('200', 'HTTPStatus.OK'):
                return
            out = sys.stdout
            if isinstance(out, JsonLines):
                out.entry({'reqId': getattr(self, '_vm_id', ''), 'method': self.command, 'path': path[:200], 'status': int(code) if str(code).isdigit() else str(code),
                           'ms': int((time.time() - getattr(self, '_vm_t0', time.time())) * 1000), 'msg': 'request'})

    return VMHandler


# ── the nightly copy of the database ─────────────────────────────────────────────────────────────────────────────────
def start(conf=None, serve=True):
    conf = conf or settings()
    import socket
    try:                                 # before anything is touched: a second copy would clear away the first one's files
        socket.create_connection(('127.0.0.1', conf['_port']), timeout=1).close()
        raise Stop('Port %d is already in use on this server: another program, or this one is running already' % conf['_port'])
    except OSError:
        pass
    data = Path(conf['DATA_DIR'])
    for sub in ('files', 'run', 'tmp'):
        (data / sub).mkdir(parents=True, exist_ok=True)
    os.environ.update(program_environment(conf))
    os.environ.update(TMP=str(data / 'tmp'), TEMP=str(data / 'tmp'), TMPDIR=str(data / 'tmp'))
    import tempfile
    tempfile.tempdir = str(data / 'tmp')
    for old in (data / 'tmp').iterdir():                # left over from a service that was stopped in the middle
        try:
            shutil.rmtree(old) if old.is_dir() else old.unlink()
        except OSError:
            pass
    run = working_copy(data)
    os.chdir(run)
    for p in (str(run / 'backend'), str(run)):
        if p not in sys.path:
            sys.path.insert(0, p)
    os.environ['PYTHONPATH'] = os.pathsep.join(p for p in sys.path if p)     # the page readers are processes of their own
    import server
    server.hash_asset_refs = lambda html, folder: html       # done when the release was built (vm/build_web.py)
    t0 = time.time()
    server.bm_startup(False, t0)
    login = None
    if conf['_mode'] == 'shared':
        sys.path.insert(0, str(HERE))
        import vm_login
        login = vm_login.Login(server, conf, safe_return)
    handler = make_handler(server, conf, login)
    httpd = server.ThreadingHTTPServer(('127.0.0.1', conf['_port']), handler)
    httpd.daemon_threads = True
    print('BoilerMech Logistics %s ready in %.1f s at %s on 127.0.0.1:%d (sign-in: %s, Claude: %s, e-mail: %s)' % (
        version(), time.time() - t0, conf['_base'] + '/', conf['_port'], conf['_mode'],
        'off' if os.environ.get('BM_AI_DISABLED') == '1' else 'through the AI gateway' if os.environ.get('BM_AI_GATEWAY_TOKEN') else 'with its own key',
        'relay' if os.environ.get('SMTP_HOST') else 'Power Automate' if os.environ.get('MAIL_MODE') == 'flow' else 'off'), flush=True)
    if serve:
        httpd.serve_forever()
    return httpd


if __name__ == '__main__':
    if '--plain-log' not in sys.argv:
        sys.stdout, sys.stderr = JsonLines(sys.stdout, 30), JsonLines(sys.stderr, 50)
    try:
        start()
    except Stop as exc:
        print(str(exc), file=sys.stderr, flush=True)
        os._exit(2)
