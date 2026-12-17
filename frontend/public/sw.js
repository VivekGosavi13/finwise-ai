/* FinWise AI service worker.
 * - Caches only the static app shell (HTML, hashed JS/CSS, icons) so the app opens instantly and works offline.
 * - NEVER caches /api responses: financial data must always come live from the server (and is private to the user).
 * Bump VERSION to force clients to refresh the cache. */
const VERSION = 'v1'
const SHELL = `finwise-shell-${VERSION}`
const ASSETS = `finwise-assets-${VERSION}`

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(['/', '/manifest.webmanifest', '/icon-192.png'])).then(() => self.skipWaiting()))
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => ![SHELL, ASSETS].includes(k)).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (event) => {
  const req = event.request
  const url = new URL(req.url)
  if (req.method !== 'GET' || url.origin !== self.location.origin) return // other origins (e.g. a separately hosted API) pass through
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/admin/')) return // never cache data

  if (req.mode === 'navigate') {
    // Network-first for pages so users always get the latest build; fall back to the cached shell when offline.
    event.respondWith(fetch(req).then((res) => { const copy = res.clone(); caches.open(SHELL).then((c) => c.put('/', copy)); return res }).catch(() => caches.match('/')))
    return
  }
  if (url.pathname.startsWith('/assets/') || /\.(png|svg|ico|webmanifest|woff2?)$/.test(url.pathname)) {
    // Hashed build assets are immutable: cache-first.
    event.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => { if (res.ok) { const copy = res.clone(); caches.open(ASSETS).then((c) => c.put(req, copy)) } return res })))
  }
})
