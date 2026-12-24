'use strict';
const crypto = require('node:crypto');
const express = require('express');
const helmet = require('helmet');
const pinoHttp = require('pino-http');
const { fetch, Agent, ProxyAgent } = require('undici');
const shapes = require('./shapes');

const fail = (res, status, type, message, headers = {}) => res.status(status).set(headers).json({ type: 'error', error: { type, message } }); // as Claude itself answers

function createApp({ config, log, apps }) {
  const app = express();
  const timeouts = { headersTimeout: config.TIMEOUT_SECONDS * 1000, bodyTimeout: config.TIMEOUT_SECONDS * 1000 };
  const out = config.OUTBOUND_PROXY ? new ProxyAgent({ uri: config.OUTBOUND_PROXY, ...timeouts }) : new Agent({ connect: { timeout: 15000 }, ...timeouts });
  const use = new Map(); // app -> what it did in the last minute, now and today
  const usage = (name) => {
    const day = new Date().toISOString().slice(0, 10), u = use.get(name) || { times: [], now: 0, day, tokens: 0 };
    if (u.day !== day) Object.assign(u, { day, tokens: 0 });
    u.times = u.times.filter((t) => Date.now() - t < 60000);
    use.set(name, u);
    return u;
  };

  app.disable('x-powered-by');
  app.disable('etag');
  app.use(pinoHttp({
    logger: log, genReqId: () => crypto.randomBytes(6).toString('hex'), quietReqLogger: true, autoLogging: { ignore: (req) => req.url === '/health' },
    customLogLevel: (req, res, err) => (err || res.statusCode >= 500 ? 'error' : 'info'), customSuccessMessage: () => 'request', customErrorMessage: () => 'request', customAttributeKeys: { responseTime: 'ms' },
    // which app, which model, how much and how long: never a word of what was asked or answered
    customProps: (req) => req.note || {},
    serializers: { req: (r) => ({ method: r.method, path: r.url.split('?')[0].slice(0, 100) }), res: (r) => ({ status: r.statusCode }), err: (e) => ({ type: e && e.type }) },
  }));
  app.use(helmet({ strictTransportSecurity: false }));
  app.use((req, res, next) => { res.set('Cache-Control', 'no-store'); return req.headers['x-forwarded-for'] || req.headers['x-arr-log-id'] ? fail(res, 404, 'not_found_error', 'Not found') : next(); }); // never through IIS

  app.get('/health', (req, res) => { // says whether the gateway is ready; it never asks Claude
    const ok = Boolean(config.ANTHROPIC_API_KEY);
    res.status(ok ? 200 : 503).json({ status: ok ? 'ok' : 'error', version: config.version, key: ok ? 'set' : 'missing', apps: apps.count() });
  });

  function allowed(req, res, next) {
    const m = /^Bearer ([A-Za-z0-9_-]{20,200})$/.exec(req.get('Authorization') || '');
    const who = m && apps.find(m[1]);
    if (!who) return fail(res, 401, 'authentication_error', 'The service token of the AI gateway is wrong');
    req.who = who;
    req.note = { app: who.name };
    if (!who.endpoints.includes('messages')) return fail(res, 403, 'permission_error', 'This app may not use this');
    const u = usage(who.name);
    if (u.times.length >= who.perMinute) return fail(res, 429, 'rate_limit_error', 'Too many questions in one minute for this app', { 'Retry-After': '20' });
    if (u.now >= who.atOnce) return fail(res, 429, 'rate_limit_error', 'Too many questions at once for this app', { 'Retry-After': '5' });
    if (who.tokensPerDay && u.tokens >= who.tokensPerDay) return fail(res, 429, 'rate_limit_error', 'The amount this app may use in one day is used up', { 'Retry-After': '3600' });
    u.times.push(Date.now());
    u.now += 1;
    res.on('close', () => { u.now -= 1; });
    return next();
  }

  app.post('/v1/messages', allowed, express.json({ limit: '32mb', type: 'application/json' }), async (req, res) => {
    const got = shapes.request.safeParse(req.body);
    if (!got.success) return fail(res, 400, 'invalid_request_error', 'Not allowed by the AI gateway: ' + shapes.where(got.error));
    const body = got.data, who = req.who;
    req.note.model = body.model;
    if (!who.models.includes(body.model)) return fail(res, 403, 'permission_error', `The model ${body.model} is not allowed for this app`);
    body.max_tokens = Math.min(body.max_tokens, who.maxTokens);
    if (!config.ANTHROPIC_API_KEY) return fail(res, 503, 'api_error', 'The AI gateway has no Claude key yet');
    const gone = new AbortController();
    res.on('close', () => { if (!res.writableEnded) gone.abort(); });
    let r, raw;
    try {
      r = await fetch(config.ANTHROPIC_BASE_URL + '/v1/messages', {
        method: 'POST', dispatcher: out, redirect: 'error', signal: AbortSignal.any([gone.signal, AbortSignal.timeout(config.TIMEOUT_SECONDS * 1000)]),
        headers: { 'x-api-key': config.ANTHROPIC_API_KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json' }, body: JSON.stringify(body),
      });
      raw = await r.text();
    } catch (e) {
      if (gone.signal.aborted) return undefined;
      const why = e.name === 'TimeoutError' ? 'timeout' : (e.cause && (e.cause.code || e.cause.name)) || e.code || e.name;
      req.log.warn({ why }, 'Claude could not be reached');
      return why === 'timeout' ? fail(res, 504, 'timeout_error', 'Claude did not answer in time') : fail(res, 502, 'api_error', 'Claude cannot be reached from this server');
    }
    let d = null;
    try { d = JSON.parse(raw); } catch { /* checked below */ }
    if (r.status !== 200) {
      const e = (d && d.error) || {}, type = typeof e.type === 'string' ? e.type.slice(0, 60) : 'api_error';
      req.note.claude = r.status;
      if (r.status === 401) return fail(res, 502, 'api_error', "The gateway's own Claude key was refused");
      const wait = r.headers.get('retry-after');
      return fail(res, r.status >= 400 && r.status < 600 ? r.status : 502, type, typeof e.message === 'string' ? e.message.slice(0, 500) : 'Claude answered ' + r.status, wait && /^\d{1,6}$/.test(wait) ? { 'Retry-After': wait } : {});
    }
    const back = shapes.answer.safeParse(d);
    if (!back.success) {
      req.log.warn({ where: shapes.where(back.error) }, 'the answer of Claude has not the expected form');
      return fail(res, 502, 'api_error', 'The answer of Claude has not the expected form');
    }
    const n = back.data.usage;
    usage(who.name).tokens += n.input_tokens + n.output_tokens + (n.cache_creation_input_tokens || 0);
    Object.assign(req.note, { in: n.input_tokens, out: n.output_tokens, cached: n.cache_read_input_tokens || 0, stop: back.data.stop_reason });
    return res.json(back.data);
  });

  app.use((req, res) => fail(res, 404, 'not_found_error', 'Not found'));
  app.use((err, req, res, next) => { // eslint-disable-line no-unused-vars
    if (err.status === 413) return fail(res, 413, 'request_too_large', 'The question is larger than 32 MB');
    if (err.status >= 400 && err.status < 500) return fail(res, err.status, 'invalid_request_error', 'The question could not be read');
    req.log.error({ err: err.code || err.name }, 'unexpected error');
    return fail(res, 500, 'api_error', 'The AI gateway could not do this just now');
  });
  return app;
}
module.exports = { createApp };
