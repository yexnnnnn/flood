// Service worker: the whole booklet works offline after the first visit.
// Bump VERSION whenever any file changes so phones pick up the update.
const VERSION = 'uphills-1';
const SHELL = ['./', 'index.html', 'main.js', 'style.css', 'manifest.webmanifest',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png'];
const PAGES = [
  'pages/p01.jpg',
  'pages/p02.jpg',
  'pages/p03.jpg',
  'pages/p04.jpg',
  'pages/p05.jpg',
  'pages/p06.jpg',
  'pages/p07.jpg',
  'pages/p08.jpg',
  'pages/p09.jpg',
  'pages/p10.jpg',
  'pages/p11.jpg',
  'pages/p12.jpg',
  'pages/p13.jpg',
  'pages/p14.jpg',
  'pages/p15.jpg',
  'pages/p16.jpg',
  'pages/p17.jpg',
  'pages/p18.jpg',
  'pages/p19.jpg',
  'pages/p20.jpg',
  'pages/p21.jpg',
  'pages/p22.jpg',
  'pages/p23.jpg',
  'pages/p24.jpg'
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll([...SHELL, ...PAGES])).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

// app shell: network first so updates show up, cache when offline
// page images: cache first, they never change within a VERSION
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  if (/\/pages\/p\d+\.jpg$/.test(new URL(req.url).pathname)) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      const copy = res.clone();
      caches.open(VERSION).then((c) => c.put(req, copy));
      return res;
    })));
    return;
  }
  e.respondWith(fetch(req).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
    return res;
  }).catch(() => caches.match(req, { ignoreSearch: true }).then((hit) => hit || caches.match('index.html'))));
});
