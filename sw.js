// Opens without signal: serve the saved copy at once, refresh it in the background.
const CACHE = 'bluebird-2';
self.addEventListener('install', e => e.waitUntil(
  caches.open(CACHE).then(c => c.addAll(['./', 'resorts.json', 'cities.json', 'drive.json', 'lifts.json', 'fonts/anton.woff2', 'fonts/intertight.woff2', 'img/p-cervinia.jpg', 'img/map.jpg']))));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin || new URL(e.request.url).search) return; // ?query = forced fresh read (Update button)
  e.respondWith((async () => {
    const c = await caches.open(CACHE), hit = await c.match(e.request);
    const net = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; });
    if (!hit) return net;
    e.waitUntil(net.catch(() => {}));
    return hit;
  })());
});
