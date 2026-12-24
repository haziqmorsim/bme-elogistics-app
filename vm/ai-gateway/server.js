'use strict';
// The AI gateway of the AutoPro VM. Started by the Windows service ai-gateway:  node --env-file=.env server.js
const pino = require('pino');
const { readConfig } = require('./src/config');
const { createApps } = require('./src/apps');
const { createApp } = require('./src/app');

let config;
try { config = readConfig(); } catch (e) { pino().fatal(e.message); process.exit(2); }
const log = pino({ level: config.LOG_LEVEL, base: undefined });
const apps = createApps(config.APPS_FILE, log);
const server = createApp({ config, log, apps }).listen(config.PORT, '127.0.0.1', () => log.info({ version: config.version, port: config.PORT, apps: apps.count(), key: config.ANTHROPIC_API_KEY ? 'set' : 'missing', proxy: Boolean(config.OUTBOUND_PROXY) }, 'the AI gateway listens on 127.0.0.1'));
server.requestTimeout = 0;
server.on('error', (e) => { log.fatal(e.code === 'EADDRINUSE' ? `Port ${config.PORT} is already in use on this server` : e.message); process.exit(2); });
const end = () => { server.close(() => process.exit(0)); server.closeIdleConnections(); setTimeout(() => process.exit(0), 10000).unref(); };
for (const s of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.on(s, end);
