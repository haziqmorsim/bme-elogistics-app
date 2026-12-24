'use strict';
// The apps that may use the gateway: APPS_FILE, a small JSON file outside the program folder. It holds a hash of each token,
// what the app may ask, and its limits. Read again when it changes; written by tools/register-app.js.
const crypto = require('node:crypto');
const fs = require('node:fs');
const { z } = require('zod');

const one = z.object({
  name: z.string().regex(/^[a-z0-9-]{1,40}$/),
  tokenHash: z.string().regex(/^[0-9a-f]{64}$/),
  endpoints: z.array(z.enum(['messages'])).default(['messages']),
  models: z.array(z.string().regex(/^claude-[a-z0-9.-]{3,60}$/)).min(1),
  maxTokens: z.number().int().min(1).max(128000).default(16000),
  perMinute: z.number().int().min(1).max(10000).default(60),
  atOnce: z.number().int().min(1).max(200).default(8),
  tokensPerDay: z.number().int().min(0).default(0), // 0: no limit
});
const file = z.object({ apps: z.array(one) });
const digest = (s) => crypto.createHash('sha256').update(String(s)).digest('hex');

function createApps(path, log) {
  let seen = -1, apps = [];
  function read() {
    let time;
    try { time = fs.statSync(path).mtimeMs; } catch { time = 0; }
    if (time !== seen) {
      seen = time;
      if (!time) { apps = []; return apps; }
      const got = file.safeParse(JSON.parse(fs.readFileSync(path, 'utf8').replace(/^\uFEFF/, '')));
      if (got.success) apps = got.data.apps;
      else log.error({ where: got.error.issues.map((i) => i.path.join('.')) }, 'the list of apps is not right; the one before is kept');
    }
    return apps;
  }
  const safe = () => { try { return read(); } catch (e) { log.error({ err: e.code || e.name }, 'the list of apps cannot be read; the one before is kept'); return apps; } };
  return { find: (token) => { const h = digest(token); return safe().find((a) => crypto.timingSafeEqual(Buffer.from(a.tokenHash), Buffer.from(h))) || null; }, count: () => safe().length };
}

/** Adds an app or gives it a new token; what was set for it before is kept. The token is returned once and kept nowhere. */
function register(path, name, settings = {}) {
  let d = { apps: [] };
  try { d = JSON.parse(fs.readFileSync(path, 'utf8').replace(/^\uFEFF/, '')); } catch (e) { if (e.code !== 'ENOENT') throw e; }
  const token = crypto.randomBytes(32).toString('base64url');
  const before = d.apps.find((a) => a.name === name) || {};
  d.apps = [...d.apps.filter((a) => a.name !== name), one.parse({ ...before, ...settings, name, tokenHash: digest(token) })];
  fs.writeFileSync(path + '.part', JSON.stringify(d, null, 2) + '\n');
  fs.renameSync(path + '.part', path);
  return token;
}
module.exports = { createApps, register };
