#!/usr/bin/env python3
"""Only for testing on a developer's PC, never in a release: the login service (VM-REQUIREMENTS.md 6 and 7), a mail relay and
an AI endpoint, each answering as the documents say. python mock_server.py [login port 3090] [relay port 2525] [AI port 3100]"""
import json
import secrets
import socketserver
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN, APP, ORIGIN = 'mock-service-token', 'elogistic', 'https://autopro.boilermech.com'
PEOPLE = {
    '11': {'username': 'alex', 'name': 'Alex Example', 'email': 'alex@boilermech.com', 'status': 'ACTIVE', 'pw': 'Company-login-2026'},
    '12': {'username': 'newcomer', 'name': 'New Comer', 'email': 'new@example.com', 'status': 'ACTIVE', 'pw': 'Company-login-2026'},
    '13': {'username': 'other', 'name': 'Other App', 'email': 'other@example.com', 'status': 'ACTIVE', 'pw': 'Company-login-2026', 'noapp': True},
}
CODES, LINKS, MAILS, CALLS = {}, {}, [], []


class Login(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, status, d=None):
        b = json.dumps(d if d is not None else {}).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def body(self):
        try:
            return json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        except ValueError:
            return {}

    def handle_any(self):
        m, p = self.command, self.path
        d = self.body() if m == 'POST' else {}
        if p == '/_state':
            return self.out(200, {'mails': MAILS, 'calls': CALLS[-40:], 'links': LINKS})
        if p == '/auth/api/app/%s/login' % APP and m == 'POST':
            if self.headers.get('Origin') != ORIGIN:
                return self.out(403)
            u = str(d.get('username') or '').strip().lower()
            if u in ('locked', 'slow', 'down', 'broken'):
                return self.out(200, {'result': 'LOCKED'}) if u == 'locked' else self.out({'slow': 429, 'down': 503, 'broken': 404}[u])
            for i, x in PEOPLE.items():
                if x['username'] == u and x['status'] == 'ACTIVE' and x.get('pw') == d.get('password'):
                    if x.get('noapp'):
                        return self.out(200, {'result': 'NO_ACCESS'})
                    c = secrets.token_urlsafe(32)
                    CODES[c] = (i, time.time())
                    return self.out(200, {'result': 'OK', 'next': '/%s/api/auth/callback?code=%s&returnTo=%s' % (APP, c, urllib.parse.quote(str(d.get('returnTo') or '/%s/' % APP), safe=''))})
            return self.out(200, {'result': 'WRONG_CREDENTIALS'})
        if p == '/auth/api/app/%s/activate' % APP and m == 'POST':
            i = LINKS.get(d.get('token'))
            if not i:
                return self.out(200, {'result': 'INVALID_LINK'})
            if len(str(d.get('password'))) < 12 or 'password' in str(d.get('password')).lower():
                return self.out(200, {'result': 'WEAK_PASSWORD'})
            del LINKS[d['token']]
            PEOPLE[i].update(pw=d['password'], status='ACTIVE')
            return self.out(200, {'result': 'OK'})
        if p.startswith('/internal/'):
            CALLS.append(m + ' ' + p)
            if self.headers.get('Authorization') != 'Bearer ' + TOKEN:
                return self.out(401)
            if p == '/internal/exchange':
                i, t = CODES.pop(d.get('code'), (None, 0))
                return self.out(200, {'id': i, 'name': PEOPLE[i]['name']}) if i and time.time() - t < 60 and d.get('app') == APP else self.out(400)
            if p == '/internal/users' and m == 'GET':
                return self.out(200, [dict({k: x[k] for k in ('username', 'name', 'email', 'status')}, id=i) for i, x in PEOPLE.items() if not x.get('noapp')])
            if p == '/internal/users' and m == 'POST':
                for i, x in PEOPLE.items():
                    if x['email'].lower() == str(d.get('email')).lower():
                        was = x.pop('noapp', None)
                        return self.out(200, {'id': i, 'outcome': 'ACCESS_ADDED' if was else 'ALREADY_HAS_ACCESS'})
                i, link = str(max(map(int, PEOPLE)) + 1), secrets.token_urlsafe(32)
                PEOPLE[i] = {'username': d['username'], 'name': d['name'], 'email': d['email'], 'status': 'INVITED'}
                LINKS[link] = i
                return self.out(200, {'id': i, 'outcome': 'INVITED'})
            i = p.split('/')[3]
            if p.endswith('/invite') and PEOPLE.get(i, {}).get('status') == 'INVITED':
                for k in [k for k, v in LINKS.items() if v == i]:
                    del LINKS[k]
                LINKS[secrets.token_urlsafe(32)] = i
                return self.out(200)
            if p.endswith('/access') and m == 'DELETE' and i in PEOPLE:
                PEOPLE[i]['noapp'] = True
                return self.out(200)
        return self.out(404)
    do_GET = do_POST = do_DELETE = handle_any


class AI(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        CALLS.append('AI %s %s auth=%s key=%s' % (self.path, d.get('model'), bool(self.headers.get('Authorization')), bool(self.headers.get('x-api-key'))))
        b = json.dumps({'id': 'x', 'type': 'message', 'role': 'assistant', 'model': d.get('model'), 'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': 'OK'}], 'usage': {'input_tokens': 1, 'output_tokens': 1}}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)


class Relay(socketserver.StreamRequestHandler):
    def handle(self):
        say = lambda s: (self.wfile.write((s + '\r\n').encode()), self.wfile.flush())
        say('220 mock relay')
        to, data = [], None
        for raw in self.rfile:
            line = raw.decode('utf-8', 'replace').rstrip('\r\n')
            if data is not None:
                if line == '.':
                    MAILS.append({'to': to, 'text': '\n'.join(data)[:4000]})
                    to, data = [], None
                    say('250 queued')
                else:
                    data.append(line)
                continue
            w = line[:4].upper()
            if w == 'RCPT':
                to.append(line.split(':', 1)[1].strip(' <>'))
            if w == 'DATA':
                data = []
                say('354 go')
            elif w == 'QUIT':
                say('221 bye')
                return
            else:
                say('250 ok')


if __name__ == '__main__':
    ports = [int(x) for x in sys.argv[1:]] or [3090, 2525, 3100]
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    for s in (ThreadingHTTPServer(('127.0.0.1', ports[0]), Login), socketserver.ThreadingTCPServer(('127.0.0.1', ports[1]), Relay), ThreadingHTTPServer(('127.0.0.1', ports[2]), AI)):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print('mock login service, relay and AI on', ports, flush=True)
    threading.Event().wait()
