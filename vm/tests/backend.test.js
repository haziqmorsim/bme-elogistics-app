'use strict';
// node --test vm/tests/backend.test.js     The Express backend without a database: settings, addresses, cookies, who may ask what.
const test = require('node:test');
const assert = require('node:assert');
const http = require('node:http');
const path = require('node:path');
const B = path.join(__dirname, '..', 'backend');
const { readConfig } = require(B + '/src/config');
const { safeReturnTo } = require(B + '/src/safeReturnTo');
const { createSessions } = require(B + '/src/sessions');
const { createApp, clientAddress } = require(B + '/src/app');

const good = { PORT: '3010', BASE_PATH: '/elogistic', DB_NAME: 'elogistic_db', DB_USER: 'elogistic_user', DB_PASSWORD: 'p@ss w:o#rd', SESSION_SECRET: 'x'.repeat(48), LOGIN_MODE: 'own', DATA_DIR: '/tmp/none', AUTH_SERVICE_TOKEN: '<TOKEN>' };
const quiet = require(B + '/node_modules/pino')({ level: 'silent' });

test('settings', () => {
  const c = readConfig(good);
  assert.deepStrictEqual([c.app, c.cookie, c.PORT, c.DB_PORT, c.idleSeconds, c.AUTH_SERVICE_TOKEN], ['elogistic', 'elogistic_session', 3010, 1433, 1800, undefined]);
  for (const [name, change] of Object.entries({
    'no secret': { SESSION_SECRET: '' }, 'short secret': { SESSION_SECRET: 'short' }, 'placeholder left in': { DB_PASSWORD: '<X>' }, 'open to the network': { HOST: '0.0.0.0' }, 'database elsewhere': { DB_SERVER: '10.0.0.9' },
    'shared without token': { LOGIN_MODE: 'shared' }, 'path with a slash': { BASE_PATH: '/a/b' }, 'port in words': { PORT: 'x' }, 'no port': { PORT: undefined }, 'login service elsewhere': { AUTH_SERVICE_URL: 'http://10.0.0.9:3090' },
  })) assert.throws(() => readConfig({ ...good, ...change }), (e) => !e.message.includes(good.DB_PASSWORD) && !e.message.includes('x'.repeat(40)) && /not complete/.test(e.message), name);
});

test('the page after signing in stays inside the app', () => {
  const b = '/elogistic';
  for (const v of ['/elogistic/profile.html', '/elogistic/index.html#open=quote:1', '/elogistic/a?b=%2F']) assert.strictEqual(safeReturnTo(v, b), v);
  for (const v of ['https://example.com', '//example.com', '/elogistic/../auth', '/elogistic/%2e%2e/auth', '/elogistic\\evil', '/elogistic/login', '/elogistic/login.html', '/elogistic/api/x', '/other/', '/elogisticx/', '/elogistic//example.com', '/elogistic/a\r\nb', '/elogistic/%', null, undefined, ['/elogistic/']]) assert.strictEqual(safeReturnTo(v, b), '/elogistic/', String(v));
});

test('the address of a person, with or without the port IIS adds', () => {
  for (const [v, want] of [['10.0.0.5:51234', '10.0.0.5'], ['10.0.0.5', '10.0.0.5'], ['::ffff:10.0.0.5', '10.0.0.5'], ['[fe80::1]:443', 'fe80::1'], ['fe80::1', 'fe80::1']]) assert.strictEqual(clientAddress({ ip: v, socket: {} }), want);
});

const config = readConfig(good);
const rows = new Map();
const touched = [];
const db = { ok: async () => true, session: async (h, now) => (rows.has(h) && rows.get(h).until > now ? { userId: rows.get(h).user, expiresAt: rows.get(h).until } : null), prolong: async (h) => touched.push(h) };
const sessions = createSessions(config, db);
const hash = (t) => require('node:crypto').createHash('sha256').update(t).digest('hex');

test('the cookie', async () => {
  const c = sessions.cookieFor('T'.repeat(40));
  assert.match(c, /^elogistic_session=T{40}\.[0-9a-f]{40}; HttpOnly; Path=\/elogistic; SameSite=Strict; Secure$/);
  const value = c.split(';')[0];
  assert.deepStrictEqual(sessions.read(value + '; bm_drv=1; bm_session=forged'), { token: 'T'.repeat(40), others: ['bm_drv=1'] });
  assert.strictEqual(sessions.read(value.slice(0, -1) + (value.endsWith('0') ? '1' : '0')).token, '');
  assert.strictEqual(sessions.read('elogistic_session=abc').token, '');
  assert.match(sessions.translate('bm_session=; HttpOnly; Path=/; Max-Age=0'), /^elogistic_session=; Max-Age=0; HttpOnly; Path=\/elogistic/);
  assert.match(sessions.translate('bm_session=abc; HttpOnly; Path=/; Max-Age=28800'), /^elogistic_session=abc\.[0-9a-f]{40}; HttpOnly; Path=\/elogistic; SameSite=Strict; Secure$/);
  assert.strictEqual(sessions.translate('bm_drv=k; Path=/; Secure'), 'bm_drv=k; Path=/elogistic; Secure');
  rows.set(hash('a'), { user: '7', until: Date.now() / 1000 + 100 });
  assert.strictEqual(await sessions.who('b', '/api/state'), null);
  await sessions.who('a', '/api/notifications');
  assert.strictEqual(touched.length, 0, 'what a page asks by itself does not keep a person signed in');
  await sessions.who('a', '/api/state');
  await sessions.who('a', '/api/state');
  assert.strictEqual(touched.length, 1);
});

test('requests', async (t) => {
  const passed = [];
  let ready = true;
  const engine = {
    get ready() { return ready; },
    pass(req, res, { url, headers, answer }) {
      passed.push({ url, headers });
      const h = answer(url.startsWith('/to-login') ? { location: '/login.html' } : url === '/go' ? { location: '/index.html', 'set-cookie': ['bm_session=n; Path=/'] } : {}, 200);
      res.writeHead(h.location ? 302 : 200, h).end('ok');
    },
    ask: async (name, who) => { if (who.id === 'none') throw new Error('x'); return { token: 'S'.repeat(64) }; },
  };
  const login = { exchange: async (code) => { if (!code.startsWith('good')) throw new Error('the code is wrong'); return { id: '42', name: 'Alex' }; } };
  const start = (c) => new Promise((ok) => { const s = createApp({ config: c, log: quiet, db, sessions, login, engine }).listen(0, '127.0.0.1', () => ok(s)); });
  const s = await start(readConfig({ ...good, LOGIN_MODE: 'shared', AUTH_SERVICE_TOKEN: 'tok' }));
  t.after(() => s.close());
  const get = (p, o = {}) => fetch('http://127.0.0.1:' + s.address().port + p, { redirect: 'manual', ...o });
  const cookie = sessions.cookieFor('a').split(';')[0];

  let r = await get('/elogistic/api/health');
  assert.deepStrictEqual([r.status, Object.keys(await r.json()).join()], [200, 'status,version,db']);
  ready = false;
  assert.strictEqual((await get('/elogistic/api/health')).status, 503);
  ready = true;
  assert.strictEqual((await get('/other/')).status, 404);
  assert.strictEqual((await get('/elogisticx')).status, 404);
  r = await get('/elogistic/api/state');
  assert.deepStrictEqual([r.status, passed.length], [401, 0], 'nobody signed in: the program is not even asked');
  assert.strictEqual((await get('/elogistic/api/state', { headers: { cookie } })).status, 200);
  assert.deepStrictEqual([passed[0].url, passed[0].headers.cookie], ['/api/state', 'bm_session=a']);
  assert.strictEqual((await get('/elogistic/api/state', { headers: { cookie: 'bm_session=a' } })).status, 401, 'an unsigned cookie');
  r = await get('/elogistic/to-login?x=1');
  assert.strictEqual(r.headers.get('location'), '/elogistic/login?returnTo=%2Felogistic%2Fto-login%3Fx%3D1');
  r = await get('/elogistic/go');
  assert.strictEqual(r.headers.get('location'), '/elogistic/index.html');
  assert.match(r.headers.get('set-cookie'), /^elogistic_session=n\./);
  await get('/elogistic/login');
  assert.strictEqual(passed.at(-1).url, '/login.html');

  r = await get('/elogistic/api/auth/callback?code=good-code-0123456789&returnTo=' + encodeURIComponent('/elogistic/profile.html'));
  assert.deepStrictEqual([r.status, r.headers.get('location'), r.headers.get('cache-control')], [302, '/elogistic/profile.html', 'no-store']);
  assert.match(r.headers.get('set-cookie'), /^elogistic_session=S{64}\./);
  r = await get('/elogistic/api/auth/callback?code=good-code-0123456789&returnTo=https://example.com');
  assert.strictEqual(r.headers.get('location'), '/elogistic/');
  for (const q of ['code=wrong-code-0123456789', 'code=x', '', 'code=good-code-0123456789&code=2']) {
    r = await get('/elogistic/api/auth/callback?' + q);
    assert.deepStrictEqual([r.headers.get('location'), r.headers.get('set-cookie')], ['/elogistic/login?failed=1', null]);
  }

  const post = (o) => get('/elogistic/api/vm/picture', { method: 'POST', body: Buffer.from('png'), ...o, headers: { cookie, 'content-type': 'image/png', ...(o || {}).headers } });
  r = await post();
  const { id } = await r.json();
  r = await get('/elogistic/api/vm/picture/' + id, { headers: { cookie } });
  assert.deepStrictEqual([r.headers.get('content-type'), await r.text()], ['image/png', 'png']);
  rows.set(hash('c'), { user: '8', until: Date.now() / 1000 + 100 });
  assert.strictEqual((await get('/elogistic/api/vm/picture/' + id, { headers: { cookie: sessions.cookieFor('c').split(';')[0] } })).status, 404, 'only for who sent it');
  assert.strictEqual((await post({ headers: { 'content-type': 'text/html' } })).status, 415);
  assert.strictEqual((await post({ headers: { origin: 'https://example.com' } })).status, 403);

  let last;
  for (let i = 0; i < 70; i++) last = await get('/elogistic/api/auth/callback?code=x');
  assert.strictEqual(last.status, 429, 'too many tries');
});

test('the program: only with the key, started again, stopped', async (t) => {
  const { createEngine } = require(B + '/src/engine');
  const fs = require('node:fs'), os = require('node:os');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'eng-'));
  fs.writeFileSync(dir + '/engine.py', `
import os,sys,threading,http.server
def gone():
    sys.stdin.buffer.read();os._exit(0)
threading.Thread(target=gone,daemon=True).start()
class H(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a):pass
    def do_POST(self):
        n=int(self.headers['Content-Length']);b=self.rfile.read(n)
        if self.path=='/die':os._exit(3)
        o=(str(self.headers['X-Engine-Key']==os.environ['ENGINE_KEY'])+' '+self.headers.get('X-Forwarded-For','')+' '+str(len(b))).encode()
        self.send_response(200);self.send_header('Content-Length',str(len(o)));self.end_headers();self.wfile.write(o)
s=http.server.ThreadingHTTPServer(('127.0.0.1',int(os.environ['ENGINE_PORT'])),H);print('ENGINE READY',flush=True);s.serve_forever()`);
  const engine = createEngine(config, quiet, { root: dir, python: process.env.PYTHON || 'python3' });
  const until = async (f) => { for (let i = 0; i < 100 && !f(); i++) await new Promise((r) => { setTimeout(r, 100); }); assert.ok(f()); };
  const front = http.createServer((req, res) => { res.status = (c) => { res.statusCode = c; return res; }; res.set = () => res; res.json = (d) => res.end(JSON.stringify(d)); engine.pass(req, res, { url: req.url, headers: { 'x-forwarded-for': '10.0.0.5' } }); });
  await new Promise((r) => { front.listen(0, '127.0.0.1', r); });
  t.after(() => front.close());
  const ask = (p, body) => fetch('http://127.0.0.1:' + front.address().port + p, { method: 'POST', body, headers: { 'x-engine-key': 'forged', 'x-forwarded-for': '1.2.3.4' } });
  assert.strictEqual((await ask('/x', 'early')).status, 503);
  await engine.start();
  await until(() => engine.ready);
  assert.strictEqual(await (await ask('/x', Buffer.alloc(3_000_000))).text(), 'True 10.0.0.5 3000000');
  const pid = engine.pid;
  assert.strictEqual((await ask('/die', 'x')).status, 503);
  await until(() => engine.ready && engine.pid !== pid);
  assert.strictEqual(await (await ask('/x', 'again')).text(), 'True 10.0.0.5 5');
  await engine.stop();
  assert.strictEqual(engine.ready, false);
});
