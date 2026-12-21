// Canvas-drawn pieces: the scene card, the recorder strip, and the window backdrop.

import { useEffect, useRef, type ReactNode } from "react";
import { C, fitCanvas, reducedMotion } from "../lib/colors";
import { paintPaper, paintPenHead, paintPenTip, paintTrace, tracePoints, Trace } from "../lib/recorder";
import { fadeLeft, Horizon, paintBackdrop, type HorizonOptions } from "../lib/scene";
import { levelBus } from "../lib/store";

/** Redraw a canvas whenever it changes size. */
function useResizeRedraw(ref: React.RefObject<HTMLCanvasElement | null>, draw: () => void) {
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ro = new ResizeObserver(() => draw());
    ro.observe(canvas);
    return () => ro.disconnect();
  }, [ref, draw]);
}

/** A rounded card whose whole background is a horizon scene; children sit on top.
 *  live: the front ridge rises with your voice while lit (listening). */
export function SceneCard({ seed, options, live = false, lit = false, className = "", children }:
  { seed: number; options?: HorizonOptions; live?: boolean; lit?: boolean; className?: string; children?: ReactNode }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef(new Horizon(seed, options));
  const cache = useRef<{ key: string; img: HTMLCanvasElement } | null>(null);
  const levels = useRef<number[]>([]);
  const litRef = useRef(lit);
  litRef.current = lit;

  const draw = useRef(() => {
    const el = canvas.current;
    if (!el) return;
    const ctx = fitCanvas(el);
    if (!ctx) return;
    const w = el.clientWidth, h = el.clientHeight, dpr = window.devicePixelRatio || 1;
    const r = { x: 0, y: 0, w, h };
    const key = `${w}x${h}@${dpr}`;
    if (cache.current?.key !== key) {                      // the still part, drawn once per size
      const img = document.createElement("canvas");
      img.width = Math.round(w * dpr); img.height = Math.round(h * dpr);
      const ic = img.getContext("2d")!;
      ic.setTransform(dpr, 0, 0, dpr, 0, 0);
      scene.current.paintStatic(ic, r);
      cache.current = { key, img };
    }
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(cache.current.img, 0, 0, w, h);
    scene.current.paintFront(ctx, r, live ? levels.current : undefined, litRef.current);
    fadeLeft(ctx, r);
  }).current;

  useResizeRedraw(canvas, draw);
  useEffect(() => {
    if (!lit) levels.current = levels.current.map((v) => v * 0.5);   // settle back slowly
    else levels.current = [];
    draw();
  }, [lit, draw]);
  useEffect(() => {
    if (!live) return;
    return levelBus.on((v) => {
      if (!litRef.current) return;
      levels.current = [...levels.current, v].slice(-90);
      draw();
    });
  }, [live, draw]);

  return (
    <div className={`scene-card ${className}`}>
      <canvas ref={canvas} className="scene-canvas" aria-hidden="true" />
      <div className="scene-content">{children}</div>
    </div>
  );
}

/** The Dictation tab's live strip: paper, a time ruler, and your voice as a pen line. */
export function RecorderStrip({ listening }: { listening: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const trace = useRef(new Trace());
  const on = useRef(listening);
  on.current = listening;
  const STEP = 3;

  const draw = useRef(() => {
    const el = canvas.current;
    if (!el) return;
    const ctx = fitCanvas(el);
    if (!ctx) return;
    const w = el.clientWidth, h = el.clientHeight;
    ctx.clearRect(0, 0, w, h);
    const r = { x: 28, y: 6, w: w - 56, h: h - 20 };
    const t = trace.current;
    const scroll = (t.count + t.slide()) * STEP;
    paintPaper(ctx, r, scroll, 6, 30, 0.025, 0.05);
    ctx.strokeStyle = "rgba(154,166,208,0.55)";            // a tick every second of paper
    const perSecond = STEP / 0.032, off = scroll % perSecond;
    ctx.beginPath();
    for (let x = off ? r.x + r.w - (perSecond - off) : r.x + r.w; x >= r.x; x -= perSecond) {
      ctx.moveTo(Math.round(x) + 0.5, r.y + r.h + 3); ctx.lineTo(Math.round(x) + 0.5, r.y + r.h + 7);
    }
    ctx.stroke();
    const penX = r.x + r.w - 2;
    const pts = tracePoints(t, penX, r.y + r.h - 2, r.h - 8, STEP);
    paintTrace(ctx, r, pts, C.cyan, null, !on.current);
    if (on.current) {
      paintPenHead(ctx, penX, r.y, r.y + r.h);
      const tip = pts[pts.length - 1] ?? { x: penX, y: r.y + r.h - 2 };
      paintPenTip(ctx, tip.x, tip.y, "listening");
    }
  }).current;

  useResizeRedraw(canvas, draw);
  useEffect(() => {
    const t = trace.current;
    if (listening) { t.clear(); t.running = true; } else { t.running = false; }
    draw();
    if (!listening) return;
    const offLevel = levelBus.on((v) => { t.push(v); if (reducedMotion()) draw(); });
    let raf = 0;
    const loop = () => { draw(); raf = requestAnimationFrame(loop); };
    if (!reducedMotion()) raf = requestAnimationFrame(loop);
    return () => { offLevel(); cancelAnimationFrame(raf); };
  }, [listening, draw]);

  return <canvas ref={canvas} className="recorder-strip" role="img" aria-label="Microphone level" />;
}

/** The window's background, behind every tab. */
export function Backdrop({ variant }: { variant: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const v = useRef(variant);
  v.current = variant;
  const draw = useRef(() => {
    const el = canvas.current;
    if (!el) return;
    const ctx = fitCanvas(el);
    if (ctx) paintBackdrop(ctx, el.clientWidth, el.clientHeight, v.current);
  }).current;
  useResizeRedraw(canvas, draw);
  useEffect(() => draw(), [variant, draw]);
  return <canvas ref={canvas} className="backdrop" aria-hidden="true" />;
}
