"""1C58 · BoilerMech Logistics on Vercel's Python runtime (Fluid compute) instead of a container.

Why: a container instance stays alive (and is billed: 2 GB × time) for 5 minutes after its last request, and takes
one request at a time — every click kept a 2 GB server running, a second click at the same moment started another.
A Python function is paused as soon as its last request is answered and takes several requests at once, so the
memory is billed only while a request is really being answered.

How: the same server (app/server.py) answers every request. Each request is handed to its request handler as if it
had come over a socket, and the handler's answer goes back to Vercel. The program folder is read-only on Vercel, so it
is copied once per new instance to /tmp (the server writes small files next to itself). Settings come from the
project's Environment Variables, exactly as for the container.

OCR: the Python runtime has no system packages, so Tesseract comes with the program (vercel_ocr/: the program, its
libraries and its own loader, English + orientation data). Scanned pages are read by Claude first; when Claude is not
used (the month's pages used, busy, error) Tesseract reads them here, as on the PC.
"""
import io
import os
import shutil
import sys
import threading
import time

from flask import Flask   # Vercel's Flask preset: the WSGI app below is its `app`

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_HERE, 'app')
_RUN = os.environ.get('BM_RUN_DIR') or '/tmp/bm_app'

for _k, _v in (('BM_HOSTED', '1'), ('BM_SERVERLESS', '1'), ('BM_TRUST_PROXY', '1'), ('BM_SECURE_COOKIES', '1'),
               ('BM_ACCOUNT_MAIL_SYNC', '1'), ('PYTHONUNBUFFERED', '1'), ('OMP_THREAD_LIMIT', '1')):
    os.environ.setdefault(_k, _v)

_STATE = {'server': None, 'error': None}
_LOCK = threading.Lock()


def _copy_program():
    """The program folder, writable (once per new instance; a few MB)."""
    if os.path.isfile(os.path.join(_RUN, 'server.py')):
        return
    part = _RUN + '.part%d' % os.getpid()
    shutil.rmtree(part, ignore_errors=True)
    shutil.copytree(_SRC, part, symlinks=True, ignore=shutil.ignore_patterns('tests', '.env*'))
    try:
        os.rename(part, _RUN)
    except OSError:          # another worker of this instance was quicker
        shutil.rmtree(part, ignore_errors=True)


def _ocr():
    """TESSERACT_CMD → the Tesseract that comes with the program (made executable in /tmp when the bundle lost the
    file modes)."""
    if os.environ.get('TESSERACT_CMD'):
        return
    src = os.path.join(_HERE, 'vercel_ocr')
    exe = os.path.join(src, 'tesseract')
    if not os.path.isfile(exe):
        return
    need = [exe, os.path.join(src, 'bin', 'tesseract'), os.path.join(src, 'lib', 'ld-linux-x86-64.so.2')]
    if not all(os.access(x, os.X_OK) for x in need):
        dst = '/tmp/bm_ocr'
        if not os.path.isfile(os.path.join(dst, 'tesseract')):
            part = dst + '.part%d' % os.getpid()
            shutil.rmtree(part, ignore_errors=True)
            shutil.copytree(src, part)
            try:
                os.rename(part, dst)
            except OSError:
                shutil.rmtree(part, ignore_errors=True)
        for x in ('tesseract', 'bin/tesseract', 'lib/ld-linux-x86-64.so.2'):
            try:
                os.chmod(os.path.join(dst, x), 0o755)
            except OSError:
                pass
        exe = os.path.join(dst, 'tesseract')
    os.environ['TESSERACT_CMD'] = exe


def _server():
    with _LOCK:
        if _STATE['server'] is not None:
            return _STATE['server']
        t0 = time.time()
        _copy_program()
        try:
            _ocr()
        except Exception as exc:  # noqa: BLE001 — Claude still reads scanned pages
            print('[Startup] Tesseract not available:', type(exc).__name__, flush=True)
        os.chdir(_RUN)
        for p in (os.path.join(_RUN, 'backend'), _RUN):
            if p not in sys.path:
                sys.path.insert(0, p)
        # page-reading workers are started as their own Python processes: they need the same module paths
        os.environ['PYTHONPATH'] = os.pathsep.join(p for p in sys.path if p)
        import pg_launcher
        pg_launcher.root = __import__('pathlib').Path(_RUN)
        pg_launcher.load_config()
        import server
        server.bm_startup(serverless=True, _t0=t0)
        print('[Startup] Ready in %.1f s (serverless).' % (time.time() - t0), flush=True)
        _STATE['server'] = server
        return server


class _Sock:
    """What the request handler reads from and writes to, in place of a network socket."""

    def __init__(self, data):
        self._in = io.BytesIO(data)
        self.out = io.BytesIO()

    def makefile(self, mode='rb', *args, **kwargs):
        return self._in if 'r' in mode else self.out

    def sendall(self, data):
        self.out.write(data)

    def settimeout(self, *a):
        pass

    def setsockopt(self, *a):
        pass

    def shutdown(self, *a):
        pass

    def close(self):
        pass


class _Server:
    def __init__(self, address):
        self.server_address = address
        self.server_name = 'vercel'
        self.server_port = 443


def _request_bytes(environ):
    method = environ.get('REQUEST_METHOD', 'GET')
    path = environ.get('RAW_URI') or environ.get('REQUEST_URI') or (
        (environ.get('SCRIPT_NAME', '') + environ.get('PATH_INFO', '')) or '/')
    if not (environ.get('RAW_URI') or environ.get('REQUEST_URI')) and environ.get('QUERY_STRING'):
        path += '?' + environ['QUERY_STRING']
    body = b''
    try:
        n = int(environ.get('CONTENT_LENGTH') or 0)
    except ValueError:
        n = 0
    if n > 0:
        body = environ['wsgi.input'].read(n)
    lines = ['%s %s HTTP/1.1' % (method, path)]
    for k, v in environ.items():
        if k.startswith('HTTP_') and k not in ('HTTP_CONTENT_LENGTH', 'HTTP_CONTENT_TYPE', 'HTTP_CONNECTION'):
            lines.append('%s: %s' % (k[5:].replace('_', '-').title(), v))
    if environ.get('CONTENT_TYPE'):
        lines.append('Content-Type: ' + environ['CONTENT_TYPE'])
    lines.append('Content-Length: %d' % len(body))
    lines.append('Connection: close')
    head = ('\r\n'.join(lines) + '\r\n\r\n').encode('latin-1', 'replace')
    return head + body


def _split_response(raw):
    """The handler's raw HTTP answer → (status line, [(header, value)], body)."""
    if not raw:
        return '502 Bad Gateway', [('Content-Type', 'text/plain')], b'No answer'
    head, _, body = raw.partition(b'\r\n\r\n')
    lines = head.decode('latin-1').split('\r\n')
    parts = lines[0].split(' ', 2)
    status = parts[1] + ' ' + (parts[2] if len(parts) > 2 else '')
    headers = []
    for line in lines[1:]:
        if ':' in line:
            k, v = line.split(':', 1)
            if k.strip().lower() in ('connection', 'transfer-encoding', 'keep-alive', 'server', 'date'):
                continue
            headers.append((k.strip(), v.strip()))
    return status.strip(), headers, body


def wsgi(environ, start_response):
    try:
        srv = _server()
    except BaseException as exc:   # noqa: BLE001 — show why the server could not start (no secrets in the message)
        msg = ('BoilerMech could not start: %s %s' % (type(exc).__name__, str(exc)[:300])).encode()
        start_response('503 Service Unavailable', [('Content-Type', 'text/plain; charset=utf-8'), ('Content-Length', str(len(msg)))])
        return [msg]
    sock = _Sock(_request_bytes(environ))
    client = (environ.get('REMOTE_ADDR') or '0.0.0.0', 0)
    try:
        srv.Handler(sock, client, _Server(('0.0.0.0', 443)))
    except Exception as exc:  # noqa: BLE001
        if not sock.out.getvalue():
            msg = ('Request failed: %s' % type(exc).__name__).encode()
            start_response('500 Internal Server Error', [('Content-Type', 'text/plain'), ('Content-Length', str(len(msg)))])
            return [msg]
    status, headers, body = _split_response(sock.out.getvalue())
    if environ.get('REQUEST_METHOD') == 'HEAD':
        body = b''
    if not any(k.lower() == 'content-length' for k, _ in headers):
        headers.append(('Content-Length', str(len(body))))
    start_response(status, headers)
    return [body]


app = Flask(__name__)
app.wsgi_app = wsgi
