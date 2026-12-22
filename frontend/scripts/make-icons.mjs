// Draws the app icon once (shapes below) and writes the SVG plus every PNG size, no dependencies.
// Run: npm run icons
import { deflateSync } from "node:zlib";
import { mkdirSync, writeFileSync } from "node:fs";

// Artwork in a 512 grid: a barbell with orange plates on a blue gradient. [x, y, w, h, radius, colour]
const W = "#ffffff", O = "#ffa94d", S = "#dbe4ff";
const SHAPES = [
  [64, 240, 384, 32, 16, S],      // bar
  [92, 196, 40, 120, 16, W],      // outer plates
  [380, 196, 40, 120, 16, W],
  [140, 156, 52, 200, 20, O],     // big plates
  [320, 156, 52, 200, 20, O],
  [196, 226, 20, 60, 8, W],       // collars
  [296, 226, 20, 60, 8, W],
];
const TOP = [0x5c, 0x7c, 0xfa], BOTTOM = [0x36, 0x4f, 0xc7];
const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));

const inside = (px, py, [x, y, w, h, r]) => {
  const dx = Math.max(x - px, 0, px - (x + w)), dy = Math.max(y - py, 0, py - (y + h));
  if (dx || dy) return false;
  const cx = Math.min(Math.max(px, x + r), x + w - r), cy = Math.min(Math.max(py, y + r), y + h - r);
  return (px - cx) ** 2 + (py - cy) ** 2 <= r * r;
};

/** Colour at a point of the 512 grid. */
function sample(px, py) {
  for (let i = SHAPES.length - 1; i >= 0; i--) if (inside(px, py, SHAPES[i])) return hex(SHAPES[i][5]);
  const t = py / 512, glow = Math.max(0, 1 - Math.hypot(px - 150, py - 90) / 420) * 0.22;
  return TOP.map((a, k) => Math.round((a + (BOTTOM[k] - a) * t) * (1 - glow) + 255 * glow));
}

const crcTable = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc = (b) => { let c = 0xffffffff; for (const x of b) c = crcTable[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
const chunk = (type, data) => { const t = Buffer.from(type), l = Buffer.alloc(4), c = Buffer.alloc(4); l.writeUInt32BE(data.length); c.writeUInt32BE(crc(Buffer.concat([t, data]))); return Buffer.concat([l, t, data, c]); };

/** size px square, 3x3 supersampled for smooth edges. scale < 1 shrinks the artwork (maskable safe zone). */
function png(size, scale = 1) {
  const row = size * 3 + 1, raw = Buffer.alloc(row * size), N = 3;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const acc = [0, 0, 0];
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const gx = ((x + (i + 0.5) / N) / size) * 512, gy = ((y + (j + 0.5) / N) / size) * 512;
      const c = sample((gx - 256) / scale + 256, (gy - 256) / scale + 256);
      acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2];
    }
    raw.set(acc.map((v) => Math.round(v / (N * N))), y * row + 1 + x * 3);
  }
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4); ihdr.set([8, 2, 0, 0, 0], 8);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5c7cfa"/><stop offset="1" stop-color="#364fc7"/></linearGradient></defs><rect width="512" height="512" fill="url(#g)"/>${SHAPES.map(([x, y, w, h, r, c]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`).join("")}</svg>\n`;

mkdirSync("public/icons", { recursive: true });
writeFileSync("public/icons/icon.svg", svg);
for (const [name, size, scale] of [["icon-192.png", 192], ["icon-512.png", 512], ["maskable-512.png", 512, 0.78], ["apple-touch-icon.png", 180], ["favicon-32.png", 32], ["favicon-16.png", 16]]) {
  writeFileSync("public/icons/" + name, png(size, scale));
}
