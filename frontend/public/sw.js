// MoneySmart service worker (MS-136): lets the installed app open with a bad
// or missing connection, instead of showing the browser's error page.
//
// What it does, and deliberately does not do:
//
//   * It keeps a copy of the app's own files (the page, the scripts, the
//     styles, the icons) so the app can start without the network.
//   * It never keeps anything that comes from the backend. Showing last
//     week's balance as if it were today's is worse than showing none, so
//     money always comes fresh from the server, or the page says it could
//     not be reached.
//
// Bump the version to throw away old copies after a release.
const CACHE = 'moneysmart-shell-v1'

// Take over as soon as it is installed, without waiting for every tab of the
// old version to close.
self.addEventListener('install', () => self.skipWaiting())

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) =>
        Promise.all(names.filter((name) => name !== CACHE).map((name) => caches.delete(name))),
      )
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (event) => {
  const request = event.request
  const url = new URL(request.url)

  // Only plain reads of this site's own files. Anything else (the backend on
  // another address, a POST, an /api call) goes straight to the network.
  if (request.method !== 'GET') return
  if (url.origin !== self.location.origin) return
  if (url.pathname.startsWith('/api/')) return

  // Opening the app or one of its pages: try the network first so a new
  // release is picked up, and fall back to the saved page when offline.
  // Every page of the app is the same index.html, so one copy serves all.
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone()
          caches.open(CACHE).then((cache) => cache.put('/index.html', copy))
          return response
        })
        .catch(() => caches.match('/index.html')),
    )
    return
  }

  // Scripts, styles, fonts, icons. Vite puts a fingerprint in each file name
  // (index-3f9a1c.js), so a saved copy can never be out of date: use it if
  // there is one, otherwise fetch it and save it for next time.
  event.respondWith(
    caches.match(request).then(
      (saved) =>
        saved ||
        fetch(request).then((response) => {
          if (response.ok) {
            const copy = response.clone()
            caches.open(CACHE).then((cache) => cache.put(request, copy))
          }
          return response
        }),
    ),
  )
})
