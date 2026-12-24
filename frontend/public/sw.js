// Offline support: the app's own files are saved per build, API reads fall back to the last answer. Writes are never cached.
// The build fills in the next two lines (see vite.config.ts), so every release changes this file and phones notice it.
const BUILD = "dev";
const FILES = [];
const SHELL = "shell-" + BUILD;
const DATA = "data-v3"; // v3: /api/pause and /api/week changed shape (away dates); v2: dropped answers cached before account data was kept out
// Who the data belongs to is not part of the URL, so these are never cached (one phone can hold several accounts).
const NEVER_CACHE = ["/api/session", "/api/admin/", "/api/me", "/api/pause/preview", "/api/invites/", "/api/login", "/api/logout"];
let cleared = 0; // counts CLEAR_DATA: an answer asked for before a sign-out must not be saved after it

self.addEventListener("install", (e) => {
  // "reload" skips the browser's own cache: these files must all come from the same build.
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(FILES.map((f) => new Request(f, { cache: "reload" })))));
  // No skipWaiting here: the page offers "Update" and sends SKIP_WAITING when the user agrees.
});

self.addEventListener("message", (e) => {
  if (e.data === "SKIP_WAITING") self.skipWaiting();
  if (e.data === "CLEAR_DATA") { cleared++; e.waitUntil(caches.delete(DATA).then(() => e.ports[0]?.postMessage("done"))); }
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => ![SHELL, DATA].includes(k)).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  );
});

// The tunnel in front of the server answers with these when the server is down: same as no connection.
const unreachable = (status) => status === 502 || status === 504 || (status >= 520 && status <= 530);

/** The last good answer, marked so the page knows it is a saved copy. */
async function saved(key) {
  const hit = await (await caches.open(DATA)).match(key);
  const headers = new Headers(hit ? hit.headers : { "content-type": "application/json" });
  headers.set("x-saved-copy", "1");
  if (hit) return new Response(hit.body, { status: hit.status, headers });
  return new Response(JSON.stringify({ error: { code: "offline", title: "You’re offline", message: "Nothing saved yet." } }), { status: 503, headers });
}

async function read(e, url) {
  url.searchParams.delete("recheck"); // a pull to refresh replaces the normal answer
  const key = url.href, before = cleared;
  let res;
  try { res = await fetch(e.request); } catch { return saved(key); }
  if (unreachable(res.status)) return saved(key);
  if (res.ok && !NEVER_CACHE.some((p) => url.pathname.startsWith(p))) {
    const copy = res.clone();
    e.waitUntil(caches.open(DATA).then((c) => (before === cleared ? c.put(key, copy) : undefined)));
  }
  return res;
}

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/")) e.respondWith(read(e, url));
  // The page and its files come from one build, never mixed with a newer one. Anything else goes to the network.
  else if (FILES.includes(url.pathname)) e.respondWith(caches.open(SHELL).then((c) => c.match(url.pathname)).then((hit) => hit || fetch(e.request)));
});
