/* Be Alert service worker: the whole app works offline after the first visit.
   Pages: network first (so a new deploy shows up), cached copy when offline.
   Assets: cache first. Live data (rainfall API): network only. */
const VERSION = 'v52-2';
const CACHE = 'bealert-' + VERSION;
const SHELL = [
  './',
  'index.html',
  'map3d.html',
  'manifest.webmanifest',
  'assets/aerial.jpg',
  'assets/home.jpg',
  'assets/map.jpg',
  'assets/pace06.png',
  'assets/route_fire.jpg',
  'assets/route_school.jpg',
  'assets/route_village.jpg',
  'assets/icons.json',
  'assets/mic.json',
  'assets/title_paths.json',
  'assets/fonts/Inter.ttf',
  'assets/fonts/Hanuman.ttf',
  'assets/fonts/RobotoSlab.ttf',
  'assets/app/icon-192.png',
  'assets/app/icon-512.png',
  'assets/app/icon-180.png'
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k.startsWith('bealert-') && k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Google Fonts: serve the cached copy, refresh it in the background
  if (FONT_HOSTS.includes(url.hostname)) {
    e.respondWith(caches.open(CACHE).then(async c => {
      const hit = await c.match(req);
      const net = fetch(req).then(r => { if (r.ok || r.type === 'opaque') c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    }));
    return;
  }
  if (url.origin !== location.origin) return;   // live data (Open-Meteo) goes straight to the network

  // pages: network first, ignore the query string when falling back (?source=pwa, ?bg=...)
  if (req.mode === 'navigate' || url.pathname.endsWith('.html') || url.pathname.endsWith('/')) {
    e.respondWith(
      fetch(req).then(r => {
        if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(url.pathname.endsWith('/') ? './' : req, copy)); }
        return r;
      }).catch(async () =>
        (await caches.match(req, { ignoreSearch: true })) ||
        (await caches.match(url.pathname.endsWith('map3d.html') ? 'map3d.html' : 'index.html'))
      )
    );
    return;
  }

  // everything else: cache first
  e.respondWith(
    caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req).then(r => {
      if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return r;
    }))
  );
});
