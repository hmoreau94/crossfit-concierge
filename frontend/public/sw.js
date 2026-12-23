// Offline support: the app shell is cached, API reads fall back to the last answer. Writes are never cached.
const SHELL = "shell-v1";
const DATA = "data-v3"; // v3: /api/pause and /api/week changed shape (away dates); v2: dropped answers cached before account data was kept out
// Who the data belongs to is not part of the URL, so these are never cached (one phone can hold several accounts).
const NEVER_CACHE = ["/api/session", "/api/admin/", "/api/me", "/api/pause/preview", "/api/invites/", "/api/login", "/api/logout"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(["/", "/manifest.webmanifest"])));
  // No skipWaiting here: the page offers "Update" and sends SKIP_WAITING when the user agrees.
});

self.addEventListener("message", (e) => {
  if (e.data === "SKIP_WAITING") self.skipWaiting();
  if (e.data === "CLEAR_DATA") e.waitUntil(caches.delete(DATA));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => ![SHELL, DATA].includes(k)).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/calendar/")) return;
  if (url.pathname.startsWith("/api/")) {
    // Network first; the last good answer when offline. The page tells the user the data is old.
    e.respondWith(
      fetch(req).then((res) => {
        if (res.ok && !NEVER_CACHE.some((p) => url.pathname.startsWith(p))) {
          const copy = res.clone();
          caches.open(DATA).then((c) => c.put(req, copy));
        }
        return res;
      }).catch(() => caches.match(req).then((hit) => hit || new Response(JSON.stringify({ error: { code: "offline", title: "You’re offline", message: "Nothing saved yet." } }), { status: 503, headers: { "content-type": "application/json" } }))),
    );
    return;
  }
  // App shell and hashed assets: cache first, refresh in the background.
  e.respondWith(
    caches.match(req).then((hit) => {
      const net = fetch(req).then((res) => {
        if (res.ok) caches.open(SHELL).then((c) => c.put(req, res.clone()));
        return res;
      }).catch(() => hit || caches.match("/"));
      return hit || net;
    }),
  );
});
