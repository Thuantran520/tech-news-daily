const CACHE_NAME = 'technewsdaily-v1';
const urlsToCache = [
  './',
  './index.html',
  './css/index.css',
  './js/index.js',
  './js/article.js'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => {
        return cache.addAll(urlsToCache);
      })
  );
});

self.addEventListener('fetch', event => {
  event.respondWith(
    caches.match(event.request)
      .then(response => {
        if (response) {
          return response;
        }
        return fetch(event.request);
      })
  );
});
