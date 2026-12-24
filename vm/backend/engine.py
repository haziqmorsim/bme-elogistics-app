#!/usr/bin/env python3
"""The Python program of BoilerMech Logistics on the company's own Windows server (AutoPro VM).

The same program as on Vercel (app/server.py). The backend of this app is Express (server.js): it checks the settings, the
sign-in and the session, answers /<app>/api/health, writes the request log, and passes a request on to this program, which
does the work it always did (jobs, invoices, reading PDFs and scans). server.js starts and stops this file; it listens on
127.0.0.1 on a port chosen at each start and answers only requests that carry the key made at that start.

The program folder is read-only for the service account, and a deploy replaces it. The program writes some files next to
itself, so it runs from a copy in DATA_DIR (made once per version). Everything worth keeping is in SQL Server and in
DATA_DIR\\files."""
import hashlib
import hmac
import http.server
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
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
    """The settings the program needs (server.js has checked them; the scripts in move/ read the .env themselves)."""
    e = dict(read_env(HERE / '.env'))
    e.update({k: v for k, v in os.environ.items() if k in e or k.startswith(('DB_', 'SESSION_', 'AUTH_', 'AI_GATEWAY', 'BASE_PATH', 'PUBLIC_ORIGIN', 'DATA_DIR', 'LOGIN_MODE', 'SMTP_'))})
    e.update(env or {})
    get = lambda k, d='': str(e.get(k) or d).strip()          # noqa: E731
    missing = [k for k in ('BASE_PATH', 'DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DATA_DIR') if not get(k) or get(k).startswith('<')]
    if missing:
        raise Stop('The .env file is not complete: ' + ', '.join(missing))
    base = '/' + get('BASE_PATH').strip('/')
    if not re.fullmatch(r'/[a-z0-9-]{1,40}', base):
        raise Stop('BASE_PATH must be one short name, for example /elogistic')
    if get('DB_SERVER', '127.0.0.1') not in ('127.0.0.1', 'localhost'):
        raise Stop('DB_SERVER must be 127.0.0.1')
    try:
        idle = max(5, min(24 * 60, int(get('SESSION_IDLE_MINUTES', '30'))))
    except ValueError:
        raise Stop('SESSION_IDLE_MINUTES must be a number') from None
    e.update(_base=base, _app=base[1:], _idle=idle, _mode=get('LOGIN_MODE', 'shared'), _origin=get('PUBLIC_ORIGIN', 'https://autopro.boilermech.com').rstrip('/'),
             _port=int(os.environ.get('ENGINE_PORT') or 0), _key=os.environ.get('ENGINE_KEY', ''))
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
        'BM_TRUST_PROXY': '1', 'BM_SECURE_COOKIES': '1' if c['_origin'].startswith('https:') else '0',
        'BOILERMECH_DATABASE_URL': 'mssql://%s:%s@127.0.0.1:%s/%s' % (q(get('DB_USER')), q(get('DB_PASSWORD')), get('DB_PORT', '1433'), q(get('DB_NAME'))),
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


# ── requests ─────────────────────────────────────────────────────────────────────────────────────────────────────────
# read before anybody is signed in: the sign-in page and what it is made of
BEFORE = re.compile(r'/(activate\.html|vm_(shell|policy|login|activate)\.js|page_(login|register|forgot-password|accept-invite|offline|activate)_\d+\.(js|css)|'
                    r'vmimg_[0-9a-f]{12}\.(svg|png|jpg|gif|webp))')
NOT_WITH_SHARED = ('/register.html', '/forgot-password.html', '/accept-invite.html', '/sign-in-help.html')


def make_handler(server, conf, login):
    access, key = server.access, conf['_key']
    access.SESSION_SECONDS = conf['_idle'] * 60

    class Handler(server.Handler):
        server_version, sys_version = 'BoilerMech', ''

        def parse_request(self):
            if not server.SimpleHTTPRequestHandler.parse_request(self):
                return False
            if not key or not hmac.compare_digest(self.headers.get('X-Engine-Key') or '', key):
                self.close_connection = True
                self.send_error(403, 'Only for the backend of this app')
                return False
            return True

        def _auth_api(self, method, url):
            if url == '/api/auth/status' and method == 'GET':
                return self.respond(200, {'setupRequired': conf['_mode'] == 'own' and access.needs_setup(server.DB),
                                          'mailConfigured': server.email_delivery.configured(), 'signupMail': server.email_delivery.configured(),
                                          'loginMode': conf['_mode'], 'idleMinutes': conf['_idle']})
            if login and login.route(self, method, url):
                return None
            return super()._auth_api(method, url)

        def do_POST(self):
            if self.path == '/engine/session' and login:         # asked by server.js after the login service said who it is
                try:
                    who = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length') or 0), 10000)))
                    token = login.sign_in(str(who['id'])[:100], str(who.get('name') or '')[:100])
                except Exception as exc:  # noqa: BLE001
                    return self.respond(409, {'error': str(exc)[:200] if type(exc).__name__ == 'ServiceError' else type(exc).__name__})
                return self.respond(200, {'token': token})
            return super().do_POST()

        def _elsewhere(self, to):
            self.send_response(302)
            self.send_header('Location', to)
            self.send_header('Content-Length', '0')
            return self.end_headers()

        def do_GET(self):
            path = self.path.split('?')[0]
            if login and path in NOT_WITH_SHARED:
                return self._elsewhere('/login.html')
            if BEFORE.fullmatch(path):
                return server.SimpleHTTPRequestHandler.do_GET(self)
            if path == '/sw.js':
                return self.respond(404, {'error': 'Not used on this server'})
            if not path.startswith('/api/') and '.' not in path.rsplit('/', 1)[-1] and path != '/' and not path.startswith('/driver/'):
                return self._elsewhere('/index.html')         # an address this app does not have: its first page
            return super().do_GET()

        def address_string(self):
            return (self.headers.get('X-Forwarded-For') if getattr(self, 'headers', None) else '') or self.client_address[0]

        def log_message(self, fmt, *args):
            pass

        def log_request(self, code='-', size='-'):
            pass                                             # server.js writes the request log

    return Handler


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):       # a page that was closed half-way is nothing to note
            super().handle_error(request, client_address)


def stop_with_the_backend():
    """server.js holds the other end of stdin: when it ends, in whatever way, this program ends too."""
    def wait():
        try:
            while sys.stdin.buffer.read(1024):
                pass
        except (OSError, ValueError, AttributeError):
            pass
        os._exit(0)
    threading.Thread(target=wait, daemon=True, name='backend-gone').start()


# ── start ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def start(conf=None, serve=True):
    conf = conf or settings()
    if not conf['_key'] or not conf['_port']:
        raise Stop('This program is started by server.js, not by hand')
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
        login = vm_login.Login(server, conf)
    handler = make_handler(server, conf, login)
    httpd = Server(('127.0.0.1', conf['_port']), handler)
    httpd.daemon_threads = True
    print('BoilerMech Logistics %s ready in %.1f s (sign-in: %s, Claude: %s, e-mail: %s)' % (
        version(), time.time() - t0, conf['_mode'],
        'off' if os.environ.get('BM_AI_DISABLED') == '1' else 'through the AI gateway' if os.environ.get('BM_AI_GATEWAY_TOKEN') else 'with its own key',
        'relay' if os.environ.get('SMTP_HOST') else 'Power Automate' if os.environ.get('MAIL_MODE') == 'flow' else 'off'), flush=True)
    if serve:
        print('ENGINE READY', flush=True)
        httpd.serve_forever()
    return httpd


if __name__ == '__main__':
    try:
        stop_with_the_backend()
        start()
    except Stop as exc:
        print(str(exc), file=sys.stderr, flush=True)
        os._exit(2)
    except BaseException:  # noqa: BLE001 — written down, then away at once: server.js starts it again
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)
