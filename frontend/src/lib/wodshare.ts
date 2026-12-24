// The week's workouts as pictures for the share sheet (plain text where files can't be shared).
import { app } from "./state.svelte";
import { addDays, fmtDay, fmtWeek } from "./format";
import type { WodDay } from "./types";
import { KIND, eff, head, heading, lines, sorted, type Line, type Units } from "./wodparse";

type ShareBlock = { tag: string; title: string; lines: Line[] };
type ShareDay = { name: string; note: string; blocks: ShareBlock[] };

/** Why a day has nothing to read, or "" when it has a workout for this level. */
export function emptyReason(d: WodDay, level: string): string {
  if (!d.published) return d.gym_closed ? "Gym closed" : d.stale ? "Could not load this day" : "Not published yet";
  return d.by_level[level]?.length ? "" : `Nothing for ${level} that day`;
}

const shareDays = (days: WodDay[], level: string, u: Units): ShareDay[] =>
  days.map((d) => ({
    name: fmtDay(d.date),
    note: emptyReason(d, level) || (d.gym_closed ? "Gym closed" : ""),
    blocks: d.published ? sorted(d.by_level[level] ?? [], u).map((b) => ({
      tag: (KIND[eff(b, u)] ?? b.kind) + (b.variant ? " · " + b.variant : ""), title: heading(b, u), lines: lines(b, u),
    })) : [],
  }));

const lineText = (l: Line) =>
  "note" in l ? (l.kind === "sep" ? "— then —" : l.note)
  : (l.scheme ? `${l.rest} ${l.qty}` : `${l.qty ? l.qty + " " : "• "}${l.rest}`) + (l.extra ? ` (${l.extra})` : "");

export const weekText = (title: string, days: ShareDay[]) =>
  [title, ...days.map((d) => [d.name.toUpperCase(), d.note, ...d.blocks.map((b) => [`${b.tag}: ${b.title}`, ...b.lines.map(lineText)].join("\n"))].filter(Boolean).join("\n"))].join("\n\n");

// Always the light colours: a picture is read in someone else's chat, whatever this phone's theme.
const C = { bg: "#eef1f8", card: "#ffffff", ink: "#17181c", mut: "#5c6173", line: "#e6e9f1", acc: "#3b5bdb" };
const W = 430, SCALE = 2.5, PAD = 16, IN = 16, PAGE = 900; // PAGE: chat apps shrink a tall picture until it can't be read
const font = (size: number, weight = 400) => `${weight} ${size}px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;

type Draw = (c: CanvasRenderingContext2D, y: number) => void;
type Piece = { h: number; draw: Draw };

function wrap(c: CanvasRenderingContext2D, text: string, f: string, width: number): string[] {
  c.font = f;
  const out: string[] = [];
  let row = "";
  for (let word of text.split(/\s+/)) {
    if (row && c.measureText(row + " " + word).width > width) { out.push(row); row = ""; }
    while (!row && c.measureText(word).width > width && word.length > 1) { // a single word wider than the card
      let n = word.length - 1;
      while (n > 1 && c.measureText(word.slice(0, n)).width > width) n--;
      out.push(word.slice(0, n)); word = word.slice(n);
    }
    row = row ? row + " " + word : word;
  }
  return row ? [...out, row] : out;
}

function para(c: CanvasRenderingContext2D, text: string, x: number, width: number, size: number, weight: number, color: string): Piece {
  const f = font(size, weight), rows = wrap(c, text, f, width), lh = Math.round(size * 1.35);
  return { h: rows.length * lh, draw: (c, y) => { c.font = f; c.fillStyle = color; c.textAlign = "left"; rows.forEach((r, i) => c.fillText(r, x, y + i * lh + size)); } };
}

const X = PAD + IN, INNER = W - 2 * X;
const gap = (h: number): Piece => ({ h, draw: () => {} });

function linePieces(c: CanvasRenderingContext2D, l: Line): Piece[] {
  if ("note" in l) {
    if (l.kind === "sep") return [gap(4), para(c, "then", X, INNER, 13, 600, C.mut), gap(4)];
    return [para(c, l.note, X, INNER, 14, head(l.note) ? 650 : 400, head(l.note) ? C.ink : C.mut), gap(4)];
  }
  if (l.scheme) {
    c.font = font(16, 600);
    const x = X + c.measureText(l.rest).width + 10;
    c.font = font(16, 700);
    const fits = x + c.measureText(l.qty).width <= X + INNER; // name and sets on one line when there is room
    const name = para(c, l.rest, X, INNER, 16, 600, C.ink), sets = para(c, l.qty, fits ? x : X, INNER, 16, 700, C.acc);
    const both = fits ? [{ h: name.h, draw: (c, y) => { name.draw(c, y); sets.draw(c, y); } } satisfies Piece] : [name, sets];
    return [...both, ...(l.extra ? [para(c, l.extra, X, INNER, 13, 400, C.mut)] : []), gap(6)];
  }
  const f = font(16, 700), qty = l.qty || "•";
  c.font = f;
  if (c.measureText(qty).width > INNER / 2) // a long ladder ("21-20-…-1"): the movement goes under it
    return [para(c, qty, X, INNER, 16, 700, C.acc), para(c, l.rest, X, INNER, 16, 500, C.ink), ...(l.extra ? [para(c, l.extra, X, INNER, 13, 400, C.mut)] : []), gap(6)];
  const col = Math.max(52, Math.ceil(c.measureText(qty).width)), x = X + col + 10, w = INNER - col - 10;
  const name = para(c, l.rest, x, w, 16, 500, C.ink), extra = l.extra ? para(c, l.extra, x, w, 13, 400, C.mut) : gap(0);
  return [{ h: name.h + extra.h, draw: (c, y) => {
    c.font = f; c.fillStyle = l.qty ? C.acc : C.mut; c.textAlign = "right"; c.fillText(qty, X + col, y + 16);
    name.draw(c, y); extra.draw(c, y + name.h);
  } }, gap(6)];
}

function dayPiece(c: CanvasRenderingContext2D, d: ShareDay): Piece {
  const rows: Piece[] = [para(c, d.name, X, INNER, 20, 700, C.ink)];
  if (d.note) rows.push(gap(2), para(c, d.note, X, INNER, 14, 400, C.mut));
  d.blocks.forEach((b, i) => {
    rows.push(i ? { h: 21, draw: (c, y) => { c.fillStyle = C.line; c.fillRect(X, y + 8, INNER, 1); } } : gap(d.note ? 12 : 8));
    rows.push(para(c, b.tag.toUpperCase(), X, INNER, 11, 650, C.acc), para(c, b.title, X, INNER, 17, 650, C.ink), gap(6));
    for (const l of b.lines) rows.push(...linePieces(c, l));
  });
  const h = rows.reduce((n, r) => n + r.h, 0) + 26;
  return { h, draw: (c, y) => {
    c.fillStyle = C.card; c.beginPath(); c.roundRect(PAD, y, W - 2 * PAD, h, 18); c.fill();
    let at = y + 13;
    for (const r of rows) { r.draw(c, at); at += r.h; }
  } };
}

/** One picture per page; a day is never split over two. */
function pictures(title: string, sub: string, days: ShareDay[]): HTMLCanvasElement[] {
  const probe = document.createElement("canvas").getContext("2d")!;
  const HEAD = 74, GAP = 10, pages: Piece[][] = [[]];
  let used = HEAD;
  for (const p of days.map((d) => dayPiece(probe, d))) {
    if (pages[pages.length - 1].length && used + p.h > PAGE) { pages.push([]); used = HEAD; }
    pages[pages.length - 1].push(p);
    used += p.h + GAP;
  }
  return pages.map((page, i) => {
    const el = document.createElement("canvas");
    el.width = W * SCALE;
    el.height = Math.ceil((HEAD + page.reduce((n, p) => n + p.h + GAP, 0) + PAD - GAP) * SCALE);
    const c = el.getContext("2d")!;
    c.scale(SCALE, SCALE);
    c.fillStyle = C.bg; c.fillRect(0, 0, W, el.height);
    para(c, title, PAD + 4, W - 2 * PAD - 60, 24, 750, C.ink).draw(c, 14);
    para(c, sub, PAD + 4, W - 2 * PAD, 14, 500, C.mut).draw(c, 45);
    if (pages.length > 1) { c.font = font(14, 600); c.fillStyle = C.mut; c.textAlign = "right"; c.fillText(`${i + 1}/${pages.length}`, W - PAD - 4, 38); }
    let y = HEAD;
    for (const p of page) { p.draw(c, y); y += p.h + GAP; }
    return el;
  });
}

const toFile = (el: HTMLCanvasElement, name: string) => {
  const bin = atob(el.toDataURL("image/png").split(",")[1]);
  return new File([Uint8Array.from(bin, (ch) => ch.charCodeAt(0))], name, { type: "image/png" });
};

/** Nothing is awaited before the share sheet opens: iOS ignores a share that comes too long after the tap. */
export async function shareWeek(start: string, week: WodDay[]) {
  const days = shareDays(week, app.level, app.units), range = fmtWeek(start, addDays(start, 6));
  const title = `Workouts, ${range}`, sub = `${app.level} · ${app.units === "metric" ? "kg" : "lb"}`;
  const text = weekText(`${title} (${sub})`, days);
  try {
    if (navigator.canShare) {
      let files: File[] = [];
      try {
        const pics = pictures(title, sub, days);
        files = pics.map((p, i) => toFile(p, `workouts-${start}${pics.length > 1 ? `-${i + 1}` : ""}.png`));
      } catch { /* a browser that can't draw them (iOS 15 has no roundRect) still shares the text */ }
      if (files.length && navigator.canShare({ files })) return await navigator.share({ files });
    }
    if (navigator.share) return await navigator.share({ text });
    await navigator.clipboard.writeText(text);
    app.toast("Week copied as text.");
  } catch (e) {
    if ((e as Error).name !== "AbortError") app.toast("Could not share the week. Try again."); // AbortError: closed by the member
  }
}
