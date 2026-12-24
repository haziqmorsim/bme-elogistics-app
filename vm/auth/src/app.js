'use strict';
const crypto = require('node:crypto');
const path = require('node:path');
const express = require('express');
const helmet = require('helmet');
const pinoHttp = require('pino-http');
const { rateLimit, ipKeyGenerator } = require('express-rate-limit');
const { z } = require('zod');
const P = require('./passwords');
const { Refused } = require('./accounts');

const APP = /^[a-z0-9-]{1,40}$/;
const line = (max) => z.string().trim().min(1).max(max).regex(/^[^\x00-\x1f\x7f]*$/);
const email = z.string().trim().max(254).regex(/^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/);
const id = z.string().regex(/^\d{1,15}$/);
const body = {
  login: z.object({ username: line(100), password: z.string().min(1).max(200), returnTo: z.string().max(1500).optional() }),
  activate: z.object({ token: z.string().regex(/^[A-Za-z0-9_-]{20,200}$/), password: z.string().min(1).max(200) }),
  exchange: z.object({ code: z.string().min(1).max(512), app: z.string().max(40) }),
  user: z.object({ username: line(100), name: line(200), email, invitedBy: line(200).optional() }),
  by: z.object({ invitedBy: line(200).optional() }),
  adminUser: z.object({ username: line(100), name: line(200), email, app: z.string().regex(APP) }),
  adminChange: z.object({ username: line(100), name: line(200), email }),
  adminApp: z.object({ name: z.string().regex(APP), title: line(100).optional() }),
  adminOn: z.object({ on: z.boolean() }),
  adminAccess: z.object({ app: z.string().regex(APP), on: z.boolean() }),
};

/** 10.0.0.5:51234 (IIS adds the port) -> 10.0.0.5 */
function clientAddress(req) {
  const v = String(req.ip || req.socket.remoteAddress || '').replace(/^::ffff:/, '');
  if (/^\d+\.\d+\.\d+\.\d+:\d+$/.test(v)) return v.slice(0, v.lastIndexOf(':'));
  return v.startsWith('[') ? v.slice(1, v.indexOf(']')) : v;
}
/** Only a page of this app, or its first page. */
function returnPath(value, app) {
  const home = `/${app}/`;
  if (typeof value !== 'string' || !value.startsWith(home) || /[\\\x00-\x20\x7f]/.test(value)) return home;
  try {
    const u = new URL(value, 'https://check.invalid'), p = decodeURIComponent(u.pathname);
    if (u.origin !== 'https://check.invalid' || !p.startsWith(home) || p.includes('//') || p.includes('\\') || p.split('/').includes('..')) return home;
    return u.pathname + u.search + u.hash;
  } catch { return home; }
}

function createApp({ config, log, accounts }) {
  const app = express();
  app.set('trust proxy', 'loopback');
  app.disable('x-powered-by');
  app.disable('etag');
  app.use((req, res, next) => { req.clientIp = clientAddress(req); next(); });
  app.use(pinoHttp({
    logger: log, genReqId: () => crypto.randomBytes(6).toString('hex'), quietReqLogger: true, autoLogging: { ignore: (req) => req.url === '/health' },
    customLogLevel: (req, res, err) => (err || res.statusCode >= 500 ? 'error' : 'info'), customSuccessMessage: () => 'request', customErrorMessage: () => 'request', customAttributeKeys: { responseTime: 'ms' },
    serializers: { req: (r) => ({ method: r.method, path: r.url.split('?')[0].slice(0, 200) }), res: (r) => ({ status: r.statusCode }), err: (e) => ({ type: e && e.type }) },
  }));
  app.use(helmet({ contentSecurityPolicy: { useDefaults: false, directives: { defaultSrc: ["'self'"], objectSrc: ["'none'"], baseUri: ["'self'"], frameAncestors: ["'none'"], formAction: ["'self'"] } }, strictTransportSecurity: false }));
  app.use((req, res, next) => { res.set('Cache-Control', 'no-store'); next(); });

  app.get('/favicon.ico', (req, res) => res.status(204).end());
  app.get('/health', async (req, res) => {
    let ok = false;
    try { ok = await accounts.ok(); } catch (e) { req.log.warn({ err: e.code || e.name }, 'health: the database does not answer'); }
    res.status(ok ? 200 : 503).json({ status: ok ? 'ok' : 'error', version: config.version, db: ok ? 'ok' : 'down' });
  });

  const json = express.json({ limit: '10kb', strict: true });
  const onlyJson = (req, res, next) => (req.is('application/json') ? json(req, res, next) : res.status(400).json({ error: 'JSON only' }));
  const read = (shape) => (req, res, next) => {
    const got = shape.safeParse(req.body || {});
    if (!got.success) return res.status(400).json({ error: 'Not right: ' + [...new Set(got.error.issues.map((i) => i.path.join('.') || 'body'))].join(', ') });
    req.data = got.data;
    return next();
  };
  const slow = (limit, minutes) => rateLimit({ windowMs: minutes * 60000, limit, standardHeaders: 'draft-7', legacyHeaders: false, keyGenerator: (req) => ipKeyGenerator(req.clientIp), validate: false, message: { error: 'Please wait a moment and try again.' } });

  // ── what IIS passes on: /appN/login-api and /appN/activate-api ──
  const door = express.Router({ mergeParams: true });
  door.use((req, res, next) => (req.get('Origin') === config.PUBLIC_ORIGIN ? next() : res.status(403).json({ error: 'Not from this site' })));
  door.use(async (req, res, next) => (APP.test(req.params.app) && await accounts.knows(req.params.app) ? next() : res.status(404).json({ error: 'Unknown app' })));
  door.post('/login', slow(30, 1), onlyJson, read(body.login), async (req, res) => {
    const name = req.params.app;
    const { code, result } = await accounts.signIn({ app: name, username: req.data.username, password: req.data.password, address: req.clientIp });
    res.json(result === 'OK' ? { result, next: `/${name}/api/auth/callback?code=${encodeURIComponent(code)}&returnTo=${encodeURIComponent(returnPath(req.data.returnTo, name))}` } : { result });
  });
  door.post('/activate', slow(30, 1), onlyJson, read(body.activate), async (req, res) => res.json(await accounts.activate({ app: req.params.app, ...req.data, address: req.clientIp })));
  app.use('/auth/api/app/:app', door);

  // ── only programs and people on this server: never through IIS ──
  const hosts = new Set([`127.0.0.1:${config.PORT}`, `localhost:${config.PORT}`]);
  const here = (req, res, next) => (hosts.has(String(req.headers.host).toLowerCase()) && !req.headers['x-forwarded-for'] && !req.headers['x-arr-log-id'] && !req.headers['x-original-url'] ? next() : res.status(404).json({ error: 'Not found' }));

  const internal = express.Router();
  internal.use(here, async (req, res, next) => {
    const m = /^Bearer ([A-Za-z0-9_-]{20,200})$/.exec(req.get('Authorization') || '');
    req.from = m ? await accounts.appOf(m[1]) : null;
    return req.from ? next() : res.status(401).json({ error: 'The service token is wrong' });
  });
  internal.post('/exchange', onlyJson, read(body.exchange), async (req, res) => {
    const who = req.data.app === req.from.name ? await accounts.exchange(req.from.name, req.data.code) : null;
    return who ? res.json(who) : res.status(400).json({ error: 'The code is wrong, used, expired or for another app' });
  });
  internal.get('/users', async (req, res) => res.json(await accounts.people(req.from.name)));
  internal.post('/users', onlyJson, read(body.user), async (req, res) => {
    const { invitedBy, ...d } = req.data;
    res.json(await accounts.add({ ...d, app: req.from.name, title: req.from.title, by: invitedBy }));
  });
  const withId = (req, res, next) => (id.safeParse(req.params.id).success ? next() : res.status(404).json({ error: 'No such user' }));
  const mayBeJson = (req, res, next) => (req.headers['content-type'] ? onlyJson(req, res, next) : next());
  internal.post('/users/:id/invite', withId, mayBeJson, read(body.by), async (req, res) => { await accounts.invite({ id: req.params.id, app: req.from.name, title: req.from.title, by: req.data.invitedBy }); res.json({ ok: true }); });
  internal.delete('/users/:id/access', withId, async (req, res) => { await accounts.removeAccess({ id: req.params.id, app: req.from.name }); res.json({ ok: true }); });
  app.use('/internal', internal);

  // ── the admin screen, http://127.0.0.1:3090/admin ──
  const signedIn = new Map(); // hash of the cookie -> last use
  const COOKIE = 'auth_admin', keep = config.ADMIN_SESSION_MINUTES * 60000;
  const cookie = (req) => (/(?:^|;\s*)auth_admin=([A-Za-z0-9_-]{40,})/.exec(req.headers.cookie || '') || [])[1];
  const digest = (s) => crypto.createHash('sha256').update(s).digest('hex');
  const screen = express.Router();
  screen.use(here);
  screen.use(express.static(path.join(__dirname, '..', 'public'), { index: 'admin.html', cacheControl: false }));
  screen.use('/api', (req, res, next) => (req.method === 'GET' || ['http://127.0.0.1:' + config.PORT, 'http://localhost:' + config.PORT].includes(req.get('Origin')) ? next() : res.status(403).json({ error: 'Not from the admin screen' })));
  screen.post('/api/sign-in', slow(10, 15), onlyJson, async (req, res) => {
    const password = typeof (req.body || {}).password === 'string' ? req.body.password.slice(0, 200) : '';
    if (!await P.verify(password, config.ADMIN_PASSWORD_HASH)) {
      req.log.warn('admin screen: wrong password');
      return res.status(401).json({ error: 'Wrong password' });
    }
    const token = crypto.randomBytes(32).toString('base64url');
    signedIn.set(digest(token), Date.now());
    return res.set('Set-Cookie', `${COOKIE}=${token}; HttpOnly; Path=/admin; SameSite=Strict`).json({ ok: true });
  });
  screen.use('/api', (req, res, next) => {
    const key = cookie(req) && digest(cookie(req)), now = Date.now();
    for (const [k, t] of signedIn) if (now - t > keep) signedIn.delete(k);
    if (!key || !signedIn.has(key)) return res.status(401).json({ error: 'Sign in' });
    signedIn.set(key, now);
    req.by = 'admin screen';
    return next();
  });
  const A = accounts.admin;
  const ok = (res, extra = {}) => res.json({ ok: true, ...extra });
  screen.post('/api/sign-out', (req, res) => { signedIn.delete(digest(cookie(req))); res.set('Set-Cookie', `${COOKIE}=; Max-Age=0; HttpOnly; Path=/admin; SameSite=Strict`); ok(res); });
  screen.get('/api/state', async (req, res) => { const [people, apps] = await Promise.all([A.accounts(), A.apps()]); res.json({ accounts: people, apps, mail: accounts.mailReady }); });
  screen.get('/api/log', async (req, res) => res.json({ log: await A.log(id.safeParse(req.query.account).success ? req.query.account : null) }));
  screen.post('/api/apps', onlyJson, read(body.adminApp), async (req, res) => ok(res, { token: await A.saveApp({ name: req.data.name, title: req.data.title || req.data.name, by: req.by }) }));
  screen.post('/api/apps/:name/token', async (req, res) => ok(res, { token: await A.saveApp({ name: String(req.params.name), renew: true, by: req.by }) }));
  screen.post('/api/accounts', onlyJson, read(body.adminUser), async (req, res) => {
    const target = (await A.apps()).find((x) => x.name === req.data.app);
    if (!target) return res.status(404).json({ error: 'No such app' });
    return ok(res, await accounts.add({ ...req.data, title: target.title }));
  });
  screen.use('/api/accounts/:id', (req, res, next) => (id.safeParse(req.params.id).success ? next() : res.status(404).json({ error: 'No such account' })));
  screen.post('/api/accounts/:id', onlyJson, read(body.adminChange), async (req, res) => { await A.change({ id: req.params.id, ...req.data, by: req.by }); ok(res); });
  screen.post('/api/accounts/:id/on', onlyJson, read(body.adminOn), async (req, res) => { await A.enable({ id: req.params.id, on: req.data.on, by: req.by }); ok(res); });
  screen.post('/api/accounts/:id/unlock', async (req, res) => { await A.unlock({ id: req.params.id, by: req.by }); ok(res); });
  screen.post('/api/accounts/:id/reset', async (req, res) => { await A.reset({ id: req.params.id, by: null }); ok(res); });
  screen.post('/api/accounts/:id/access', onlyJson, read(body.adminAccess), async (req, res) => {
    const d = { id: req.params.id, app: req.data.app, by: req.by };
    await (req.data.on ? accounts.giveAccess(d) : accounts.removeAccess(d));
    ok(res);
  });
  app.use('/admin', screen);

  app.use((req, res) => res.status(404).json({ error: 'Not found' }));
  app.use((err, req, res, next) => { // eslint-disable-line no-unused-vars
    if (err instanceof Refused) return res.status(err.status).json({ error: err.message });
    if (err.status >= 400 && err.status < 500) return res.status(err.status).json({ error: 'The request could not be read' });
    req.log.error({ err: err.code || err.name, number: err.number }, 'unexpected error');
    return res.status(503).json({ error: 'The login service could not do this just now' });
  });
  return app;
}
module.exports = { createApp, clientAddress, returnPath };
