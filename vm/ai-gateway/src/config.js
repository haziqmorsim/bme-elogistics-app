'use strict';
const { z } = require('zod');
const empty = (v) => (v === undefined || v === '' || (typeof v === 'string' && v.startsWith('<')) ? undefined : v);
const number = (d, min, max) => z.preprocess(empty, z.coerce.number().int().min(min).max(max).default(d));
const shape = z.object({
  PORT: number(3100, 1, 65535),
  HOST: z.preprocess(empty, z.literal('127.0.0.1').default('127.0.0.1')),
  ANTHROPIC_API_KEY: z.preprocess(empty, z.string().min(20).optional()),
  // the address of Claude; anything else than Anthropic's own is only for a test on the same machine
  ANTHROPIC_BASE_URL: z.preprocess(empty, z.string().regex(/^(https:\/\/api\.anthropic\.com|http:\/\/127\.0\.0\.1:\d{1,5})$/).default('https://api.anthropic.com')),
  OUTBOUND_PROXY: z.preprocess(empty, z.string().regex(/^https?:\/\/[^\s]+$/).optional()),
  APPS_FILE: z.preprocess(empty, z.string()),
  TIMEOUT_SECONDS: number(600, 10, 1800),
  LOG_LEVEL: z.preprocess(empty, z.enum(['debug', 'info', 'warn', 'error']).default('info')),
});
function readConfig(env = process.env) {
  const got = shape.safeParse(env);
  if (!got.success) throw new Error('The .env file is not complete or not right: ' + [...new Set(got.error.issues.map((i) => i.path.join('.')))].join(', '));
  return Object.freeze({ ...got.data, version: require('../package.json').version });
}
module.exports = { readConfig };
