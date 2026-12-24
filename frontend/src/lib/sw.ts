/** navigator.serviceWorker, or undefined where it is missing or blocked (e.g. a sandboxed iframe throws on access). */
export function sw(): ServiceWorkerContainer | undefined {
  try {
    return navigator.serviceWorker;
  } catch {
    return undefined;
  }
}

/** Name of the API-answers cache. Keep in step with DATA in public/sw.js. */
export const DATA_CACHE = "data-v3";

/** Drop every saved API answer: the next person on this phone must not see the last account's data. */
export async function clearData() {
  const worker = sw()?.controller;
  if (worker) await new Promise((done) => {  // wait for it: a request sent before the wipe would not be saved
    const { port1, port2 } = new MessageChannel();
    port1.onmessage = done;
    setTimeout(done, 1000);  // never block signing in or out on it
    worker.postMessage("CLEAR_DATA", [port2]);
  });
  if ("caches" in window) await caches.delete(DATA_CACHE);
}
