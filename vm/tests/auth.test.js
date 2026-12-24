'use strict';
// The login service against a real, empty SQL Server database (never the live one):
//   AUTH_TEST_DB="server=127.0.0.1;port=1433;db=auth_db;user=auth_user;password=..." node --test vm/tests/auth.test.js
// Without AUTH_TEST_DB only the parts that need no database are tested. Synthetic people only.
const test = require('node:test');
const assert = require('node:assert');
const crypto = require('node:crypto');
const path = require('node:path');
const B = path.join(__dirname, '..', 'auth');
const P = require(B + '/src/passwords');
const { readConfig } = require(B + '/src/config');
const { createApp, clientAddress, returnPath } = require(B + '/src/app');
const { createMail } = require(B + '/src/mail');
const quiet = require(B + '/node_modules/pino')({ level: 'silent' });
const ORIGIN = 'https://autopro.boilermech.com', ADMIN = 'Lorry-Harbour-77-Quay';

test('passwords', async () => {
  const h = await P.hash('Lorry harbour 77');
  assert.match(h, /^\$argon2id\$v=19\$m=19456,t=2,p=1\$/);
  assert.deepStrictEqual([await P.check('Lorry harbour 77', h), await P.check('lorry harbour 77', h), await P.check('x', null)], [{ ok: true, renew: false }, { ok: false, renew: false }, { ok: false, renew: false }]);
  const salt = crypto.randomBytes(16).toString('hex'), old = crypto.pbkdf2Sync('Old-pass-1', Buffer.from(salt, 'hex'), 350000, 32, 'sha256').toString('hex');
  const w = await P.wrapLegacy(`pbkdf2$${salt}$${old}`);
  assert.ok(w.startsWith(`legacy$${salt}$$argon2id$`) && !w.includes(old), 'the old value itself is not kept');
  assert.deepStrictEqual([await P.check('Old-pass-1', w), (await P.check('Old-pass-2', w)).ok, await P.wrapLegacy(w)], [{ ok: true, renew: true }, false, null]);
  assert.strictEqual((await P.check(old, w)).ok, false);
  for (const p of ['short', 'password1234', 'Password-1234!', 'aaaaaaaaaaaaaa', 'qwertyuiop12', '123456789012', 'Boilermech2026', 'abababababab', 'alexexample1']) assert.ok(P.weak(p, ['alex', 'example']), p);
  for (const p of ['Lorry harbour 77', 'korek-bintang-47', 'x7#Kp2!vQm9z']) assert.ok(!P.weak(p, ['alex']), p);
});
test('addresses', () => {
  assert.strictEqual(clientAddress({ ip: '10.0.0.5:51234', socket: {} }), '10.0.0.5');
  assert.strictEqual(returnPath('/app1/orders/42?x=1#y', 'app1'), '/app1/orders/42?x=1#y');
  for (const v of ['https://example.com', '//example.com', '/app2/', '/app1/../x', '/app1/%2e%2e/x', '/app1//e.com', '/app1\\x', undefined]) assert.strictEqual(returnPath(v, 'app1'), '/app1/', String(v));
});
test('the words of an invitation', () => {
  const m = createMail({ SMTP_FROM: 'a@b.c' }, quiet).words('invite', { name: '<b>Mei</b>', title: 'Orders', by: 'Alex', url: 'https://x/app1/activate#token=abc', hours: 72 });
  assert.ok(m.text.includes('Alex has invited you to use Orders') && m.html.includes('&#60;b&#62;Mei') && m.text.includes('72 hours'));
});

const DB = process.env.AUTH_TEST_DB;
test('the whole service', { skip: !DB }, async (t) => {
  const d = Object.fromEntries(DB.split(';').map((x) => [x.slice(0, x.indexOf('=')), x.slice(x.indexOf('=') + 1)]));
  const config = readConfig({ DB_PORT: d.port, DB_NAME: d.db, DB_USER: d.user, DB_PASSWORD: d.password, ADMIN_PASSWORD_HASH: await P.hash(ADMIN), PORT: '39090' });
  const { createDb } = require(B + '/src/db');
  const { createAccounts } = require(B + '/src/accounts');
  const db = createDb(config, quiet), box = [];
  let relay = true;
  const accounts = createAccounts({ db, log: quiet, config, mail: { ready: true, send: async (kind, m) => { box.push({ kind, ...m }); return relay; } } });
  for (const x of ['audit_log', 'login_attempts', 'accounts', 'apps']) await db.all('DELETE FROM ' + x);
  const server = createApp({ config, log: quiet, accounts }).listen(config.PORT, '127.0.0.1');
  t.after(async () => { server.close(); server.closeAllConnections(); await db.close(); });
  const at = 'http://127.0.0.1:39090';
  const ask = async (m, p, b, h = {}) => { const r = await fetch(at + p, { method: m, redirect: 'manual', headers: { ...(b === undefined ? {} : { 'Content-Type': 'application/json' }), ...h }, body: b === undefined ? undefined : typeof b === 'string' ? b : JSON.stringify(b) }); return { s: r.status, h: r.headers, d: await r.json().catch(() => null) }; };
  const own = { Origin: at };

  // the admin screen
  assert.strictEqual((await ask('GET', '/admin/api/state')).s, 401);
  assert.strictEqual((await ask('POST', '/admin/api/sign-in', { password: ADMIN })).s, 403, 'without the origin of the screen');
  assert.strictEqual((await ask('POST', '/admin/api/sign-in', { password: 'nope' }, own)).s, 401);
  let r = await ask('POST', '/admin/api/sign-in', { password: ADMIN }, own);
  const admin = { ...own, Cookie: r.h.get('set-cookie').split(';')[0] };
  assert.match(r.h.get('set-cookie'), /HttpOnly; Path=\/admin; SameSite=Strict/);
  for (const h of [{ 'X-Forwarded-For': '10.0.0.5' }]) for (const p of ['/admin/', '/admin/api/state', '/internal/users']) assert.strictEqual((await ask('GET', p, undefined, { ...admin, ...h })).s, 404, 'not through IIS: ' + p);
  const token1 = (await ask('POST', '/admin/api/apps', { name: 'app1', title: 'Orders' }, admin)).d.token, token2 = (await ask('POST', '/admin/api/apps', { name: 'app2', title: 'Stock' }, admin)).d.token;
  assert.strictEqual((await ask('POST', '/admin/api/apps', { name: 'app1' }, admin)).s, 409);
  const one = { Authorization: 'Bearer ' + token1 }, two = { Authorization: 'Bearer ' + token2 };

  // an app makes a user
  assert.strictEqual((await ask('GET', '/internal/users', undefined, { Authorization: 'Bearer ' + 'x'.repeat(43) })).s, 401);
  const mei = { username: 'mei', name: 'Mei Example', email: 'mei@example.com' };
  r = await ask('POST', '/internal/users', { ...mei, invitedBy: 'Alex Example' }, one);
  assert.strictEqual(r.d.outcome, 'INVITED');
  const id = r.d.id;
  assert.deepStrictEqual((await ask('POST', '/internal/users', { ...mei, email: 'MEI@example.com' }, one)).d, { id, outcome: 'ALREADY_HAS_ACCESS' });
  assert.deepStrictEqual((await ask('POST', '/internal/users', mei, two)).d, { id, outcome: 'ACCESS_ADDED' });
  assert.strictEqual((await ask('POST', '/internal/users', { ...mei, email: 'other@example.com' }, one)).s, 409);
  assert.strictEqual((await ask('POST', '/internal/users', { username: '', name: 'x', email: 'nope' }, one)).s, 400);
  assert.deepStrictEqual((await ask('GET', '/internal/users', undefined, one)).d, [{ id, ...mei, status: 'INVITED' }]);
  await Promise.all(Array.from({ length: 8 }, () => ask('POST', '/internal/users', { username: 'race', name: 'R', email: 'race@example.com' }, one))).then((all) => {
    assert.deepStrictEqual([new Set(all.map((x) => x.d.id)).size, all.filter((x) => x.d.outcome === 'INVITED').length], [1, 1], 'asked eight times at once: one account');
  });

  // the link
  const site = { Origin: ORIGIN, 'X-Forwarded-For': '10.0.0.5:50000' };
  const login = (username, password, h = {}, app = 'app1', x = {}) => ask('POST', `/auth/api/app/${app}/login`, { username, password, ...x }, { ...site, ...h });
  const activate = (token, password, app = 'app1') => ask('POST', `/auth/api/app/${app}/activate`, { token, password }, site);
  const tokenOf = (m) => m.url.split('#token=')[1];
  const first = box.find((m) => m.email === mei.email);
  assert.ok(first.url.startsWith(ORIGIN + '/app1/activate#token=') && first.by === 'Alex Example' && first.title === 'Orders');
  assert.strictEqual((await login('mei', 'anything-at-all')).d.result, 'WRONG_CREDENTIALS', 'invited, not active');
  assert.strictEqual((await ask('POST', `/internal/users/${id}/invite`, undefined, one)).s, 200);
  const second = box.filter((m) => m.email === mei.email).at(-1);
  assert.strictEqual((await activate(tokenOf(first), 'Lorry harbour 77')).d.result, 'INVALID_LINK', 'the old link stopped');
  assert.strictEqual((await activate(tokenOf(second), 'Lorry harbour 77', 'app2')).d.result, 'INVALID_LINK', 'for another app');
  assert.strictEqual((await activate(tokenOf(second), 'mei-example-1')).d.result, 'WEAK_PASSWORD');
  const twice = await Promise.all([1, 2, 3].map(() => activate(tokenOf(second), 'Lorry harbour 77')));
  assert.deepStrictEqual(twice.map((x) => x.d.result).sort(), ['INVALID_LINK', 'INVALID_LINK', 'OK'], 'works once');
  assert.strictEqual((await ask('POST', `/internal/users/${id}/invite`, undefined, one)).s, 409, 'only while invited');

  // signing in
  assert.strictEqual((await login('mei', 'x', { Origin: 'https://example.com' })).s, 403);
  assert.strictEqual((await ask('POST', '/auth/api/app/app1/login', 'username=mei', { ...site, 'Content-Type': 'text/plain' })).s, 400);
  assert.strictEqual((await login('mei', 'x', {}, 'nope')).s, 404);
  r = await login(' MEI ', 'Lorry harbour 77', {}, 'app1', { returnTo: '/app1/orders/42' });
  assert.strictEqual(r.h.get('cache-control'), 'no-store');
  assert.strictEqual(r.h.get('set-cookie'), null);
  const next = new URL(r.d.next, ORIGIN), code = next.searchParams.get('code');
  assert.deepStrictEqual([r.d.result, next.pathname, next.searchParams.get('returnTo')], ['OK', '/app1/api/auth/callback', '/app1/orders/42']);
  assert.strictEqual(new URL((await login('mei@example.com', 'Lorry harbour 77', {}, 'app1', { returnTo: 'https://example.com' })).d.next, ORIGIN).searchParams.get('returnTo'), '/app1/', 'by e-mail address; stays inside');
  assert.strictEqual((await ask('POST', '/internal/exchange', { code, app: 'app2' }, two)).s, 400);
  assert.strictEqual((await ask('POST', '/internal/exchange', { code, app: 'app1' }, two)).s, 400);
  const got = await Promise.all([1, 2, 3].map(() => ask('POST', '/internal/exchange', { code, app: 'app1' }, one)));
  assert.deepStrictEqual(got.map((x) => x.s).sort(), [200, 400, 400], 'a code works once');
  assert.deepStrictEqual(got.find((x) => x.s === 200).d, { id, name: 'Mei Example' });
  const late = new URL((await login('mei', 'Lorry harbour 77')).d.next, ORIGIN).searchParams.get('code');
  await db.all('UPDATE login_codes SET expires_at=DATEADD(SECOND,-1,SYSUTCDATETIME())');
  assert.strictEqual((await ask('POST', '/internal/exchange', { code: late, app: 'app1' }, one)).s, 400, 'after a minute');

  // locked after five, also for a name that does not exist
  for (const [who, h] of [['mei', { 'X-Forwarded-For': '10.0.0.6' }], ['nobody', { 'X-Forwarded-For': '10.0.0.7' }]]) {
    const seen = [];
    for (let i = 0; i < 6; i++) seen.push((await login(who, 'wrong-' + i, h)).d.result);
    assert.deepStrictEqual(seen, ['WRONG_CREDENTIALS', 'WRONG_CREDENTIALS', 'WRONG_CREDENTIALS', 'WRONG_CREDENTIALS', 'LOCKED', 'LOCKED'], who);
  }
  assert.strictEqual((await login('mei', 'Lorry harbour 77')).d.result, 'LOCKED', 'the right password does not open a locked account');
  assert.strictEqual((await login('mei@example.com', 'Lorry harbour 77')).d.result, 'LOCKED', 'nor the e-mail address');
  await db.all('UPDATE login_attempts SET locked_until=DATEADD(SECOND,-1,SYSUTCDATETIME())');
  assert.strictEqual((await login('mei', 'wrong')).d.result, 'WRONG_CREDENTIALS', 'counting starts again after the lock');
  assert.strictEqual((await login('mei', 'Lorry harbour 77')).d.result, 'OK');

  // access and the admin's changes
  assert.strictEqual((await ask('DELETE', `/internal/users/${id}/access`, undefined, one)).s, 200);
  assert.strictEqual((await ask('DELETE', `/internal/users/${id}/access`, undefined, one)).s, 404);
  assert.deepStrictEqual([(await login('mei', 'Lorry harbour 77')).d.result, (await login('mei', 'wrong')).d.result, (await login('mei', 'Lorry harbour 77', {}, 'app2')).d.result], ['NO_ACCESS', 'WRONG_CREDENTIALS', 'OK']);
  const pending = new URL((await login('mei', 'Lorry harbour 77', {}, 'app2')).d.next, ORIGIN).searchParams.get('code');
  assert.strictEqual((await ask('POST', `/admin/api/accounts/${id}/on`, { on: false }, admin)).s, 200);
  assert.strictEqual((await ask('POST', '/internal/exchange', { code: pending, app: 'app2' }, two)).s, 400, 'disabled between sign-in and exchange');
  assert.strictEqual((await login('mei', 'Lorry harbour 77', {}, 'app2')).d.result, 'WRONG_CREDENTIALS');
  assert.strictEqual((await ask('GET', '/internal/users', undefined, two)).d[0].status, 'DISABLED');
  await ask('POST', `/admin/api/accounts/${id}/on`, { on: true }, admin);
  assert.strictEqual((await login('mei', 'Lorry harbour 77', {}, 'app2')).d.result, 'OK');
  relay = false;
  assert.strictEqual((await ask('POST', `/admin/api/accounts/${id}/reset`, {}, admin)).s, 200);
  assert.strictEqual((await login('mei', 'Lorry harbour 77', {}, 'app2')).d.result, 'WRONG_CREDENTIALS', 'the old password stopped');
  const reset = box.at(-1);
  await new Promise((ok) => { setTimeout(ok, 200); });
  assert.deepStrictEqual([reset.kind, reset.url.includes('/app2/activate'), (await ask('GET', '/admin/api/state', undefined, admin)).d.accounts.find((a) => a.id === id).mail], ['reset', true, 'FAILED']);
  assert.strictEqual((await activate(tokenOf(reset), 'Lorry harbour 78', 'app2')).d.result, 'OK');
  assert.strictEqual((await login('mei', 'Lorry harbour 78', {}, 'app2')).d.result, 'OK');
  assert.strictEqual((await ask('POST', `/admin/api/accounts/${id}`, { name: 'Mei E.', username: 'race', email: 'mei@example.com' }, admin)).s, 409);
  assert.strictEqual((await ask('POST', `/admin/api/accounts/${id}`, { name: 'Mei E.', username: 'mei.e', email: 'mei@example.com' }, admin)).s, 200);
  assert.strictEqual((await ask('POST', `/admin/api/accounts/${id}/access`, { app: 'app1', on: true }, admin)).s, 200);
  const renewed = (await ask('POST', '/admin/api/apps/app1/token', {}, admin)).d.token;
  assert.deepStrictEqual([(await ask('GET', '/internal/users', undefined, one)).s, (await ask('GET', '/internal/users', undefined, { Authorization: 'Bearer ' + renewed })).s], [401, 200]);

  // a password from the old system
  const salt = crypto.randomBytes(16).toString('hex'), old = crypto.pbkdf2Sync('Old-pass-1', Buffer.from(salt, 'hex'), 350000, 32, 'sha256').toString('hex');
  await db.all("INSERT INTO accounts(username,name,email,status,password_hash) VALUES('alex','Alex Example','alex@example.com','ACTIVE',@h); INSERT INTO app_access(account_id,app) SELECT id,'app1' FROM accounts WHERE username='alex'", { h: `pbkdf2$${salt}$${old}` });
  await accounts.wrapCopied();
  const kept = () => db.one("SELECT password_hash FROM accounts WHERE username='alex'").then((x) => x.password_hash);
  assert.ok((await kept()).startsWith('legacy$'));
  assert.strictEqual((await login('alex', 'Old-pass-1', { 'X-Forwarded-For': '10.0.0.9' })).d.result, 'OK');
  assert.ok((await kept()).startsWith('$argon2id$'));
  assert.strictEqual((await login('alex@example.com', 'Old-pass-1', { 'X-Forwarded-For': '10.0.0.9' })).d.result, 'OK');

  // nothing secret is written down
  const all = JSON.stringify([await db.all('SELECT * FROM audit_log'), await db.all('SELECT * FROM login_codes'), await db.all('SELECT * FROM password_links'), await db.all('SELECT * FROM apps')]);
  for (const x of [token1, token2, renewed, code, late, tokenOf(first), tokenOf(reset), 'Lorry harbour', 'Old-pass']) assert.ok(!all.includes(x));
  for (const e of ['account created', 'e-mail sent', 'e-mail not sent', 'activated', 'password set', 'sign-in', 'sign-in refused', 'locked', 'exchange', 'exchange refused', 'access removed', 'access given', 'account disabled', 'app got a new token']) assert.ok(all.includes('"' + e + '"'), e);
  let last;
  for (let i = 0; i < 40; i++) last = await login('mei.e', 'x', { 'X-Forwarded-For': '10.0.0.99' });
  assert.strictEqual(last.s, 429, 'too many from one PC');
  assert.strictEqual((await ask('GET', '/health')).d.status, 'ok');
});
