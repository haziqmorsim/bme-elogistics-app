'use strict';
// The Python program that does the work it always did (jobs, invoices, reading PDFs and scans). It is started and stopped by
// this backend, listens only on 127.0.0.1 on a free port chosen at each start, and answers only requests that carry a key
// made new at each start, so nothing else on the server can use it.
const { spawn } = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const http = require('node:http');
const net = require('node:net');
const path = require('node:path');
const readline = require('node:readline');

const HOP = new Set(['connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'proxy-connection', 'te', 'trailer', 'transfer-encoding', 'upgrade']);

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => resolve(port)); });
  });
}

function createEngine(config, log, options = {}) {
  const root = options.root || path.join(__dirname, '..');
  const own = path.join(root, 'python', 'python.exe');
  const python = options.python || process.env.ENGINE_PYTHON || (fs.existsSync(own) ? own : 'python3');
  const script = path.join(root, 'engine.py');
  const key = crypto.randomBytes(32).toString('base64url');
  const agent = new http.Agent({ keepAlive: true, maxSockets: 64, keepAliveMsecs: 5000, timeout: 0 });
  let child = null, port = 0, ready = false, stopping = false, failures = 0, timer = null;

  async function start() {
    port = await freePort();
    ready = false;
    const env = { ...process.env, ...options.env, ENGINE_PORT: String(port), ENGINE_KEY: key, ENGINE_VERSION: config.version, PYTHONUTF8: '1' };
    child = spawn(python, ['-X', 'utf8', '-u', script], { cwd: root, env, stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
    const me = child;
    me.stdin.on('error', () => {}); // stdin stays open: when this backend ends, the program sees the end of it and stops too
    for (const [stream, level] of [[me.stdout, 'info'], [me.stderr, 'warn']]) {
      readline.createInterface({ input: stream }).on('line', (line) => {
        if (!line.trim()) return;
        if (line === 'ENGINE READY') { ready = true; failures = 0; log.info({ from: 'python' }, 'the Python program is ready'); return; }
        log[level]({ from: 'python' }, line.slice(0, 4000));
      });
    }
    me.on('error', (e) => log.error({ err: e.code || e.name }, 'the Python program could not be started'));
    me.on('close', (code) => {
      if (child !== me) return;
      ready = false; child = null;
      if (stopping) return;
      const wait = Math.min(30, 2 ** Math.min(5, failures++)) * 1000;
      log.error({ code, again_in_ms: wait }, 'the Python program ended; it is started again');
      timer = setTimeout(() => { start().catch((e) => log.error({ err: e.message }, 'start')); }, wait);
    });
  }

  function stop() {
    stopping = true;
    clearTimeout(timer);
    agent.destroy();
    const me = child;
    if (!me) return Promise.resolve();
    return new Promise((resolve) => {
      const force = setTimeout(() => me.kill('SIGKILL'), 8000);
      me.once('close', () => { clearTimeout(force); resolve(); });
      me.stdin.end(); // the program finishes by itself
    });
  }

  const headersFor = (req, extra) => {
    const out = {};
    for (const [k, v] of Object.entries(req.headers)) if (!HOP.has(k) && !k.startsWith('x-engine-') && !k.startsWith('x-forwarded-') && k !== 'x-real-ip') out[k] = v;
    return { ...out, ...extra, 'x-engine-key': key };
  };

  /** Passes a request on as it is, and the answer back; `answer(headers, status)` may change the headers first. */
  function pass(req, res, { url, headers = {}, answer = (h) => h }) {
    if (!ready) return unavailable(res);
    const extra = { ...headers };
    if (req.headers['transfer-encoding'] && !req.headers['content-length']) return res.status(411).json({ error: 'The length of the request is missing' });
    const up = http.request({ host: '127.0.0.1', port, agent, method: req.method, path: url, headers: headersFor(req, extra) });
    let done = false;
    up.on('response', (r) => {
      done = true;
      const h = {};
      for (const [k, v] of Object.entries(r.headers)) if (!HOP.has(k)) h[k] = v;
      res.writeHead(r.statusCode, answer(h, r.statusCode));
      r.pipe(res);
      r.on('error', () => res.destroy());
    });
    up.on('error', (e) => {
      if (done || res.headersSent) return res.destroy();
      if (req.destroyed && !req.complete) return undefined;
      log.warn({ err: e.code || e.name }, 'the Python program did not answer');
      return unavailable(res);
    });
    res.on('close', () => { if (!res.writableFinished) up.destroy(); }); // the person closed the page
    req.pipe(up);
    return undefined;
  }

  function unavailable(res) {
    if (res.headersSent) return res.destroy();
    return res.status(503).set('Retry-After', '5').json({ error: 'The app is just starting. Please try again in a few seconds.' });
  }

  /** A question of this backend itself (JSON in, JSON out). */
  async function ask(name, body) {
    if (!ready) throw new Error('the Python program is not ready');
    const res = await fetch(`http://127.0.0.1:${port}/engine/${name}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Engine-Key': key }, body: JSON.stringify(body), signal: AbortSignal.timeout(30000),
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(d.error || 'answer ' + res.status);
    return d;
  }

  return { start, stop, pass, ask, get ready() { return ready; }, get pid() { return child && child.pid; } };
}
module.exports = { createEngine };
