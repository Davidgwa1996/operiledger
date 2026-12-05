const shell = 'operiledger-public-v1'
self.addEventListener('install', event => {
  event.waitUntil(caches.open(shell).then(cache => cache.addAll(['/offline.html', '/icon-192.png', '/icon-512.png'])))
})
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('operiledger-public-') && k !== shell).map(k => caches.delete(k)))))
})
self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET' || event.request.mode !== 'navigate') return
  const url = new URL(event.request.url)
  if (url.origin !== self.location.origin || url.pathname.startsWith('/api/') || url.pathname.startsWith('/health/')) return
  event.respondWith(fetch(event.request).catch(() => caches.match('/offline.html')))
})
