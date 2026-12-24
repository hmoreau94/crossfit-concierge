import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

const OUT = "../web";

/** Writes this build's file list and a hash of their contents into sw.js: a release always changes it, and saves its own files. */
const precache = (): Plugin => ({
  name: "precache",
  apply: "build",
  closeBundle() {
    const files = ["index.html", "manifest.webmanifest", ...readdirSync(`${OUT}/assets`).map((f) => `assets/${f}`)];
    const template = readFileSync(`${OUT}/sw.js`, "utf8");
    const hash = createHash("sha256").update(template);
    for (const f of files) hash.update(readFileSync(`${OUT}/${f}`));
    const urls = files.map((f) => (f === "index.html" ? "/" : `/${f}`));
    const sw = template
      .replace('const BUILD = "dev";', `const BUILD = "${hash.digest("hex").slice(0, 12)}";`)
      .replace("const FILES = [];", `const FILES = ${JSON.stringify(urls)};`);
    if (sw.includes('BUILD = "dev"') || sw.includes("FILES = [];")) throw new Error("precache: placeholders not found in public/sw.js");
    writeFileSync(`${OUT}/sw.js`, sw);
  },
});

// The build goes to ../web, which FastAPI serves. In dev, the API runs on :8099.
export default defineConfig({
  plugins: [svelte(), precache()],
  build: { outDir: OUT, emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8099", "/calendar": "http://localhost:8099" } },
});
