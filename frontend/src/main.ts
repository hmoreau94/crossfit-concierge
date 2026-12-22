import { mount } from "svelte";
import "./app.css";
import App from "./App.svelte";
import { app } from "./lib/state.svelte";

mount(App, { target: document.getElementById("root")! });

if ("serviceWorker" in navigator && import.meta.env.PROD) {
  navigator.serviceWorker.register("/sw.js").then((reg) => {
    // A new version waits until the user taps "Update", so a booking edit is never interrupted.
    const watch = (sw: ServiceWorker | null) =>
      sw?.addEventListener("statechange", () => {
        if (sw.state === "installed" && navigator.serviceWorker.controller) app.updateReady = true;
      });
    if (reg.waiting && navigator.serviceWorker.controller) app.updateReady = true;
    reg.addEventListener("updatefound", () => watch(reg.installing));
  }).catch(() => {});

  let reloading = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (reloading) return;
    reloading = true;
    location.reload();
  });
}
