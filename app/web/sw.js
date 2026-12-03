/* 1C32 · BoilerMech app service worker.
   Company data is never stored on the phone: pages and /api/ answers always come from the server.
   Only the app icon and a small "no connection" page are kept, so the installed app opens with a clear
   message instead of a browser error when the phone is offline. */
const CACHE = 'bm-shell-1C32';
const SHELL = ['/offline.html', '/app-icon-192.png', '/app-icon-512.png', '/favicon.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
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
  }
  // everything else (scripts, styles, /api/…) goes straight to the server as before
});
