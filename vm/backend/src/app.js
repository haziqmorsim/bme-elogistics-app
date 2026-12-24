'use strict';
const crypto = require('node:crypto');
const express = require('express');
const helmet = require('helmet');
const pinoHttp = require('pino-http');
const { rateLimit, ipKeyGenerator } = require('express-rate-limit');
const { z } = require('zod');
const { safeReturnTo } = require('./safeReturnTo');
const { createPictures } = require('./pictures');

// the program checks these by itself: it gives a driver's page to the holder of its long random address, and the sign-in
// routes are for people who are not signed in yet
const OPEN_API = /^\/api\/(auth|driver)\//;
const PAGES = { '/login': '/login.html', '/activate': '/activate.html' };
const callbackQuery = z.object({ code: z.string().regex(/^[A-Za-z0-9_.~+/=-]{16,512}$/), returnTo: z.string().max(1500).optional() });

/** 10.0.0.5:51234 (IIS adds the port) -> 10.0.0.5 */
function clientAddress(req) {
  const v = String(req.ip || req.socket.remoteAddress || '');
  const m = /^\[?([0-9A-Fa-f:.]+?)\]?(?::\d+)?$/.exec(v);
  const plain = /^\d+\.\d+\.\d+\.\d+:\d+$/.test(v) || v.startsWith('[') ? m && m[1] : v;
  return String(plain || v).replace(/^::ffff:/, '');
}

function createApp({ config, log, db, sessions, login, engine }) {
  const app = express(), base = config.BASE_PATH, shown = createPictures();
  app.set('trust proxy', 'loopback');
  app.disable('x-powered-by');
  app.disable('etag');

  app.use((req, res, next) => { req.clientIp = clientAddress(req); next(); });
  app.use(pinoHttp({
    logger: log,
    genReqId: () => crypto.randomBytes(6).toString('hex'),
    quietReqLogger: true,
    customLogLevel: (req, res, err) => (err || res.statusCode >= 500 ? 'error' : 'info'),
    autoLogging: { ignore: (req) => req.originalUrl.split('?')[0] === base + '/api/health' },
    customSuccessMessage: () => 'request', customErrorMessage: () => 'request',
    customAttributeKeys: { reqId: 'reqId', responseTime: 'ms' },
    // method, path and status only: no query (it can hold a sign-in code), no cookies, no names, no driver's address
    serializers: { req: (r) => ({ method: r.method, path: r.url.split('?')[0].replace(/(\/driver\/)[A-Za-z0-9_-]{20,}/, '$1***').slice(0, 200) }), res: (r) => ({ status: r.statusCode }), err: (e) => ({ type: e && e.type }) },
  }));
  app.use(helmet({ contentSecurityPolicy: false, referrerPolicy: { policy: 'same-origin' }, crossOriginOpenerPolicy: false, xFrameOptions: { action: 'sameorigin' }, strictTransportSecurity: false, crossOriginEmbedderPolicy: false, originAgentCluster: false })); // IIS sends the policy

  // ── health: no sign-in ──
  app.get(base + '/api/health', async (req, res) => {
    let db_ok = false;
    try { db_ok = await db.ok(); } catch (e) { req.log.warn({ err: e.code || e.name }, 'health: the database does not answer'); }
    const ok = db_ok && engine.ready;
    res.status(ok ? 200 : 503).set('Cache-Control', 'no-store').json({ status: ok ? 'ok' : db_ok ? 'starting' : 'error', version: config.version, db: db_ok ? 'ok' : 'down' });
  });

  const slow = rateLimit({
    windowMs: 5 * 60 * 1000, limit: 60, standardHeaders: 'draft-7', legacyHeaders: false, keyGenerator: (req) => ipKeyGenerator(req.clientIp),
    validate: { xForwardedForHeader: false, trustProxy: false, ip: false }, message: { error: 'Please wait a moment and try again.' },
  });
  const sameSite = (req, res, next) => {
    const from = req.get('Sec-Fetch-Site'), origin = req.get('Origin');
    if ((from && from !== 'same-origin') || (origin && origin !== config.PUBLIC_ORIGIN)) return res.status(403).json({ error: 'Not from this app' });
    return next();
  };

  // ── signing in through the shared login service ──
  if (config.LOGIN_MODE === 'shared') {
    app.get(base + '/api/auth/callback', slow, async (req, res) => {
      res.set('Cache-Control', 'no-store');
      try {
        const q = callbackQuery.safeParse(req.query);
        if (!q.success) throw new Error('no usable code');
        const person = await login.exchange(q.data.code);
        const { token } = await engine.ask('session', { id: person.id, name: person.name });
        if (typeof token !== 'string' || token.length < 32) throw new Error('no session was made');
        res.set('Set-Cookie', sessions.cookieFor(token));
        return res.redirect(302, safeReturnTo(q.data.returnTo, base));
      } catch (e) {
        req.log.warn({ reason: String(e.message).slice(0, 200) }, 'sign-in not finished');
        return res.redirect(302, base + '/login?failed=1');
      }
    });
  }
  app.post(new RegExp('^' + base + '/api/auth/(login|setup|register|verify-email|resend-verification|forgot-password|reset-password|accept-invitation|invitation-info)$'), slow);

  // ── everything else belongs to a page or the API: who is it? ──
  app.use(async (req, res, next) => {
    const full = req.originalUrl.split('?')[0];
    if (full !== base && !full.startsWith(base + '/')) return res.status(404).json({ error: 'Not found' });
    req.inside = full.slice(base.length) || '/';
    const { token, others } = sessions.read(req.headers.cookie);
    req.otherCookies = others;
    try { req.session = await sessions.who(token, req.inside); } catch (e) {
      req.log.error({ err: e.code || e.name }, 'the database does not answer');
      return res.status(503).set('Retry-After', '5').json({ error: 'The database did not answer just now. Nothing was changed. Please try again in a moment.' });
    }
    req.sessionToken = req.session ? token : '';
    if (req.inside.startsWith('/api/') && !req.session && !OPEN_API.test(req.inside)) return res.status(401).set('Cache-Control', 'no-store').json({ error: 'Sign in required' });
    return next();
  });

  app.post(base + '/api/vm/picture', sameSite, (req, res, next) => {
    const kind = String(req.headers['content-type'] || '').split(';')[0].trim().toLowerCase();
    if (!shown.KINDS.has(kind)) return res.status(415).set('Connection', 'close').json({ error: 'Not a picture' });
    return express.raw({ type: () => true, limit: shown.ONE })(req, res, (err) => {
      if (err) return res.status(err.status === 413 ? 413 : 400).set('Connection', 'close').json({ error: 'This picture is too large to show' });
      if (!Buffer.isBuffer(req.body) || !req.body.length) return res.status(400).json({ error: 'Not a picture' });
      return res.json({ id: shown.put(req.session.userId, kind, req.body) });
    });
  });
  app.get(base + '/api/vm/picture/:id', (req, res) => {
    const got = shown.get(req.session.userId, req.params.id);
    if (!got) return res.status(404).json({ error: 'This picture is no longer kept' });
    return res.set({ 'Content-Type': got.kind, 'Cache-Control': 'private, max-age=3600', 'X-Content-Type-Options': 'nosniff' }).end(got.data);
  });

  // ── the program ──
  app.use((req, res) => {
    const i = req.originalUrl.indexOf('?'), query = i < 0 ? '' : req.originalUrl.slice(i);
    const url = (PAGES[req.inside] || req.inside) + query;
    const cookies = [...req.otherCookies, ...(req.sessionToken ? ['bm_session=' + req.sessionToken] : [])].join('; ');
    const headers = { 'x-forwarded-for': req.clientIp, 'x-forwarded-proto': config.secure ? 'https' : 'http', 'x-request-id': req.id };
    delete req.headers.cookie;
    if (cookies) headers.cookie = cookies;
    engine.pass(req, res, {
      url, headers,
      answer(h) {
        const to = h.location;
        if (typeof to === 'string' && to.startsWith('/') && !to.startsWith('//') && !to.startsWith(base + '/')) {
          if (to.split(/[?#]/)[0] === '/login.html') {
            const back = req.method === 'GET' ? safeReturnTo(req.originalUrl, base) : base + '/';
            h.location = base + '/login' + (back === base + '/' ? '' : '?returnTo=' + encodeURIComponent(back));
          } else h.location = base + to;
        }
        if (h['set-cookie']) h['set-cookie'] = h['set-cookie'].map((c) => sessions.translate(c));
        delete h.server;
        return h;
      },
    });
  });

  app.use((err, req, res, next) => { // eslint-disable-line no-unused-vars
    req.log.error({ err: err.type || err.name }, 'unexpected error');
    if (res.headersSent) return res.destroy();
    return res.status(err.status >= 400 && err.status < 500 ? err.status : 500).json({ error: 'The server hit an unexpected error. Please try again.' });
  });
  return app;
}
module.exports = { createApp, clientAddress };
