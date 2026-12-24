/** Opened from the Home Screen icon rather than in a browser tab. */
export const installed = () =>
  (navigator as Navigator & { standalone?: boolean }).standalone === true || matchMedia("(display-mode: standalone)").matches;

/** Which Home Screen instructions fit this device. An iPad says it is a Mac, but a Mac has no touch screen. */
export const phone: "ios" | "android" | null =
  /iP(hone|ad|od)/.test(navigator.userAgent) || (/Mac/.test(navigator.userAgent) && navigator.maxTouchPoints > 1) ? "ios"
  : /Android/.test(navigator.userAgent) ? "android" : null;
