// Pull-down-to-refresh for the scrolling <main>. iOS home-screen apps have none of their own.
const THRESHOLD = 70;   // px of pull needed to trigger
const MAX = 110;        // visual stop

// Used as {@attach pullToRefresh({...})} on the scrolling element; the returned function removes the listeners.
export function pullToRefresh(opts: { onrefresh: () => Promise<void>; onpull: (px: number, busy: boolean) => void }) {
  return (node: HTMLElement) => {
  let startY = 0, pulling = false, dist = 0, busy = false;

  const start = (e: TouchEvent) => {
    if (busy || node.scrollTop > 0 || e.touches.length !== 1) return;
    // Don't hijack gestures that start inside an open sheet or a horizontally scrolling strip.
    if ((e.target as HTMLElement).closest(".sheet, .overlay, .days")) return;
    startY = e.touches[0].clientY; pulling = true; dist = 0;
  };
  const move = (e: TouchEvent) => {
    if (!pulling) return;
    const dy = e.touches[0].clientY - startY;
    if (dy <= 0 || node.scrollTop > 0) { dist = 0; opts.onpull(0, false); return; }
    dist = Math.min(MAX, dy * 0.5);
    e.preventDefault();
    opts.onpull(dist, false);
  };
  const end = async () => {
    if (!pulling) return;
    pulling = false;
    if (dist >= THRESHOLD) {
      busy = true; opts.onpull(THRESHOLD, true);
      try { await opts.onrefresh(); } finally { busy = false; opts.onpull(0, false); }
    } else opts.onpull(0, false);
    dist = 0;
  };

  node.addEventListener("touchstart", start, { passive: true });
  node.addEventListener("touchmove", move, { passive: false });
  node.addEventListener("touchend", end);
  node.addEventListener("touchcancel", end);
  return () => {
    node.removeEventListener("touchstart", start);
    node.removeEventListener("touchmove", move);
    node.removeEventListener("touchend", end);
    node.removeEventListener("touchcancel", end);
  };
  };
}
