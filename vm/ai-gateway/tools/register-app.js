'use strict';
// node --env-file=.env tools/register-app.js <app> [--models claude-haiku-5-5,claude-sonnet-5-6] [--per-minute 60] [--at-once 8] [--max-tokens 16000] [--tokens-per-day 0]
// Adds an app, or gives it a new token (the old one stops). Writes only the token to standard output: put it in the app's .env.
const { register } = require('../src/apps');
const a = process.argv.slice(2), name = a[0];
const opt = (n) => { const i = a.indexOf('--' + n); return i > 0 ? a[i + 1] : undefined; };
const num = (n) => (opt(n) === undefined ? undefined : Number(opt(n)));
if (!name || !/^[a-z0-9-]{1,40}$/.test(name) || !process.env.APPS_FILE) { console.error('Use: node --env-file=.env tools/register-app.js <app> [--models a,b]'); process.exit(2); }
const settings = { models: opt('models') && opt('models').split(','), perMinute: num('per-minute'), atOnce: num('at-once'), maxTokens: num('max-tokens'), tokensPerDay: num('tokens-per-day') };
for (const k of Object.keys(settings)) if (settings[k] === undefined) delete settings[k];
try { process.stdout.write(register(process.env.APPS_FILE, name, settings)); } catch (e) { console.error('Not registered: ' + (e.issues ? 'not right: ' + [...new Set(e.issues.map((i) => i.path.join('.')))].join(', ') : e.message)); process.exit(3); }
