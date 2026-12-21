import { useState } from "react";
import { AppMark, StatusChip } from "./components/bits";
import { Backdrop } from "./components/canvases";
import { CleanupPage } from "./pages/Cleanup";
import { DictationPage } from "./pages/Dictation";
import { NotesPage } from "./pages/Notes";
import { SettingsPage } from "./pages/Settings";
import { useEngine } from "./lib/store";

const TABS = ["Dictation", "Notes", "Cleanup", "Settings"];
const WORDS: Record<string, string> = { loading: "Loading", error: "Needs attention" };

export function App() {
  const { view, ready, clearHistory } = useEngine();
  const [tab, setTab] = useState(0);
  const { state, detail } = view.state;
  const keyName = view.cfg ? view.hello?.keyNames[view.cfg.hotkey] ?? view.cfg.hotkey : "the hotkey";
  let status = state === "ready" || state === "listening" || state === "transcribing"
    ? detail || state : WORDS[state] ?? state;
  if (state === "ready" && view.game) status = `${detail} · game mode`;

  return (
    <div className="app">
      <Backdrop variant={tab} />
      <header className="header">
        <div className="title"><AppMark /><h1>Local Dictation</h1></div>
        <StatusChip state={state} text={status} />
      </header>
      <nav className="tabs" role="tablist">
        {TABS.map((name, i) => (
          <button key={name} role="tab" aria-selected={tab === i} className="tab" onClick={() => setTab(i)}>{name}</button>
        ))}
      </nav>
      <main className="content">
        {!ready || !view.cfg || !view.hello ? (
          tab === 0 ? <DictationPage view={view} keyName={keyName} clearHistory={clearHistory} />
                    : <p className="muted waiting">Waiting for the speech engine to start…</p>
        ) : tab === 0 ? <DictationPage view={view} keyName={keyName} clearHistory={clearHistory} />
          : tab === 1 ? <NotesPage view={view} keyName={keyName} />
          : tab === 2 ? <CleanupPage view={view} />
          : <SettingsPage view={view} />}
      </main>
    </div>
  );
}
