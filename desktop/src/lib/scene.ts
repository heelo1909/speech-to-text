// 'Signal horizon' at neon dusk: the app's illustration, drawn in code. Layered hills made
// of sound waves under an electric-blue sky, a lavender dial setting into a violet-to-magenta
// band, a cyan plotting grid in perspective catching the sunset, a dashed trajectory with
// plotted points, and a few faint stars. The front ridge can follow the microphone level.

import { C, ink, seeded } from "./colors";
import type { Rect } from "./recorder";

const RIDGES = ["#2A2C7E", "#1D2266", "#141A4C", "#0C1236"];
const SKY = ["#070B1F", "#0F1A52", "#1E33A0"];
const LAKE = "#0A1038";
export const CARD_EDGE = "#0E1638";             // what the scene fades into on the left
const BASES = [-0.03, 0.05, 0.25, 0.33];        // where each ridge sits, as a share of height

export interface HorizonOptions { sunX?: number; horizon?: number; grid?: boolean; path?: boolean }

export class Horizon {
  sunX: number;
  horizon: number;
  grid: boolean;
  path: boolean;
  waves: [number, number, number][][];
  stars: [number, number, number][];
  pathLift: number;

  constructor(seed: number, o: HorizonOptions = {}) {
    const rnd = seeded(seed);
    const u = (a: number, b: number) => a + (b - a) * rnd();
    this.sunX = (o.sunX ?? 0.74) + u(-0.04, 0.04);
    this.horizon = o.horizon ?? 0.58;
    this.grid = o.grid ?? true;
    this.path = o.path ?? true;
    // Each ridge sums a few sine waves: far ridges are broad, near ones have more peaks.
    this.waves = RIDGES.map((_, i) =>
      [0, 1, 2].map((k) => [u(2, 4) + i * 1.6 + k * u(1.5, 3), u(0, 6.3), u(0.4, 1) / (k + 1)] as [number, number, number]));
    this.stars = Array.from({ length: 26 }, () => [u(0.35, 0.98), u(0.04, 0.5), u(0.6, 1.5)] as [number, number, number]);
    this.pathLift = u(0, 0.08);
  }

  ridgeY(i: number, t: number, r: Rect, extra = 0) {
    const base = r.y + r.h * (this.horizon + BASES[i]);
    const amp = r.h * (i < 2 ? 0.085 : 0.06);
    const w = this.waves[i];
    const y = w.reduce((s, [f, ph, a]) => s + a * Math.sin(f * t * Math.PI + ph), 0) / w.reduce((s, x) => s + x[2], 0);
    const lift = Math.pow(t, 1.6) * r.h * (i < 2 ? 0.07 : 0.03);   // higher toward the right
    return base - amp * y - lift - extra;
  }

  private ridge(ctx: CanvasRenderingContext2D, i: number, r: Rect, levels?: number[], lit = false) {
    const steps = 90;
    let hist: number[] = [];
    if (levels) {
      const src = levels.slice(-steps);
      const padded = Array(steps - src.length).fill(0).concat(src);
      hist = padded.map((_, s) => {                               // smooth swell, not spikes
        const win = padded.slice(Math.max(0, s - 7), s + 1);
        return win.reduce((a, b) => a + b, 0) / win.length;
      });
    }
    const pts: [number, number][] = [];
    for (let s = 0; s <= steps; s++) {
      const t = s / steps;
      const extra = levels ? hist[Math.min(s, steps - 1)] * r.h * 0.11 * (0.3 + 0.7 * t) : 0;
      pts.push([r.x + t * r.w, this.ridgeY(i, t, r, extra)]);
    }
    ctx.beginPath();
    pts.forEach(([x, y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.lineTo(r.x + r.w, r.y + r.h);
    ctx.lineTo(r.x, r.y + r.h);
    ctx.closePath();
    ctx.fillStyle = RIDGES[i];
    ctx.fill();
    // Rim light along each ridge, like the sky catching a wireframe; the voice ridge glows.
    ctx.beginPath();
    pts.forEach(([x, y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.strokeStyle = lit ? ink(C.cyan, 0.85) : ink(C.cyan, 0.34 - 0.06 * i);
    ctx.lineWidth = 1.2;
    ctx.stroke();
  }

  /** Everything except the front ridge: sky, sunset, dial, stars, path, grid, back ridges. */
  paintStatic(ctx: CanvasRenderingContext2D, r: Rect) {
    const sky = ctx.createLinearGradient(0, r.y, 0, r.y + r.h);
    sky.addColorStop(0, SKY[0]);
    sky.addColorStop(this.horizon * 0.55, SKY[1]);
    sky.addColorStop(this.horizon, SKY[2]);
    sky.addColorStop(1, RIDGES[3]);
    ctx.fillStyle = sky;
    ctx.fillRect(r.x, r.y, r.w, r.h);

    const hy = r.y + r.h * this.horizon;
    const band = ctx.createLinearGradient(0, hy - r.h * 0.22, 0, hy);
    band.addColorStop(0, ink(C.violet, 0));
    band.addColorStop(0.55, ink(C.violet, 0.38));
    band.addColorStop(1, ink(C.magenta, 0.8));
    ctx.fillStyle = band;
    ctx.fillRect(r.x, hy - r.h * 0.22, r.w, r.h * 0.22);
    const line = ctx.createLinearGradient(r.x, 0, r.x + r.w, 0);       // last light on the horizon
    line.addColorStop(0, ink(C.magenta, 0));
    line.addColorStop(this.sunX, ink("#FFD1F4", 0.9));
    line.addColorStop(1, ink(C.magenta, 0.35));
    ctx.strokeStyle = line; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(r.x, hy); ctx.lineTo(r.x + r.w, hy); ctx.stroke();

    const sun = { x: r.x + r.w * this.sunX, y: r.y + r.h * (this.horizon - 0.02) };
    const rad = r.h * 0.34;
    const glow = ctx.createRadialGradient(sun.x, sun.y, 0, sun.x, sun.y, rad * 2.6);
    glow.addColorStop(0, ink(C.magenta, 0.3));
    glow.addColorStop(0.35, ink(C.violet, 0.16));
    glow.addColorStop(1, ink(C.violet, 0));
    ctx.fillStyle = glow;
    ctx.fillRect(r.x, r.y, r.w, r.h);

    for (const [sx, sy, size] of this.stars) {
      ctx.fillStyle = ink(C.text, 0.22 + 0.18 * (size > 1.2 ? 1 : 0));
      ctx.beginPath(); ctx.arc(r.x + sx * r.w, r.y + sy * r.h, size, 0, Math.PI * 2); ctx.fill();
    }

    const disc = ctx.createLinearGradient(0, sun.y - rad * 0.62, 0, sun.y + rad * 0.62);
    disc.addColorStop(0, ink("#F2F5FF", 0.98));
    disc.addColorStop(0.45, ink(C.lavender, 0.95));
    disc.addColorStop(1, ink(C.magenta, 0.85));
    ctx.fillStyle = disc;
    ctx.beginPath(); ctx.arc(sun.x, sun.y, rad * 0.62, 0, Math.PI * 2); ctx.fill();
    for (const [k, a] of [[0.82, 0.4], [1, 0.24], [1.22, 0.12]]) {          // dial rings
      ctx.strokeStyle = ink(C.lavender, a); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.arc(sun.x, sun.y, rad * k, 0, Math.PI * 2); ctx.stroke();
    }
    ctx.strokeStyle = ink(C.cyan, 0.4);                                      // dial ticks
    ctx.beginPath();
    for (let n = 0; n < 48; n++) {
      const a = (2 * Math.PI * n) / 48, inner = rad * (n % 4 ? 1.04 : 0.98);
      ctx.moveTo(sun.x + inner * Math.cos(a), sun.y + inner * Math.sin(a));
      ctx.lineTo(sun.x + rad * 1.1 * Math.cos(a), sun.y + rad * 1.1 * Math.sin(a));
    }
    ctx.stroke();

    if (this.path) this.paintPath(ctx, r, sun);
    this.ridge(ctx, 0, r);
    this.ridge(ctx, 1, r);
    if (this.grid) this.paintGrid(ctx, r, sun);
    this.ridge(ctx, 2, r);
  }

  private paintGrid(ctx: CanvasRenderingContext2D, r: Rect, sun: { x: number; y: number }) {
    const top = r.y + r.h * (this.horizon + 0.02), bottom = r.y + r.h;
    ctx.save();
    ctx.beginPath(); ctx.rect(r.x, top, r.w, bottom - top); ctx.clip();
    ctx.fillStyle = LAKE;
    ctx.fillRect(r.x, top, r.w, bottom - top);
    ctx.lineWidth = 1;
    for (let k = 1; k < 12; k++) {                         // rows bunch toward the horizon
      const y = top + (bottom - top) * Math.pow(k / 11, 1.8);
      ctx.strokeStyle = ink(C.cyan, 0.12 + 0.12 * (k / 11));
      ctx.beginPath(); ctx.moveTo(r.x, y); ctx.lineTo(r.x + r.w, y); ctx.stroke();
    }
    ctx.strokeStyle = ink(C.cyan, 0.13);                   // columns meet at the dial
    ctx.beginPath();
    for (let k = -14; k <= 14; k++) {
      ctx.moveTo(sun.x, top);
      ctx.lineTo(sun.x + k * r.w * 0.09, bottom + 40);
    }
    ctx.stroke();
    ctx.lineWidth = 2;                                      // the sunset on the plane
    for (let k = 0; k < 6; k++) {
      const y = top + 6 + k * 7, half = r.h * 0.2 * (1 - k / 7);
      ctx.strokeStyle = ink(k < 2 ? C.magenta : C.violet, 0.55 - 0.07 * k);
      ctx.beginPath(); ctx.moveTo(sun.x - half, y); ctx.lineTo(sun.x + half, y); ctx.stroke();
    }
    ctx.restore();
  }

  private paintPath(ctx: CanvasRenderingContext2D, r: Rect, sun: { x: number; y: number }) {
    const P = (fx: number, fy: number) => ({ x: r.x + r.w * fx, y: r.y + r.h * fy });
    const start = P(0.4, 0.5 - this.pathLift), end = P(0.95, 0.14);
    const c1 = P(0.55, 0.62), c2 = { x: sun.x - r.w * 0.05, y: r.y + r.h * 0.02 };
    ctx.save();
    ctx.setLineDash([4, 5]);
    ctx.lineCap = "round";
    ctx.strokeStyle = ink(C.text, 0.38); ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.moveTo(start.x, start.y);
    ctx.bezierCurveTo(c1.x, c1.y, c2.x, c2.y, end.x, end.y); ctx.stroke();
    ctx.restore();
    const at = (t: number) => {                             // a point along the cubic curve
      const m = 1 - t;
      return {
        x: m ** 3 * start.x + 3 * m * m * t * c1.x + 3 * m * t * t * c2.x + t ** 3 * end.x,
        y: m ** 3 * start.y + 3 * m * m * t * c1.y + 3 * m * t * t * c2.y + t ** 3 * end.y,
      };
    };
    for (const t of [0.18, 0.42, 0.66]) {
      const p = at(t);
      ctx.fillStyle = ink(C.text, t === 0.66 ? 0.9 : 0.7);
      ctx.strokeStyle = C.night; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(p.x, p.y, 3, 0, Math.PI * 2); ctx.stroke(); ctx.fill();
    }
    ctx.strokeStyle = ink(C.cyan, 0.9); ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.arc(end.x, end.y, 6, 0, Math.PI * 2); ctx.stroke();
    ctx.fillStyle = C.cyan;
    ctx.beginPath(); ctx.arc(end.x, end.y, 2.4, 0, Math.PI * 2); ctx.fill();
  }

  paintFront(ctx: CanvasRenderingContext2D, r: Rect, levels?: number[], lit = false) {
    this.ridge(ctx, 3, r, levels, lit);
  }
}

/** Blend the scene into the card's own colour on the left, where text sits. */
export function fadeLeft(ctx: CanvasRenderingContext2D, r: Rect, solidTo = 0.3, clearAt = 0.62) {
  const g = ctx.createLinearGradient(r.x, 0, r.x + r.w, 0);
  g.addColorStop(0, ink(CARD_EDGE, 1));
  g.addColorStop(solidTo, ink(CARD_EDGE, 0.94));
  g.addColorStop((solidTo + clearAt) / 2, ink(CARD_EDGE, 0.55));
  g.addColorStop(clearAt, ink(CARD_EDGE, 0));
  ctx.fillStyle = g;
  ctx.fillRect(r.x, r.y, r.w, r.h);
}

/** The window's quiet background: night blue, a violet glow from the top right, faint
 *  lavender rings, and a faint cyan floor grid along the bottom. */
export function paintBackdrop(ctx: CanvasRenderingContext2D, w: number, h: number, variant: number) {
  const depth = ctx.createLinearGradient(0, 0, 0, h);
  depth.addColorStop(0, C.ink); depth.addColorStop(0.55, C.night); depth.addColorStop(1, C.night);
  ctx.fillStyle = depth; ctx.fillRect(0, 0, w, h);
  const cx = w * (0.92 - 0.06 * variant), cy = -h * 0.1, R = Math.max(w, h) * 0.8;
  const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, R);
  glow.addColorStop(0, ink(C.violet, 0.2)); glow.addColorStop(0.25, ink(C.magenta, 0.05));
  glow.addColorStop(0.6, ink(C.violet, 0.03)); glow.addColorStop(1, ink(C.violet, 0));
  ctx.fillStyle = glow; ctx.fillRect(0, 0, w, h);
  for (let k = 1; k < 6; k++) {
    ctx.strokeStyle = ink(C.lavender, 0.05 - 0.007 * k); ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(cx, cy, Math.max(w, h) * 0.18 * k, 0, Math.PI * 2); ctx.stroke();
  }
  const top = h * 0.8, vx = w * 0.5, vy = h * 0.62;
  for (let k = 1; k < 7; k++) {
    const y = top + (h - top) * Math.pow(k / 6, 1.7);
    ctx.strokeStyle = ink(C.cyan, 0.018 + (0.01 * k) / 6);
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
  }
  ctx.strokeStyle = ink(C.cyan, 0.022);
  ctx.beginPath();
  const st = (top - vy) / (h - vy);
  for (let k = -10; k <= 10; k++) {
    const x = vx + k * w * 0.12;
    ctx.moveTo(vx + (x - vx) * st, top); ctx.lineTo(x, h);
  }
  ctx.stroke();
}
