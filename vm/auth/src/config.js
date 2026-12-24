'use strict';
const { z } = require('zod');
const empty = (v) => (v === undefined || v === '' || (typeof v === 'string' && v.startsWith('<')) ? undefined : v);
const text = z.preprocess(empty, z.string());
const number = (d, min, max) => z.preprocess(empty, z.coerce.number().int().min(min).max(max).default(d));
const shape = z.object({
  PORT: number(3090, 1, 65535),
  HOST: z.preprocess(empty, z.literal('127.0.0.1').default('127.0.0.1')),
  PUBLIC_ORIGIN: z.preprocess(empty, z.string().regex(/^https?:\/\/[A-Za-z0-9.:-]+$/).default('https://autopro.boilermech.com')),
  DB_SERVER: z.preprocess(empty, z.enum(['127.0.0.1', 'localhost']).default('127.0.0.1')),
  DB_PORT: number(1433, 1, 65535),
  DB_NAME: z.preprocess(empty, z.string().default('auth_db')),
  DB_USER: z.preprocess(empty, z.string().default('auth_user')),
  DB_PASSWORD: text,
  ADMIN_PASSWORD_HASH: z.preprocess(empty, z.string().startsWith('$argon2id$')),
  ADMIN_SESSION_MINUTES: number(20, 5, 480),
  SMTP_HOST: z.preprocess(empty, z.string().optional()),
  SMTP_PORT: number(25, 1, 65535),
  SMTP_FROM: z.preprocess(empty, z.string().default('autopro@boilermech.com')),
  LOG_LEVEL: z.preprocess(empty, z.enum(['debug', 'info', 'warn', 'error']).default('info')),
});
function readConfig(env = process.env) {
  const got = shape.safeParse(env);
  if (!got.success) throw new Error('The .env file is not complete or not right: ' + [...new Set(got.error.issues.map((i) => i.path.join('.')))].join(', '));
  return Object.freeze({ ...got.data, version: require('../package.json').version });
}
module.exports = { readConfig };
