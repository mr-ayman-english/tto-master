// TTO Master service worker: everything the book needs is cached on the first visit.
const CACHE = 'tto-v21';
const FILES = ["index.html", "app.js", "app.css", "books.js", "workbook/wb.js", "workbook/wb.css", "workbook/img/ooka.png", "pdfjs/pdf.js", "pdfjs/pdf.worker.js"];
self.addEventListener('install', function (e) {
  e.waitUntil((async function () {
    const cache = await caches.open(CACHE);
    const missing = [];
    let done = 0;
    for (const f of FILES) {
      try {
        const hit = await cache.match(f, {ignoreSearch: true});
        if (!hit) await cache.add(new Request(f, {cache: 'reload'}));
      } catch (err) { missing.push(f); }
      done++;
      const clients = await self.clients.matchAll({type: 'window', includeUncontrolled: true});
      clients.forEach(function (c) { c.postMessage({type: 'progress', done: done, total: FILES.length}); });
    }
    // A file the network dropped on the first pass is retried here, so a single failure
    // cannot leave the app with no book (or no audio) and no second chance.
    for (const f of missing) {
      try { await cache.add(new Request(f, {cache: 'reload'})); } catch (err) {}
    }
    self.skipWaiting();
  })());
});
self.addEventListener('activate', function (e) {
  e.waitUntil((async function () {
    const keys = await caches.keys();
    await Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
    self.clients.claim();
    // Quietly top up anything still missing from the cache on later visits.
    (async function () {
      const cache = await caches.open(CACHE);
      for (const f of FILES) {
        const hit = await cache.match(f, {ignoreSearch: true});
        if (!hit) { try { await cache.add(new Request(f, {cache: 'reload'})); } catch (e) {} }
      }
    })();
  })());
});
// Code, pages and the workbook data go to the network first so a new build actually arrives;
// pictures, audio and the PDF come from the cache first so they work with no connection at all.
function isCode(url) {
  // A navigation has no file extension (/, /?cb=12), and it must never be served from the
  // cache first: the page carries the version of every asset the app then asks for.
  return /\.(js|css|html|json)(\?|$)/.test(url) || url.indexOf('manifest.webmanifest') >= 0;
}

// PDF.js asks for byte ranges. A cached whole file has to answer with a real 206,
// or the reader adds the chunks together, sees a file twice its size and refuses to open it.
async function rangeResponse(req) {
  const cached = await caches.match(req.url.split('?')[0], {ignoreSearch: true});
  if (!cached) return fetch(req);
  const buf = await cached.arrayBuffer();
  const m = /bytes=(\d+)-(\d*)/.exec(req.headers.get('range') || '');
  if (!m) return cached;
  let start = parseInt(m[1], 10);
  let end = m[2] ? parseInt(m[2], 10) : buf.byteLength - 1;
  if (end >= buf.byteLength) end = buf.byteLength - 1;
  return new Response(buf.slice(start, end + 1), {
    status: 206, statusText: 'Partial Content',
    headers: {'Content-Type': 'application/pdf', 'Accept-Ranges': 'bytes',
      'Content-Range': 'bytes ' + start + '-' + end + '/' + buf.byteLength,
      'Content-Length': String(end - start + 1)}
  });
}
// A book the reader asks to keep offline: the page sends its file list, the worker fetches
// each file into the cache and reports how far it has got. Dropping it deletes those entries
// and leaves everything else alone.
self.addEventListener('message', function (e) {
  const d = e.data || {};
  if (d.type === 'tto-cache' && d.files && d.files.length) {
    e.waitUntil((async function () {
      const cache = await caches.open(CACHE);
      let done = 0;
      for (const f of d.files) {
        try {
          const hit = await cache.match(f, {ignoreSearch: true});
          if (!hit) await cache.add(new Request(f, {cache: 'reload'}));
        } catch (err) { /* a file the network dropped is reported by the count, not thrown */ }
        done++;
        const clients = await self.clients.matchAll({type: 'window', includeUncontrolled: true});
        clients.forEach(function (c) { c.postMessage({type: 'tto-progress', id: d.id, done: done, total: d.files.length}); });
      }
      const clients = await self.clients.matchAll({type: 'window', includeUncontrolled: true});
      clients.forEach(function (c) { c.postMessage({type: 'tto-cached', id: d.id, total: d.files.length}); });
    })());
  }
  if (d.type === 'tto-drop' && d.files && d.files.length) {
    e.waitUntil((async function () {
      const cache = await caches.open(CACHE);
      for (const f of d.files) {
        try { await cache.delete(f, {ignoreSearch: true}); } catch (err) {}
      }
      const clients = await self.clients.matchAll({type: 'window', includeUncontrolled: true});
      clients.forEach(function (c) { c.postMessage({type: 'tto-dropped', id: d.id}); });
    })());
  }
});

self.addEventListener('fetch', function (e) {
  if (e.request.method !== 'GET') return;
  const url = e.request.url;
  if (e.request.headers.get('range')) { e.respondWith(rangeResponse(e.request)); return; }
  if (e.request.mode === 'navigate' || isCode(url)) {
    e.respondWith(fetch(e.request, {cache: 'reload'}).then(function (resp) {
      const copy = resp.clone();
      caches.open(CACHE).then(function (c) { c.put(e.request, copy); });
      return resp;
    }).catch(function () {
      return caches.match(e.request).then(function (r) { return r || caches.match(e.request, {ignoreSearch: true}); });
    }));
    return;
  }
  e.respondWith(caches.match(e.request, {ignoreSearch: true}).then(function (r) {
    return r || fetch(e.request).then(function (resp) {
      const copy = resp.clone();
      caches.open(CACHE).then(function (c) { c.put(e.request, copy); });
      return resp;
    }).catch(function () { return r; });
  }));
});
