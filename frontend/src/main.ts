import { mount } from "svelte";
import "./app.css";
import App from "./App.svelte";
import { app } from "./lib/state.svelte";
import { sw as swc } from "./lib/sw";
import { markShortViewport } from "./lib/viewport";

markShortViewport();
addEventListener("resize", markShortViewport);
addEventListener("touchstart", () => {}, { passive: true });  // iOS applies :active only where a touch listener exists
mount(App, { target: document.getElementById("root")! });

const container = swc();
if (container && import.meta.env.PROD) {
  container.register("/sw.js").then((reg) => {
    // A new version waits until the user taps "Update", so a booking edit is never interrupted.
    const watch = (sw: ServiceWorker | null) =>
      sw?.addEventListener("statechange", () => {
        if (sw.state === "installed" && container.controller) app.updateReady = true;
      });
    if (reg.waiting && container.controller) app.updateReady = true;
    watch(reg.installing);  // already downloading before this ran
    reg.addEventListener("updatefound", () => watch(reg.installing));
  }).catch(() => {});

  let reloading = false;
  let controlled = !!container.controller;
  container.addEventListener("controllerchange", () => {
    if (!controlled) { controlled = true; app.saveForOffline(); return; }  // first install, not an update: don't reload under someone typing
    if (reloading) return;
    reloading = true;
    location.reload();
  });
}
