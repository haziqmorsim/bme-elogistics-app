'use strict';
// <app>_session: a signed cookie for /<app> only. The session itself is a row in bm_sessions, kept there as a hash.
const crypto = require('node:crypto');

const ENGINE_COOKIE = 'bm_session'; // the name the program knows
// asked by the page itself every few seconds: they do not count as activity of the person
const QUIET = /^\/api\/(notifications|health|scan\/progress|quotation-board\/packing-list\/progress)$/;

function createSessions(config, db) {
  const seen = new Map();
  const mark = (token) => crypto.createHmac('sha256', config.SESSION_SECRET).update('session:' + token).digest('hex').slice(0, 40);
  const hash = (token) => crypto.createHash('sha256').update(token).digest('hex');
  const sign = (token) => token + '.' + mark(token);
  function unsign(value) {
    const i = String(value || '').lastIndexOf('.');
    if (i < 1) return '';
    const token = value.slice(0, i), a = Buffer.from(value.slice(i + 1)), b = Buffer.from(mark(token));
    return a.length === b.length && crypto.timingSafeEqual(a, b) ? token : '';
  }
  /** The browser's cookies: the session token (when its signature is right) and the others. */
  function read(header) {
    let token = '';
    const others = [];
    for (const part of String(header || '').split(';')) {
      const c = part.trim();
      if (!c || c.startsWith(ENGINE_COOKIE + '=')) continue;
      if (c.startsWith(config.cookie + '=')) token = token || unsign(c.slice(config.cookie.length + 1));
      else others.push(c);
    }
    return { token, others };
  }
  const attributes = () => `; HttpOnly; Path=${config.BASE_PATH}; SameSite=Strict${config.secure ? '; Secure' : ''}`;
  return {
    read,
    cookieFor: (token) => `${config.cookie}=${sign(token)}${attributes()}`,
    clearCookie: () => `${config.cookie}=; Max-Age=0${attributes()}`,
    /** A Set-Cookie of the program, as the browser must get it: this app's name and path, signed, ending with the browser or when idle. */
    translate(value) {
      if (!value.startsWith(ENGINE_COOKIE + '=')) return value.replace(/;\s*Path=\/(?=;|$)/i, '; Path=' + config.BASE_PATH);
      const token = value.slice(ENGINE_COOKIE.length + 1).split(';')[0].trim();
      return token && !/;\s*Max-Age=0\b/i.test(value) ? this.cookieFor(token) : this.clearCookie();
    },
    /** Who is signed in. Looked up in the database on every request; activity moves the end of the session. */
    async who(token, path) {
      if (!token) return null;
      const now = Math.floor(Date.now() / 1000), key = hash(token);
      const row = await db.session(key, now);
      if (row && !QUIET.test(path) && now - (seen.get(key) || 0) > 60) {
        if (seen.size > 5000) seen.clear();
        seen.set(key, now);
        await db.prolong(key, now, now + config.idleSeconds);
      }
      return row;
    },
  };
}
module.exports = { createSessions, ENGINE_COOKIE };
