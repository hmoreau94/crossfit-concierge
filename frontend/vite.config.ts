import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

// The build goes to ../web, which FastAPI serves. In dev, the API runs on :8099.
export default defineConfig({
  plugins: [svelte()],
  build: { outDir: "../web", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8099", "/calendar": "http://localhost:8099" } },
});
