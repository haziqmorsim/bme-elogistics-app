/* 1C32 · BoilerMech app service worker. 1C39: also keeps the app's own scripts and styles.
   Company data is never stored on the phone or the PC: pages and /api/ answers always come from the server.
   Kept: the app icon, a small "no connection" page, and — per build — the versioned scripts, styles, pictures and the
   map / place lists (files asked for with "?v=…"). They are the same for everyone and change only with a new build;
   the server gives each build its own name below, so a new deployment drops the old files at once.
   Why: on the cloud host every file request starts (and keeps running) a billed server; served from here a page
   load costs one request for the page itself instead of a hundred. */
const BUILD = '__BM_BUILD__';
const CACHE = 'bm-shell-1C32';
const ASSETS = 'bm-assets-' + BUILD;
const SHELL = ['/offline.html', '/app-icon-192.png', '/app-icon-512.png', '/favicon.png'];
const KEEP = /\.(?:js|css|png|jpe?g|svg|webp|woff2?)$/i;
// rebuilt by the server from the records, or company data (1C58: bm_company_data.js was kept here by mistake — a copy
// from a moment the server had no data hid the fee ledger until the next build): always asked for, never kept
const NEVER = /(?:excel_unified_records|bm_company_data)\.js$/i;
// 1C55: files named by their content ("?v=….h1a2b3c4d", see server.py hash_asset_refs) stay across deployments —
// a new build downloads only what changed. The rest stays per build as before.
const HASHED = 'bm-assets-hashed';
const IS_HASHED = /(?:^|\.)h[0-9a-f]{8}$/;
const HASHED_MAX = 600;
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE && k !== ASSETS && k !== HASHED).map(k => caches.delete(k))))
    // 1C58: drop any company-data copy an older version kept
    .then(() => Promise.all([ASSETS, HASHED].map(n => caches.open(n).then(c => c.keys().then(ks => Promise.all(
      ks.filter(r => NEVER.test(new URL(r.url).pathname)).map(r => c.delete(r))))))))
    .then(() => self.clients.claim()));
});
// 1C56 · one request at a time to the server. On the cloud host every request that arrives while the server is busy
// starts ANOTHER server copy (2 GB each), and every copy stays billed for 5 more minutes after its last request
// (Vercel "Fluid Provisioned Memory"). A page that asked for 10 things at once started up to 10 copies. Here this
// browser's reads go one after another (all tabs and frames together), so one warm copy answers them all; a page
// first, then the rest in order. Sends (POST, uploads, Ask AI) are not held back. A read that takes longer than
// 20 s no longer holds the others.
const lane = { busy: 0, queue: [] };
const LANE_MAX = 1;
function laneNext() {
  while (lane.busy < LANE_MAX && lane.queue.length) {
    const job = lane.queue.shift();
    lane.busy++;
    let done = false;
    const release = () => { if (!done) { done = true; lane.busy--; laneNext(); } };
    const guard = setTimeout(release, 20000);
    job.run().then(r => { clearTimeout(guard); release(); job.ok(r); }, err => { clearTimeout(guard); release(); job.bad(err); });
  }
}
function viaLane(run, first) {
  return new Promise((ok, bad) => { const job = { run, ok, bad }; if (first) lane.queue.unshift(job); else lane.queue.push(job); laneNext(); });
}
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    e.respondWith(viaLane(() => fetch(req), true).catch(() => caches.match('/offline.html')));
    return;
  }
  if (SHELL.includes(url.pathname)) {
    e.respondWith(caches.match(url.pathname).then(hit => hit || fetch(req)));
    return;
  }
  if (BUILD.indexOf('__') !== 0 && url.searchParams.has('v') && KEEP.test(url.pathname) && !NEVER.test(url.pathname)
      && !url.pathname.startsWith('/api/')) {
    const hashed = IS_HASHED.test(url.searchParams.get('v') || '');
    // 1C87: a file without its content in the name is asked again of the server (not the browser's own copy, which can
    // still hold the previous build's file under the same name) the first time this build keeps it
    e.respondWith(caches.open(hashed ? HASHED : ASSETS).then(c => c.match(req).then(hit => hit || viaLane(() => fetch(hashed ? req : new Request(req, { cache: 'no-cache' }))).then(res => {
      if (res.ok && res.status === 200 && res.type === 'basic' && !res.redirected
          && !/text\/html/i.test(res.headers.get('Content-Type') || '')) {   // never a sign-in page
        c.put(req, res.clone());
        if (hashed) c.keys().then(k => { if (k.length > HASHED_MAX) k.slice(0, k.length - HASHED_MAX + 100).forEach(r => c.delete(r)); }).catch(() => {});
      }
      return res;
    }))));
  }
  // everything else (/api/… reads, files without a version): to the server, one at a time
  if (url.pathname === '/sw.js') return;
  e.respondWith(viaLane(() => fetch(req)));
});
