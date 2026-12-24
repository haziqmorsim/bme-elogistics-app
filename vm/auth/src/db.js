'use strict';
const sql = require('mssql');
function createDb(config, log) {
  let pool = null, opening = null;
  const settings = {
    server: config.DB_SERVER, port: config.DB_PORT, database: config.DB_NAME, user: config.DB_USER, password: config.DB_PASSWORD, connectionTimeout: 5000, requestTimeout: 15000,
    pool: { min: 0, max: 10, idleTimeoutMillis: 60000 }, options: { encrypt: true, trustServerCertificate: true, appName: 'auth-backend', useUTC: true },
  };
  async function open() {
    if (pool && pool.connected) return pool;
    opening = opening || (async () => {
      const p = new sql.ConnectionPool(settings);
      p.on('error', (e) => log.warn({ err: e.code || e.name }, 'the database connection was lost'));
      await p.connect();
      pool = p;
      return p;
    })().finally(() => { opening = null; });
    return opening;
  }
  const bind = (request, values) => {
    for (const [k, v] of Object.entries(values)) {
      if (typeof v === 'number') request.input(k, sql.BigInt, v);
      else if (v instanceof Date) request.input(k, sql.DateTime2(3), v);
      else request.input(k, sql.NVarChar(sql.MAX), v === undefined ? null : v);
    }
    return request;
  };
  /** Rows of one statement; every value is a parameter (@name). */
  const run = async (from, text, values = {}) => (await bind(from.request(), values).query(text)).recordset || [];
  return {
    all: async (text, values) => run(await open(), text, values),
    one: async (text, values) => (await run(await open(), text, values))[0] || null,
    /** All or nothing. */
    async together(fn) {
      const t = new sql.Transaction(await open());
      await t.begin(sql.ISOLATION_LEVEL.READ_COMMITTED);
      try {
        const out = await fn({ all: (text, values) => run(t, text, values), one: async (text, values) => (await run(t, text, values))[0] || null });
        await t.commit();
        return out;
      } catch (e) {
        await t.rollback().catch(() => {});
        throw e;
      }
    },
    twice: (e) => e && (e.number === 2601 || e.number === 2627),
    async close() { const p = pool; pool = null; if (p) await p.close().catch(() => {}); },
  };
}
module.exports = { createDb };
