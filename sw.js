// Page and data: network first, saved copy if offline or slow (page 4 s, data 1.5 s). Fonts and images: saved copy, fetched once on a miss (a new CACHE refreshes them).
const CACHE = 'bluebird-61';
self.addEventListener('install', e => (self.skipWaiting(), e.waitUntil(
  caches.open(CACHE).then(c => c.addAll(['./', 'resorts.json', 'cities.json', 'drive.json', 'lifts.json', 'route.json', 'img/map.jpg', 'img/map-d.jpg', 'fonts/anton.woff2', 'fonts/intertight.woff2'])))));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n !== CACHE).map(n => caches.delete(n)))).then(() => self.clients.claim()))); // drop old caches, take over open tabs
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || (u.search && e.request.mode !== 'navigate')) return; // ?query = forced fresh read (Update button); a page link with ?utm still works offline
  const net = () => caches.open(CACHE).then(c => fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; }));
  if (e.request.mode === 'navigate' || u.pathname.endsWith('.json')) {
    const n = net(); e.waitUntil(n.catch(() => {})); // called during dispatch: older WebKit throws if it comes after an await
    e.respondWith(Promise.race([n.then(r => r.ok ? r : Promise.reject()), new Promise((_, no) => setTimeout(no, e.request.mode === 'navigate' ? 4000 : 1500))])
      .catch(() => caches.match(e.request, { ignoreSearch: e.request.mode === 'navigate' }).then(hit => hit || n))); // weak signal or 5xx: saved copy; nothing saved: wait for the network
  } else e.respondWith(caches.match(e.request).then(hit => hit || net()));
});
