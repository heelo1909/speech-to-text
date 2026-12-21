import { useState } from "react";
import { StatusChip, SwitchRow } from "../components/bits";
import { SceneCard } from "../components/canvases";
import { ld, type Settings } from "../lib/bridge";
import type { View } from "../lib/store";

const TARGETS: [string, string][] = [["Any app", ""], ["Discord", "discord"], ["Word", "winword"], ["VS Code", "code"]];
const SHORT: Record<string, string> = {
  off: "Off", starting: "Starting", ready: "Ready", paused: "Paused", error: "Needs attention", missing: "Not set up",
};

export function CleanupPage({ view }: { view: View }) {
  const cfg = view.cfg!;
  const g = view.grammar;
  const [text, setText] = useState("");
  const [target, setTarget] = useState("");
  const [busy, setBusy] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const set = (patch: Partial<Settings>) => ld().apply(patch);    // these apply right away

  let help = g.words;
  if (g.state === "ready") help = `${g.words}. Runs on your graphics card. Nothing you say leaves this computer.`;
  else if (g.state === "paused") help = `${g.words}, so the game gets the graphics memory. It starts again by itself when you close the game.`;
  else if (g.state === "off") help = "Off, so it isn't using any graphics memory. Turn on \"Fix grammar and punctuation\" below to start it.";

  const t = view.tried;
  let note = "";
  if (t && !busy) {
    const took = `${t.latency.toFixed(2)} s`;
    note = t.changed ? `Cleaned up by the grammar model in ${took}.`
      : !cfg.grammar ? "Grammar fixing is off, so only names and your corrections were applied."
      : g.state !== "ready" ? "The grammar model isn't ready yet, so only names and your corrections were applied."
      : `Kept as it was (${took}). Either it was already fine, or the model's version changed too much to trust.`;
  }

  return (
    <div className="page form-page">
      <SceneCard seed={23} options={{ horizon: 0.55, grid: false }} className="banner">
        <p className="banner-lead">Choose what gets fixed after Whisper hears you, and try it on your own words.</p>
      </SceneCard>
      <div className="form-scroll">
        <div className="form">
          <div className="inline-status"><span className="field-label">Grammar model</span>
            <StatusChip state={g.state} text={SHORT[g.state] ?? g.state} chip={false} /></div>
          <p className={g.state === "error" ? "error-text" : "muted"}>{help}</p>
          {(g.state === "missing" || downloading) && (
            <div><button className="btn primary" disabled={downloading && g.state !== "missing"}
                         onClick={() => { setDownloading(true); ld().setupGrammar(); }}>
              {downloading && g.state !== "missing" ? "Downloading…" : "Download the grammar model"}
            </button></div>
          )}

          <h2 className="section">What gets fixed</h2>
          <SwitchRow title="Fix grammar and punctuation" checked={cfg.grammar} onChange={(on) => set({ grammar: on })}
            help={<>Punctuation, capitals and grammar, minus the ums. Say "3, no wait, 4" and it types 4. Uses about 2 GB of graphics memory while on.</>} />
          <SwitchRow title="Keep my slang" checked={cfg.keep_slang} disabled={!cfg.grammar} onChange={(on) => set({ keep_slang: on })}
            help="Leaves ngl, lowkey, gonna and fr as you said them. Off writes them out in full." />
          <SwitchRow title="Match tone to the app" checked={cfg.match_tone} disabled={!cfg.grammar} onChange={(on) => set({ match_tone: on })}
            help="Casual in Discord and game chat, full sentences in Word and Outlook." />
          <SwitchRow title="Fix names and places" checked={cfg.fix_names} onChange={(on) => set({ fix_names: on })}
            help="YouTube, iPhone, Valorant and 600 countries, capitals and cities, spelled right. Add your own town and friends in Settings." />
          <p className="muted">Changes apply right away.</p>

          <h2 className="section">Try it</h2>
          <textarea value={text} onChange={(e) => setText(e.target.value)} aria-label="Text to clean up" rows={3}
                    placeholder="Type something messy, like: um so i was gonna say we meet at 3 no wait 4 lol" />
          <div className="try-controls">
            <span className="field-label">Going into</span>
            <select value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Going into">
              {TARGETS.map(([label, value]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <button className="btn primary" disabled={busy}
                    onClick={() => { if (text.trim()) { setBusy(true); ld().tryCleanup(text, target); } }}
                    onTransitionEnd={() => {}}>
              {busy ? "Cleaning up…" : "Clean it up"}
            </button>
          </div>
          <TryResult view={view} busy={busy} onDone={() => setBusy(false)} note={note} />
        </div>
      </div>
    </div>
  );
}

function TryResult({ view, busy, onDone, note }: { view: View; busy: boolean; onDone: () => void; note: string }) {
  const [seen, setSeen] = useState(view.tried);
  if (busy && view.tried !== seen) { setSeen(view.tried); onDone(); }
  if (!view.tried) return <p className="result hint">The cleaned-up version shows up here.</p>;
  return (
    <div className="try-result" aria-live="polite">
      <p className="result">{view.tried.text}</p>
      <p className="muted">{note}</p>
    </div>
  );
}
