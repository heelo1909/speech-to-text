// The chart recorder: how this app draws your voice. Graph paper scrolls left under a pen
// fixed near the right edge, and the pen draws your loudness as a line. The talk box and
// the Dictation tab both use it. Between mic levels (about every 32 ms) the paper keeps
// sliding by a fraction of a step, so motion stays smooth at screen refresh rate.

import { C, ink } from "./colors";

export const SAMPLE_EVERY = 32; // ms between mic levels

export class Trace {
  levels: number[] = [];
  count = 0;            // samples ever pushed: where the paper is
  running = false;      // paper moving (false: frozen)
  private last = performance.now();
  constructor(private keep = 240) {}

  push(level: number) {
    this.levels.push(Math.max(0, Math.min(1, level)));
    if (this.levels.length > this.keep) this.levels.shift();
    this.count += 1;
    this.last = performance.now();
  }

  clear() {
    this.levels = [];
    this.last = performance.now();
  }

  /** 0..1: how far toward the next sample the paper has moved. */
  slide(): number {
    if (!this.running || !this.levels.length) return 0;
    return Math.min(1, (performance.now() - this.last) / SAMPLE_EVERY);
  }
}

export interface Rect { x: number; y: number; w: number; h: number }

/** Graph paper; vertical rules move with the paper (scroll in px). */
export function paintPaper(ctx: CanvasRenderingContext2D, r: Rect, scroll: number,
                           minor = 6, major = 24, minorAlpha = 0.035, majorAlpha = 0.08) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(r.x, r.y, r.w, r.h);
  ctx.clip();
  ctx.lineWidth = 1;
  const off = scroll % major;
  for (let x = r.x - off; x <= r.x + r.w + major; x += major) {
    for (let k = 0; k < major / minor; k++) {
      const xx = Math.round(x + k * minor) + 0.5;
      if (xx < r.x || xx > r.x + r.w) continue;
      ctx.strokeStyle = `rgba(255,255,255,${k === 0 ? majorAlpha : minorAlpha})`;
      ctx.beginPath(); ctx.moveTo(xx, r.y); ctx.lineTo(xx, r.y + r.h); ctx.stroke();
    }
  }
  let k = 0;
  for (let y = r.y + r.h; y >= r.y; y -= minor, k++) {
    ctx.strokeStyle = `rgba(255,255,255,${k % (major / minor) === 0 ? majorAlpha : minorAlpha})`;
    const yy = Math.round(y) - 0.5;
    ctx.beginPath(); ctx.moveTo(r.x, yy); ctx.lineTo(r.x + r.w, yy); ctx.stroke();
  }
  ctx.restore();
}

/** Screen points for the trace, newest at the pen, older ones further left. A light
 *  3-sample average and a 0.75 power curve: mic levels jitter faster than a voice changes,
 *  and quiet speech would otherwise hug the baseline. */
export function tracePoints(trace: Trace, penX: number, baseline: number, height: number, step: number) {
  const slide = trace.slide() * step;
  const raw = trace.levels;
  const pts: { x: number; y: number }[] = [];
  for (let i = raw.length - 1, n = 0; i >= 0; i--, n++) {
    const lv = (raw[Math.max(0, i - 1)] + 2 * raw[i] + raw[Math.min(raw.length - 1, i + 1)]) / 4;
    const x = penX - n * step - slide;
    pts.unshift({ x, y: baseline - Math.pow(lv, 0.75) * height });
    if (x < -step) break;
  }
  return pts;
}

function smoothPath(ctx: CanvasRenderingContext2D, pts: { x: number; y: number }[]) {
  ctx.moveTo(pts[0].x, pts[0].y);
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i], b = pts[i + 1];
    ctx.quadraticCurveTo(a.x, a.y, (a.x + b.x) / 2, (a.y + b.y) / 2);
  }
  ctx.lineTo(pts[pts.length - 1].x, pts[pts.length - 1].y);
}

/** The pen line and a faint wash under it. Left of fadeUntil the line thins out, so text
 *  written over the paper stays readable. */
export function paintTrace(ctx: CanvasRenderingContext2D, r: Rect, pts: { x: number; y: number }[],
                           colour = C.cyan, fadeUntil: number | null = null, dim = false) {
  if (pts.length < 2) return;
  const alpha = dim ? 0.45 : 1;
  const grad = ctx.createLinearGradient(r.x, 0, r.x + r.w, 0);
  if (fadeUntil !== null) {
    const f = Math.max(0, Math.min(1, (fadeUntil - r.x) / r.w));
    grad.addColorStop(0, ink(colour, 0.10 * alpha));
    grad.addColorStop(f, ink(colour, 0.22 * alpha));
    grad.addColorStop(Math.min(1, f + 0.18), ink(colour, alpha));
    grad.addColorStop(1, ink(colour, alpha));
  } else {
    grad.addColorStop(0, ink(colour, 0.25 * alpha));
    grad.addColorStop(0.35, ink(colour, alpha));
    grad.addColorStop(1, ink(colour, alpha));
  }
  ctx.save();
  ctx.beginPath(); ctx.rect(r.x, r.y, r.w, r.h); ctx.clip();
  const wash = ctx.createLinearGradient(0, r.y, 0, r.y + r.h);
  wash.addColorStop(0, ink(colour, 0.2 * alpha));
  wash.addColorStop(1, ink(colour, 0));
  ctx.beginPath();
  smoothPath(ctx, pts);
  ctx.lineTo(pts[pts.length - 1].x, r.y + r.h);
  ctx.lineTo(pts[0].x, r.y + r.h);
  ctx.closePath();
  ctx.fillStyle = wash;
  ctx.fill();
  ctx.beginPath();
  smoothPath(ctx, pts);
  ctx.strokeStyle = grad;
  ctx.lineWidth = 1.6;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.stroke();
  ctx.restore();
}

/** The recording head: a fine vertical guide with ticks where the pen sits. */
export function paintPenHead(ctx: CanvasRenderingContext2D, x: number, top: number, bottom: number) {
  ctx.strokeStyle = ink(C.text, 0.28);
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(x + 0.5, top); ctx.lineTo(x + 0.5, bottom);
  for (const y of [top, bottom]) { ctx.moveTo(x - 2.5, y + 0.5); ctx.lineTo(x + 3.5, y + 0.5); }
  ctx.stroke();
}

export type PenState = "listening" | "transcribing" | "done" | "empty" | "error";

/** The pen tip says the state (text beside it says it too): hot pink dot with a breathing
 *  halo = listening, violet ring with a sweeping arc = finishing, mint check = done,
 *  grey ring = heard nothing, red cross = problem. */
export function paintPenTip(ctx: CanvasRenderingContext2D, x: number, y: number, state: PenState,
                            pulse = 1, sweep = 0) {
  if (state === "listening") {
    ctx.fillStyle = ink(C.rec, 0.22 * pulse);
    ctx.beginPath(); ctx.arc(x, y, 7.5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = C.rec;
    ctx.beginPath(); ctx.arc(x, y, 3.6, 0, Math.PI * 2); ctx.fill();
    return;
  }
  if (state === "transcribing") {
    ctx.strokeStyle = ink(C.violet, 0.55); ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.arc(x, y, 6, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeStyle = C.lavender; ctx.lineWidth = 2; ctx.lineCap = "round";
    const a = (sweep * Math.PI) / 180;
    ctx.beginPath(); ctx.arc(x, y, 6, a, a + (110 * Math.PI) / 180); ctx.stroke();
    return;
  }
  const colour = state === "done" ? C.mint : state === "error" ? C.error : C.muted;
  ctx.fillStyle = ink(colour, 0.16);
  ctx.strokeStyle = colour; ctx.lineWidth = 1.4;
  ctx.beginPath(); ctx.arc(x, y, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.lineWidth = 1.8; ctx.lineCap = "round"; ctx.lineJoin = "round";
  ctx.beginPath();
  if (state === "done") {
    ctx.moveTo(x - 3.2, y + 0.2); ctx.lineTo(x - 0.8, y + 2.6); ctx.lineTo(x + 3.4, y - 2.4);
  } else if (state === "error") {
    ctx.moveTo(x - 2.6, y - 2.6); ctx.lineTo(x + 2.6, y + 2.6);
    ctx.moveTo(x - 2.6, y + 2.6); ctx.lineTo(x + 2.6, y - 2.6);
  }
  ctx.stroke();
}
