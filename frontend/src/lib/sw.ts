/** navigator.serviceWorker, or undefined where it is missing or blocked (e.g. a sandboxed iframe throws on access). */
export function sw(): ServiceWorkerContainer | undefined {
  try {
    return navigator.serviceWorker;
  } catch {
    return undefined;
  }
}
