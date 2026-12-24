#!/usr/bin/env python3
"""Is everything working? Run on the server (check-elogistic.ps1). Reads the .env, changes nothing, prints no secret."""
import argparse
import json
import os
import smtplib
import socket
import sys
import urllib.error
import urllib.request
from email.message import EmailMessage
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'backend')]
import engine  # noqa: E402

bad = 0


def line(ok, what, more=''):
    global bad
    mark = {True: 'OK     ', False: 'PROBLEM', None: 'OFF    '}[ok]
    bad += ok is False
    print(' ', mark, what, ('- ' + more) if more else '', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mail-to', default='')
    a = ap.parse_args()
    c = engine.settings()
    env = engine.program_environment(c)
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with local.open('http://127.0.0.1:%d%s/api/health' % (int(c['PORT']), c['_base']), timeout=15) as r:
            d = json.loads(r.read())
        line(d.get('status') == 'ok', 'The app', 'version %s, database %s' % (d.get('version'), d.get('db')))
    except Exception as exc:  # noqa: BLE001
        line(False, 'The app', 'does not answer (%s). Is the service elogistic-backend running?' % type(exc).__name__)
    try:
        os.environ.update({k: env[k] for k in ('BM_VM', 'BOILERMECH_DATABASE_URL')})
        sys.path.insert(0, str(HERE.parent / 'app' / 'backend'))
        import db_mssql
        with db_mssql.connect(env['BOILERMECH_DATABASE_URL']) as cx:
            n = cx.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=current_schema()").fetchone()[0]
            jobs = cx.execute('SELECT COUNT(*) FROM quotation_documents').fetchone()[0]
        line(True, 'The database', 'SQL Server, %d tables, %d jobs' % (n, jobs))
    except Exception as exc:  # noqa: BLE001
        line(False, 'The database', type(exc).__name__)
    files = Path(c['DATA_DIR']) / 'files'
    line(files.is_dir(), 'The stored files', '%d in %s' % (sum(1 for p in files.rglob('*') if p.is_file()), files))
    try:
        import subprocess
        exe = env.get('TESSERACT_CMD')
        out = subprocess.run([exe, '--list-langs'], capture_output=True, text=True, timeout=30, env={**os.environ, **{k: env[k] for k in ('TESSDATA_PREFIX',) if k in env}})
        line('eng' in out.stdout + out.stderr, 'Tesseract (reads scans without Claude)')
    except Exception as exc:  # noqa: BLE001
        line(False, 'Tesseract (reads scans without Claude)', type(exc).__name__)

    # Claude: one very small question
    if env.get('BM_AI_DISABLED') == '1':
        line(None, 'Claude', 'no key and no gateway in the .env; scans are read with Tesseract')
    else:
        import requests
        gate = env.get('BM_AI_GATEWAY_TOKEN')
        url = env.get('BM_AI_API_URL') or 'https://api.anthropic.com/v1/messages'
        head = {'authorization': 'Bearer ' + gate} if gate else {'x-api-key': env['ANTHROPIC_API_KEY']}
        s = requests.Session()
        s.trust_env = False
        if env.get('HTTPS_PROXY') and not gate:
            s.proxies = {'https': env['HTTPS_PROXY']}
        try:
            r = s.post(url, timeout=30, headers={**head, 'anthropic-version': '2023-06-01'},
                       json={'model': 'claude-haiku-5-5', 'max_tokens': 16, 'messages': [{'role': 'user', 'content': 'Say OK'}]})
            why = {401: 'the key was refused', 403: 'refused (the key, or a firewall or proxy on the way)', 404: 'the address or the model is wrong', 429: 'the allowance is used up for now'}.get(r.status_code, 'answer %d' % r.status_code)
            line(r.status_code == 200, 'Claude', 'answers' if r.status_code == 200 else why)
        except Exception as exc:  # noqa: BLE001
            line(False, 'Claude', 'cannot be reached (%s). The firewall of the server lets only allowed addresses out: IT must allow %s for this app, or the AI gateway is used.'
                 % (type(exc).__name__, url.split('/')[2]))

    # e-mail
    if env.get('MAIL_MODE') == 'smtp':
        host, port = env['SMTP_HOST'], int(env['SMTP_PORT'])
        try:
            with smtplib.SMTP(host, port, timeout=15) as srv:
                srv.ehlo()
                if a.mail_to:
                    m = EmailMessage()
                    m['Subject'], m['From'], m['To'] = 'BoilerMech Logistics: e-mail from the new server works', env['SMTP_FROM'], a.mail_to
                    m.set_content('This is the test of check-elogistic.ps1. Nothing to do.')
                    srv.send_message(m)
            line(True, 'E-mail', 'the relay %s:%d answers' % (host, port) + (', test sent to ' + a.mail_to if a.mail_to else ' (send a test with -MailTo <address>)'))
        except Exception as exc:  # noqa: BLE001
            line(False, 'E-mail', 'the relay %s:%d: %s' % (host, port, str(exc)[:160] if isinstance(exc, smtplib.SMTPException) else type(exc).__name__))
    elif env.get('MAIL_MODE') == 'flow':
        host = env['PA_FLOW_URL'].split('/')[2]
        try:
            socket.create_connection((host.split(':')[0], 443), timeout=10).close()
            line(True, 'E-mail', 'Power Automate can be reached')
        except OSError:
            line(False, 'E-mail', 'Power Automate cannot be reached from this server: use the mail relay (SMTP_HOST)')
    else:
        line(None, 'E-mail', 'no mail relay in the .env (SMTP_HOST); nothing is sent')

    if c['_mode'] == 'shared':
        req = urllib.request.Request(str(c.get('AUTH_SERVICE_URL') or 'http://127.0.0.1:3090').rstrip('/') + '/internal/users', headers={'Authorization': 'Bearer ' + c['AUTH_SERVICE_TOKEN']})
        try:
            with local.open(req, timeout=10) as r:
                line(r.status == 200, 'Login service')
        except urllib.error.HTTPError as exc:
            line(False, 'Login service', 'the service token was refused' if exc.code == 401 else 'answer %d' % exc.code)
        except OSError as exc:
            line(False, 'Login service', type(exc).__name__)
    else:
        line(True, 'Sign-in', 'with the BoilerMech e-mail and password (LOGIN_MODE=own)')
    print('\n' + ('Everything that is switched on works.' if not bad else '%d problem(s) above.' % bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
