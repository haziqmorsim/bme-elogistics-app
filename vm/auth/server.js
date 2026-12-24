'use strict';
// The shared login service of the AutoPro VM. Started by the Windows service auth-backend:  node --env-file=.env server.js
const pino = require('pino');
const { readConfig } = require('./src/config');
const { createDb } = require('./src/db');
const { createMail } = require('./src/mail');
const { createAccounts } = require('./src/accounts');
const { createApp } = require('./src/app');

async function main() {
  let config;
  try { config = readConfig(); } catch (e) { pino().fatal(e.message); process.exitCode = 2; return; }
  const log = pino({ level: config.LOG_LEVEL, base: undefined });
  const db = createDb(config, log);
  const accounts = createAccounts({ db, mail: createMail(config, log), log, config });
  const wrap = () => accounts.wrapCopied().catch((e) => { log.warn({ err: e.code || e.name }, 'the database does not answer yet'); setTimeout(wrap, 15000).unref(); });
  wrap();
  const server = createApp({ config, log, accounts }).listen(config.PORT, '127.0.0.1', () => log.info({ version: config.version, port: config.PORT, mail: accounts.mailReady }, 'the login service listens on 127.0.0.1'));
  server.on('error', (e) => { log.fatal(e.code === 'EADDRINUSE' ? `Port ${config.PORT} is already in use on this server` : e.message); process.exit(2); });
  const end = () => { server.close(async () => { await db.close(); process.exit(0); }); server.closeIdleConnections(); setTimeout(() => process.exit(0), 8000).unref(); };
  for (const s of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.on(s, end);
}
main();
