// The talk box: a small chart recorder at the bottom of the screen while you talk. Graph
// paper scrolls under a pen fixed near the right edge; the pen draws how loud you are and
// its tip shows the state. Your latest words sit on the left, where the line fades.

import { createRoot } from "react-dom/client";
import { useEffect, useRef } from "react";
import { ld, type TalkMessage } from "./lib/bridge";
import { C, fitCanvas, ink, reducedMotion } from "./lib/colors";
import { paintPaper, paintPenHead, paintPenTip, paintTrace, tracePoints, Trace, type PenState } from "./lib/recorder";
import "./theme.css";
import "./app.css";

const W = 360, H = 44, STEP = 3, PEN_X = W - 24, TEXT_LEFT = 16, TEXT_RIGHT = W - 104;

type Mode = "hidden" | PenState;

function TalkBox() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const shell = useRef<HTMLDivElement>(null);
  const s = useRef({ mode: "hidden" as Mode, text: "", hint: "Listening", trace: new Trace(160),
                     started: 0, hideTimer: 0, raf: 0, feed: 0 });

  useEffect(() => {
    const st = s.current;
    const draw = () => {
      const el = canvas.current;
      if (!el) return;
      const ctx = fitCanvas(el);
      if (!ctx) return;
      ctx.clearRect(0, 0, W, H);
      const live = st.mode === "listening" || st.mode === "transcribing";
      const paper = { x: 1, y: 1, w: W - 2, h: H - 2 };
      ctx.save();
      ctx.beginPath(); ctx.roundRect(0.5, 0.5, W - 1, H - 1, 12); ctx.clip();
      paintPaper(ctx, paper, (st.trace.count + st.trace.slide()) * STEP, 6, 24, 0.035, 0.08);
      const pts = tracePoints(st.trace, PEN_X, H - 8, H - 18, STEP);
      paintTrace(ctx, paper, pts, C.cyan, TEXT_RIGHT, !live);
      if (live) paintPenHead(ctx, PEN_X, 6, H - 6);
      ctx.restore();
      const t = (performance.now() - st.started) / 1000;
      const pulse = reducedMotion() ? 1 : 0.675 + 0.325 * Math.cos((t / 1.4) * Math.PI * 2);
      const sweep = reducedMotion() ? 40 : ((t / 0.9) * 360) % 360;
      const tip = st.mode === "listening" && pts.length ? pts[pts.length - 1] : { x: PEN_X, y: H / 2 };
      if (st.mode !== "hidden") paintPenTip(ctx, tip.x, tip.y, st.mode, pulse, sweep);

      const hint = st.mode === "listening" ? !st.text : st.mode === "transcribing" ? !st.text : st.mode === "empty";
      const text = st.mode === "listening" ? st.text || st.hint
        : st.mode === "transcribing" ? st.text || "Finishing up"
        : st.mode === "empty" ? "Didn't catch any words" : st.text;
      ctx.font = "500 14px Barlow, 'Segoe UI', sans-serif";
      ctx.textBaseline = "middle";
      const room = TEXT_RIGHT - TEXT_LEFT;
      let shown = text;
      // Speech shows its latest words; an error shows its start, where the problem is named.
      if (ctx.measureText(shown).width > room) {
        if (st.mode === "error") {
          while (shown.length && ctx.measureText(shown + "…").width > room) shown = shown.slice(0, -1);
          shown += "…";
        } else {
          while (shown.length && ctx.measureText("…" + shown).width > room) shown = shown.slice(1);
          shown = "…" + shown;
        }
      }
      ctx.fillStyle = "rgba(0,0,0,0.4)";
      ctx.fillText(shown, TEXT_LEFT, H / 2 + 1);
      ctx.fillStyle = hint ? C.muted : st.mode === "error" ? "#FF8A9E" : C.text;
      ctx.fillText(shown, TEXT_LEFT, H / 2);
    };
    const loop = () => { draw(); st.raf = requestAnimationFrame(loop); };
    const animate = (on: boolean) => {
      cancelAnimationFrame(st.raf);
      if (on && !reducedMotion()) st.raf = requestAnimationFrame(loop); else draw();
    };
    const show = () => { shell.current?.classList.add("shown"); };
    const hideLater = (ms: number) => {
      clearTimeout(st.hideTimer);
      st.hideTimer = window.setTimeout(() => {
        shell.current?.classList.remove("shown");
        st.mode = "hidden";
        setTimeout(() => ld().talkHidden(), 140);       // after the fade
      }, ms);
    };
    const stopFeed = () => { clearInterval(st.feed); st.trace.running = false; };

    const off = ld().onTalk((m: TalkMessage) => {
      switch (m.type) {
        case "begin":
          clearTimeout(st.hideTimer); stopFeed();
          st.mode = "listening"; st.text = ""; st.hint = m.hint; st.started = performance.now();
          st.trace.clear(); st.trace.running = true;
          show(); animate(true); break;
        case "level":
          if (st.mode === "listening") { st.trace.push(m.value); if (reducedMotion()) draw(); }
          break;
        case "partial":
          if (st.mode === "listening" || st.mode === "transcribing") { st.text = m.text; draw(); }
          break;
        case "transcribing":
          st.mode = "transcribing"; st.started = performance.now();
          st.trace.running = true;
          st.feed = window.setInterval(() => st.trace.push(0), 32);   // the pen lifts; paper runs on
          animate(true); break;
        case "done":
          stopFeed(); st.mode = m.text ? "done" : "empty";
          st.text = m.text && m.note ? `Saved to Notes: ${m.text}` : m.text;
          animate(false); hideLater(m.text ? 1400 : 1600); break;
        case "error":
          stopFeed(); st.mode = "error"; st.text = m.text;
          show(); animate(false); hideLater(4000); break;
        case "cancel":
        case "dismiss":
          stopFeed(); animate(false); hideLater(0); break;
      }
    });
    draw();
    return () => { off(); cancelAnimationFrame(st.raf); stopFeed(); };
  }, []);

  return (
    <div ref={shell} className="talkbox" style={{ "--edge": ink(C.lavender, 0.42) } as React.CSSProperties}>
      <canvas ref={canvas} width={W} height={H} style={{ width: W, height: H }} aria-hidden="true" />
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<TalkBox />);
