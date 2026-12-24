'use strict';
// BoilerMech Logistics backend. Started by the Windows service elogistic-backend:  node --env-file=.env server.js
const pino = require('pino');
const { readConfig } = require('./src/config');
const { createDb } = require('./src/db');
const { createSessions } = require('./src/sessions');
const { createLoginService } = require('./src/loginService');
const { createEngine } = require('./src/engine');
const { createApp } = require('./src/app');

async function main() {
  const boot = pino();
  let config;
  try { config = readConfig(); } catch (e) { boot.fatal(e.message); process.exitCode = 2; return; }
  const log = pino({ level: config.LOG_LEVEL, base: undefined });
  const db = createDb(config, log);
  const engine = createEngine(config, log);
  const app = createApp({ config, log, db, sessions: createSessions(config, db), login: createLoginService(config), engine });
  const server = app.listen(config.PORT, '127.0.0.1');
  server.on('error', (e) => {
    log.fatal(e.code === 'EADDRINUSE' ? `Port ${config.PORT} is already in use on this server` : e.message);
    process.exit(2);
  });
  server.on('listening', () => {
    log.info({ version: config.version, port: config.PORT, path: config.BASE_PATH, login: config.LOGIN_MODE }, 'elogistic-backend listens on 127.0.0.1');
    engine.start().catch((e) => log.fatal({ err: e.message }, 'the Python program could not be started'));
  });
  server.requestTimeout = 0; // a long scan is read for minutes; IIS has its own limit
  let ending = false;
  const end = async () => {
    if (ending) return;
    ending = true;
    log.info('stopping');
    server.close();
    server.closeIdleConnections();
    await Promise.race([engine.stop(), new Promise((r) => { setTimeout(r, 10000); })]);
    await db.close();
    process.exit(0);
  };
  for (const s of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.on(s, end);
}
main();
