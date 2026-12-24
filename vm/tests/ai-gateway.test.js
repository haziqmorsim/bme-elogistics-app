'use strict';
// node --test vm/tests/ai-gateway.test.js     The AI gateway with a stand-in for Claude on this machine. Nothing goes out.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');
const B = path.join(__dirname, '..', 'ai-gateway');
const { readConfig } = require(B + '/src/config');
const { createApps, register } = require(B + '/src/apps');
const { createApp } = require(B + '/src/app');

test('settings', () => {
  assert.throws(() => readConfig({ APPS_FILE: 'x', ANTHROPIC_BASE_URL: 'https://example.com' }));
  assert.throws(() => readConfig({ APPS_FILE: 'x', HOST: '0.0.0.0' }));
  assert.strictEqual(readConfig({ APPS_FILE: 'x', ANTHROPIC_API_KEY: '<CLAUDE_API_KEY>' }).ANTHROPIC_API_KEY, undefined);
});

test('the gateway', async (t) => {
  const seen = [];
  let answer = {}, status = 200, hold = 0, head = {};
  const usual = () => ({ id: 'm1', type: 'message', role: 'assistant', model: 'claude-haiku-5-5', content: [{ type: 'text', text: 'SECRET ANSWER', citations: null }], stop_reason: 'end_turn', stop_sequence: null, usage: { input_tokens: 10, output_tokens: 5, service_tier: 'standard' }, extra: 1 });
  const claude = http.createServer((req, res) => {
    let b = '';
    req.on('data', (d) => { b += d; }).on('end', () => { seen.push({ h: req.headers, b: JSON.parse(b) }); setTimeout(() => { res.writeHead(status, { 'content-type': 'application/json', ...head }); res.end(typeof answer === 'string' ? answer : JSON.stringify(answer)); }, hold); });
  });
  await new Promise((r) => { claude.listen(0, '127.0.0.1', r); });
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'gw-')), 'apps.json');
  const token = register(file, 'app1', { models: ['claude-haiku-5-5', 'claude-sonnet-5-6'], perMinute: 12, atOnce: 2, maxTokens: 1000 });
  assert.ok(!fs.readFileSync(file, 'utf8').includes(token), 'only a hash is kept');
  const lines = [], log = require(B + '/node_modules/pino')({ level: 'debug' }, { write: (s) => lines.push(s) });
  const start = (env, apps) => new Promise((ok) => { const s = createApp({ config: readConfig({ APPS_FILE: file, ANTHROPIC_API_KEY: 'sk-test-key-0123456789', ANTHROPIC_BASE_URL: 'http://127.0.0.1:' + claude.address().port, ...env }), log, apps }).listen(0, '127.0.0.1', () => ok(s)); });
  const apps = createApps(file, log), s = await start({}, apps), none = await start({ ANTHROPIC_API_KEY: '' }, apps);
  t.after(() => { for (const x of [s, none, claude]) { x.close(); x.closeAllConnections(); } });
  const ask = async (b, o = {}) => { const r = await fetch(`http://127.0.0.1:${(o.server || s).address().port}${o.path || '/v1/messages'}`, { method: o.method || 'POST', signal: o.signal, headers: { authorization: 'Bearer ' + (o.token || token), 'content-type': 'application/json', ...o.h }, body: b && JSON.stringify(b) }); return { s: r.status, h: r.headers, d: await r.json() }; };
  const q = { model: 'claude-haiku-5-5', max_tokens: 16000, messages: [{ role: 'user', content: 'SECRET QUESTION' }] };

  let r = await ask(null, { method: 'GET', path: '/health' });
  assert.deepStrictEqual([r.s, r.d.status, r.d.apps, seen.length], [200, 'ok', 1, 0], 'health never asks Claude');
  assert.strictEqual((await ask(null, { method: 'GET', path: '/health', server: none })).s, 503);
  assert.strictEqual((await ask(q, { server: none })).s, 503);
  assert.strictEqual((await ask(q, { token: 'x'.repeat(43) })).s, 401);
  assert.strictEqual((await ask(q, { h: { 'x-forwarded-for': '10.0.0.5' } })).s, 404, 'not through IIS');

  answer = usual();
  r = await ask({ ...q, metadata: { user_id: 'mei@example.com' }, output_config: { effort: 'low' }, system: [{ type: 'text', text: 'S', cache_control: { type: 'ephemeral' } }],
    tools: [{ name: 'find', description: 'd', input_schema: { type: 'object' }, cache_control: { type: 'ephemeral' } }], tool_choice: { type: 'none' },
    messages: [{ role: 'user', content: [{ type: 'image', source: { type: 'base64', media_type: 'image/png', data: 'AAAA' } }, { type: 'text', text: 'x', other: 1 }] }, { role: 'assistant', content: [{ type: 'tool_use', id: 't', name: 'find', input: { a: 1 } }] }, { role: 'user', content: [{ type: 'tool_result', tool_use_id: 't', content: 'ok' }] }] });
  assert.deepStrictEqual([r.s, Object.keys(r.d).sort().join(), r.d.content], [200, 'content,id,model,role,stop_reason,stop_sequence,type,usage', [{ type: 'text', text: 'SECRET ANSWER' }]], 'only what is expected comes back');
  const sent = seen.at(-1);
  assert.deepStrictEqual([sent.h['x-api-key'], sent.h.authorization, sent.h['anthropic-version'], sent.b.max_tokens, sent.b.metadata, sent.b.messages[0].content[1].other, sent.b.tools[0].name], ['sk-test-key-0123456789', undefined, '2023-06-01', 1000, undefined, undefined, 'find'], 'only allowed fields go out');

  const n = seen.length;
  for (const [name, change, want] of [['another model', { model: 'claude-other-9' }, 403], ['a web tool', { tools: [{ type: 'web_search_20250305', name: 'web_search' }] }, 400], ['a picture from an address', { messages: [{ role: 'user', content: [{ type: 'image', source: { type: 'url', url: 'http://10.0.0.1/x' } }] }] }, 400],
    ['a stream', { stream: true }, 400], ['no message', { messages: [] }, 400]]) {
    r = await ask({ ...q, ...change });
    assert.strictEqual(r.s, want, name);
    if (name === 'a web tool') assert.match(r.d.error.message, /tools/);
  }
  assert.strictEqual(seen.length, n, 'none of these reached Claude');

  const fresh = register(file, 'app1', { perMinute: 100 }); // a new token; the limits set before stay
  fs.utimesSync(file, new Date(), new Date(Date.now() + 5000));
  assert.strictEqual((await ask(q)).s, 401, 'the old token stopped without a restart');
  const ask2 = (b, o = {}) => ask(b, { token: fresh, ...o });
  status = 529; answer = { type: 'error', error: { type: 'overloaded_error', message: 'Overloaded' } }; head = { 'retry-after': '7' };
  r = await ask2(q);
  assert.deepStrictEqual([r.s, r.d.error.type, r.h.get('retry-after')], [529, 'overloaded_error', '7']);
  status = 401; head = {};
  assert.strictEqual((await ask2(q)).s, 502, "the gateway's key is not the app's business");
  status = 200;
  for (const bad of ['<html>', '{"type":"message"}', { ...usual(), content: [{ type: 'surprise' }] }]) { answer = bad; assert.strictEqual((await ask2(q)).s, 502); }
  answer = usual(); hold = 300;
  const many = await Promise.all([1, 2, 3, 4].map(() => ask2(q)));
  assert.deepStrictEqual(many.map((x) => x.s).sort(), [200, 200, 429, 429], 'two at once');
  const c = new AbortController();
  setTimeout(() => c.abort(), 50);
  await assert.rejects(ask2(q, { signal: c.signal }));
  await new Promise((ok) => { setTimeout(ok, 100); });
  hold = 0;
  assert.strictEqual((await ask2(q)).s, 200, 'a page that was closed gives its place back');
  register(file, 'app2', { models: ['claude-haiku-5-5'], perMinute: 2 });
  const third = register(file, 'app2', { tokensPerDay: 20 });
  fs.utimesSync(file, new Date(), new Date(Date.now() + 9000));
  assert.deepStrictEqual([(await ask(q, { token: third })).s, (await ask(q, { token: third })).s, (await ask(q, { token: third })).d.error.message], [200, 200, 'Too many questions in one minute for this app']);
  claude.close(); claude.closeAllConnections();
  assert.strictEqual((await ask2(q)).s, 502);

  const all = lines.join('');
  for (const x of ['SECRET', token, fresh, 'sk-test-key', 'mei@example.com']) assert.ok(!all.includes(x), 'in the log: ' + x);
  assert.ok(/"app":"app1","model":"claude-haiku-5-5","in":10,"out":5/.test(all), 'who, which model, how much');
});
