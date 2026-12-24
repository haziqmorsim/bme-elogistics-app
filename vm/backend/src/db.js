'use strict';
// The data layer of the Express backend: SQL Server through the mssql package. Every value is a parameter.
const sql = require('mssql');

function createDb(config, log) {
  let pool = null, opening = null;
  const settings = {
    server: config.DB_SERVER, port: config.DB_PORT, database: config.DB_NAME, user: config.DB_USER, password: config.DB_PASSWORD,
    connectionTimeout: 5000, requestTimeout: 15000,
    pool: { min: 0, max: 6, idleTimeoutMillis: 60000 },
    options: { encrypt: true, trustServerCertificate: true, appName: config.app + '-backend' }, // this server's own SQL Server, on 127.0.0.1
  };
  async function open() {
    if (pool && pool.connected) return pool;
    if (!opening) {
      opening = (async () => {
        const p = new sql.ConnectionPool(settings);
        p.on('error', (e) => log.warn({ err: e.code || e.name }, 'the database connection was lost'));
        await p.connect();
        pool = p;
        return p;
      })().finally(() => { opening = null; });
    }
    return opening;
  }
  return {
    async ok() {
      const r = await (await open()).request().query('SELECT 1 AS one');
      return r.recordset[0].one === 1;
    },
    /** The person behind a session that has not ended, or null. */
    async session(tokenHash, now) {
      const r = await (await open()).request().input('hash', sql.NVarChar(128), tokenHash).input('now', sql.BigInt, now)
        .query('SELECT u.id, s.expires_at FROM bm_sessions s JOIN bm_users u ON u.id = s.user_id WHERE s.token_hash = @hash AND s.expires_at > @now AND u.active = 1');
      const row = r.recordset[0];
      return row ? { userId: String(row.id), expiresAt: Number(row.expires_at) } : null;
    },
    async prolong(tokenHash, now, until) {
      await (await open()).request().input('hash', sql.NVarChar(128), tokenHash).input('now', sql.BigInt, now).input('until', sql.BigInt, until)
        .query('UPDATE bm_sessions SET expires_at = @until WHERE token_hash = @hash AND expires_at > @now');
    },
    async close() { const p = pool; pool = null; if (p) await p.close().catch(() => {}); },
  };
}
module.exports = { createDb };
