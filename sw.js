// Page and data: network first, saved copy when offline. Fonts and images: saved copy at once, refreshed in the background.
const CACHE = 'bluebird-10';
self.addEventListener('install', e => (self.skipWaiting(), e.waitUntil(
  caches.open(CACHE).then(c => c.addAll(['./', 'resorts.json', 'cities.json', 'drive.json', 'lifts.json', 'fonts/anton.woff2', 'fonts/intertight.woff2', 'img/p-cervinia.jpg', 'img/p-lathuile.jpg', 'img/p-livigno.jpg', 'img/p-bormio.jpg', 'img/p-gardena.jpg', 'img/map.jpg', 'img/map-d.jpg', 'img/p-cervinia-d.jpg', 'img/p-lathuile-d.jpg', 'img/p-livigno-d.jpg', 'img/p-bormio-d.jpg', 'img/p-gardena-d.jpg', 'snow.jpg'])))));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n !== CACHE).map(n => caches.delete(n)))).then(() => self.clients.claim()))); // drop old caches, take over open tabs
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.search) return; // ?query = forced fresh read (Update button)
  const net = caches.open(CACHE).then(c => fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; }));
  e.waitUntil(net.catch(() => {})); // called during dispatch: older WebKit throws if it comes after an await
  if (e.request.mode === 'navigate' || u.pathname.endsWith('.json')) e.respondWith(net.catch(() => caches.match(e.request))); // fresh lift counts and page when online
  else e.respondWith(caches.match(e.request).then(hit => hit || net));
});
