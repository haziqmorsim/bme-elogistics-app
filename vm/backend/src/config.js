'use strict';
// The settings, checked once at the start. They come from .env (node --env-file=.env server.js), which exists only on the VM.
const { z } = require('zod');

const placeholder = (v) => typeof v === 'string' && v.startsWith('<');
const empty = (v) => (v === undefined || v === '' || placeholder(v) ? undefined : v);
const text = z.preprocess(empty, z.string());
const optional = z.preprocess(empty, z.string().optional());
const number = (d, min, max) => {
  const n = z.coerce.number().int().min(min).max(max);
  return z.preprocess(empty, d === undefined ? n : n.default(d));
};

const shape = z.object({
  PORT: number(undefined, 1, 65535),
  HOST: z.preprocess(empty, z.literal('127.0.0.1').default('127.0.0.1')),
  BASE_PATH: z.preprocess(empty, z.string().regex(/^\/[a-z0-9-]{1,40}$/)),
  PUBLIC_ORIGIN: z.preprocess(empty, z.string().regex(/^https?:\/\/[A-Za-z0-9.:-]+$/).default('https://autopro.boilermech.com')),
  DB_SERVER: z.preprocess(empty, z.enum(['127.0.0.1', 'localhost']).default('127.0.0.1')),
  DB_PORT: number(1433, 1, 65535),
  DB_NAME: text,
  DB_USER: text,
  DB_PASSWORD: text,
  SESSION_COOKIE_NAME: optional,
  SESSION_SECRET: z.preprocess(empty, z.string().min(32)),
  SESSION_IDLE_MINUTES: number(30, 5, 1440),
  LOGIN_MODE: z.preprocess(empty, z.enum(['own', 'shared']).default('shared')),
  AUTH_SERVICE_URL: z.preprocess(empty, z.string().regex(/^http:\/\/(127\.0\.0\.1|localhost):\d{1,5}$/).default('http://127.0.0.1:3090')),
  AUTH_SERVICE_TOKEN: optional,
  DATA_DIR: text,
  LOG_LEVEL: z.preprocess(empty, z.enum(['debug', 'info', 'warn', 'error']).default('info')),
}).superRefine((c, ctx) => {
  if (c.LOGIN_MODE === 'shared' && !c.AUTH_SERVICE_TOKEN) ctx.addIssue({ code: 'custom', path: ['AUTH_SERVICE_TOKEN'], message: 'needed with LOGIN_MODE=shared' });
});

function readConfig(env = process.env) {
  const got = shape.safeParse(env);
  if (!got.success) {
    // names and reasons only: a value may be a password
    const names = [...new Set(got.error.issues.map((i) => i.path.join('.')))];
    throw new Error('The .env file is not complete or not right: ' + names.join(', '));
  }
  const c = got.data;
  c.app = c.BASE_PATH.slice(1);
  c.cookie = c.SESSION_COOKIE_NAME || c.app + '_session';
  c.idleSeconds = c.SESSION_IDLE_MINUTES * 60;
  c.secure = c.PUBLIC_ORIGIN.startsWith('https:');
  c.version = require('../package.json').version;
  return Object.freeze(c);
}

module.exports = { readConfig };
