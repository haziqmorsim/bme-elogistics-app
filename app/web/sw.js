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
const NEVER = /excel_unified_records\.js$/i;          // rebuilt by the server from the records: always asked for
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE && k !== ASSETS).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(() => caches.match('/offline.html')));
    return;
  }
  if (SHELL.includes(url.pathname)) {
    e.respondWith(caches.match(url.pathname).then(hit => hit || fetch(req)));
    return;
  }
  if (BUILD.indexOf('__') !== 0 && url.searchParams.has('v') && KEEP.test(url.pathname) && !NEVER.test(url.pathname)
      && !url.pathname.startsWith('/api/')) {
    e.respondWith(caches.open(ASSETS).then(c => c.match(req).then(hit => hit || fetch(req).then(res => {
      if (res.ok && res.status === 200 && res.type === 'basic' && !res.redirected
          && !/text\/html/i.test(res.headers.get('Content-Type') || '')) c.put(req, res.clone());   // never a sign-in page
      return res;
    }))));
  }
  // everything else (/api/…, files without a version) goes straight to the server as before
});
