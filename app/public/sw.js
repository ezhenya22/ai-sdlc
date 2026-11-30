// Minimal service worker so the app is installable (PRD: installable web app, ADR-008).
// Network first: rooms and trips are live data, so nothing is served stale; the shell falls back to the cache offline.
const CACHE = 'travel-shell-v1';
self.addEventListener('install', (e) => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['./']))); });
self.addEventListener('activate', (e) => { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== self.location.origin) return;
  e.respondWith(fetch(req).then((res) => {
    if (res.ok && req.mode === 'navigate') { const copy = res.clone(); caches.open(CACHE).then((c) => c.put('./', copy)); }
    return res;
  }).catch(() => caches.match(req).then((r) => r || caches.match('./'))));
});
