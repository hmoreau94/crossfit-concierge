/** Installed on the iPhone home screen, iOS can give the page a viewport shorter than the screen by the status bar height
 *  (WebKit bug 313800). Nothing can be drawn in the strip left below, and the home indicator is in it: html.short tells
 *  app.css not to keep room for the indicator a second time. */
export function markShortViewport() {
  const installed = (navigator as Navigator & { standalone?: boolean }).standalone === true;
  const portrait = innerHeight > innerWidth;
  document.documentElement.classList.toggle("short", installed && portrait && screen.height - innerHeight > 40);
}
