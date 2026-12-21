import { useState } from "react";
import { CheckIcon, CopyIcon } from "../components/bits";
import { RecorderStrip, SceneCard } from "../components/canvases";
import { SpeedChart } from "../components/SpeedChart";
import { ld, type Entry } from "../lib/bridge";
import { median, typedNote, words, type View } from "../lib/store";

function HistoryRow({ entry }: { entry: Entry }) {
  const [copied, setCopied] = useState(false);
  return (
    <li className="history-row">
      <time className="muted tabular">
        {new Date(entry.time * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
      </time>
      <div className="history-body">
        <p className="history-text" title={entry.grammar ? `What Whisper heard: ${entry.raw}` : undefined}>{entry.text}</p>
        <p className="muted">{typedNote(entry)}</p>
      </div>
      <button className="icon-btn" aria-label="Copy this dictation" title={copied ? "Copied" : "Copy"}
              onClick={() => { ld().copy(entry.text); setCopied(true); setTimeout(() => setCopied(false), 1400); }}>
        {copied ? <CheckIcon /> : <CopyIcon />}
      </button>
    </li>
  );
}

function EmptyPlot() {
  const dots = [[0.12, 0.2], [0.26, 0.38], [0.4, 0.33], [0.55, 0.6], [0.68, 0.55], [0.82, 0.8], [0.93, 0.74]];
  return (
    <svg width="150" height="64" viewBox="0 0 150 64" aria-hidden="true">
      <g stroke="#9AA6D0" strokeOpacity="0.45"><path d="M6 58H146M6 58V4" />
        {[1, 2, 3, 4, 5, 6].map((i) => <path key={i} d={`M${6 + (140 * i) / 7} 58v3`} />)}</g>
      <path d="M10 50 142 10" stroke="#9AA6D0" strokeOpacity="0.5" strokeDasharray="3 3" />
      {dots.map(([fx, fy], i) => (
        <circle key={i} cx={8 + fx * 134} cy={54 - fy * 44} r="2.6" fill={i === 5 ? "#3EE6FF" : "rgba(238,241,255,0.35)"} />
      ))}
    </svg>
  );
}

export function DictationPage({ view, keyName, clearHistory }: { view: View; keyName: string; clearHistory: () => void }) {
  const { state, detail } = view.state;
  const listening = state === "listening";
  const last = view.history[0];
  const showingResult = !listening && state !== "transcribing" && !!last && Date.now() / 1000 - last.time < 600;

  let transcript = `Hold ${keyName} and start talking.`, hint = true;
  let caption = "Let go when you're done. It types wherever your cursor is.", captionError = false;
  if (state === "loading") {
    transcript = "Getting ready…";
    caption = detail || "Loading the speech model. This takes a few seconds.";
  } else if (listening) {
    const note = detail.startsWith("Note"), free = note || detail.startsWith("Hands-free");
    transcript = view.partial || (note ? "Taking a note…" : free ? "Listening hands-free…" : "Listening…");
    hint = !view.partial;
    caption = (free ? `Press ${keyName} when you're done, or Esc to throw it away.`
                    : `Let go of ${keyName} when you're done.`)
      + (note ? (detail.includes("computer") ? " Recording your mic and this computer's audio into Notes."
                                              : " Recording your mic into Notes.") : "");
  } else if (state === "transcribing") {
    transcript = view.partial || "Finishing up…";
    hint = !view.partial;
    caption = detail === "Fixing grammar" ? "Fixing grammar…" : "Finishing up…";
  } else if (state === "error") {
    caption = detail; captionError = true;
  } else if (showingResult) {
    transcript = last.text || "Didn't catch any words.";
    hint = !last.text;
    caption = last.text ? typedNote(last) : "Try again a little closer to the microphone, or check the microphone in Settings.";
  }

  const n = view.history.length;
  return (
    <div className="page dictation-page">
      <SceneCard seed={11} live lit={listening} className="live-card">
        <div className="live-words">
          <p className={hint ? "transcript hint" : "transcript"} aria-live="polite">{transcript}</p>
          <p className={captionError ? "error-text" : "muted"}>{caption}</p>
        </div>
        <RecorderStrip listening={listening} />
      </SceneCard>

      <h2 className="section">This session</h2>
      <div className="panel session">
        <div className="stat"><b>{n}</b><span className="muted">Dictations</span></div>
        <div className="stat"><b>{view.history.reduce((s, e) => s + words(e), 0)}</b><span className="muted">Words</span></div>
        <div className="stat"><b>{n ? `${median(view.history.map((e) => e.latency)).toFixed(2)} s` : "–"}</b>
          <span className="muted">Typical time</span></div>
        <SpeedChart history={view.history} />
      </div>

      <div className="history-head">
        <h2 className="section">History</h2>
        {n > 0 && <button className="btn ghost" aria-label="Clear history" onClick={clearHistory}>Clear</button>}
      </div>
      {n === 0 ? (
        <div className="history-empty">
          <EmptyPlot />
          <p className="muted">Your dictations show up here. They're kept until you quit and never saved to disk.</p>
        </div>
      ) : (
        <ul className="history">{view.history.map((e) => <HistoryRow key={e.time + e.text} entry={e} />)}</ul>
      )}
    </div>
  );
}
