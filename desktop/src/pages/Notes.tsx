// Notes: dictations kept here instead of typed into another app. Hold Shift with your
// hotkey to take one. They're saved on this computer and survive a restart.

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { SceneCard } from "../components/canvases";
import { ld, type Note } from "../lib/bridge";
import type { View } from "../lib/store";

function when(note: Note): string {
  const d = new Date(note.created * 1000);
  const today = new Date();
  const sameDay = d.toDateString() === today.toDateString();
  const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return sameDay ? `Today, ${time}` : `${d.toLocaleDateString([], { day: "numeric", month: "short" })}, ${time}`;
}

/** The note's text with search matches marked. */
function highlight(text: string, query: string): ReactNode {
  const q = query.trim();
  if (!q) return text;
  const parts: ReactNode[] = [];
  const lower = text.toLowerCase(), needle = q.toLowerCase();
  let i = 0, k = 0;
  for (let at = lower.indexOf(needle); at >= 0; at = lower.indexOf(needle, i)) {
    if (at > i) parts.push(text.slice(i, at));
    parts.push(<mark key={k++}>{text.slice(at, at + q.length)}</mark>);
    i = at + q.length;
  }
  parts.push(text.slice(i));
  return parts;
}

function NoteCard({ note, query, grammarReady, problem, onTidy }:
  { note: Note; query: string; grammarReady: boolean; problem: string; onTidy: (id: string) => void }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(note.text);
  const [tidying, setTidying] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { setTidying(false); if (!editing) setDraft(note.text); }, [note.text, note.edited]);
  useEffect(() => { if (problem) setTidying(false); }, [problem]);
  useEffect(() => {
    if (!confirming) return;
    const t = setTimeout(() => setConfirming(false), 4000);
    return () => clearTimeout(t);
  }, [confirming]);
  useEffect(() => {
    if (editing && box.current) {
      box.current.focus();
      box.current.setSelectionRange(box.current.value.length, box.current.value.length);
    }
  }, [editing]);

  const save = () => {
    const text = draft.trim();
    if (text && text !== note.text) ld().noteUpdate(note.id, text);
    setEditing(false);
  };
  const cancel = () => { setDraft(note.text); setEditing(false); };

  return (
    <li className="note">
      <div className="note-meta muted">
        <span>{when(note)}</span>
        {note.grammar && <span className="note-tag">tidied</span>}
        {note.edited && <span className="note-tag">edited</span>}
      </div>
      {editing ? (
        <textarea ref={box} className="note-editor" value={draft} aria-label="Edit note" rows={Math.min(8, Math.max(2, Math.ceil(draft.length / 70)))}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") { e.preventDefault(); cancel(); }
                    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); save(); }
                  }} />
      ) : (
        <p className="note-text" onDoubleClick={() => setEditing(true)}
           title={note.grammar && note.raw !== note.text ? `What Whisper heard: ${note.raw}` : undefined}>
          {highlight(note.text, query)}
        </p>
      )}
      {problem && <p className="muted note-problem" role="status">{problem}</p>}
      <div className="note-actions">
        {editing ? (
          <>
            <button className="btn primary small" onClick={save}>Save</button>
            <button className="btn ghost" onClick={cancel}>Cancel</button>
            <span className="muted">Ctrl+Enter saves, Esc cancels</span>
          </>
        ) : (
          <>
            <button className="btn ghost" onClick={() => setEditing(true)}>Edit</button>
            <button className="btn ghost" disabled={tidying || !grammarReady}
                    title={grammarReady ? "Fix punctuation and grammar with the grammar model" : "Needs the grammar model (Cleanup tab)"}
                    onClick={() => { setTidying(true); onTidy(note.id); }}>
              {tidying ? "Tidying…" : "Tidy"}
            </button>
            <button className={`btn ghost${confirming ? " danger" : ""}`}
                    onClick={() => (confirming ? ld().noteDelete(note.id) : setConfirming(true))}>
              {confirming ? "Delete this note?" : "Delete"}
            </button>
          </>
        )}
      </div>
    </li>
  );
}

export function NotesPage({ view, keyName }: { view: View; keyName: string }) {
  const [query, setQuery] = useState("");
  const [problemFor, setProblemFor] = useState<{ words: string; at: number } | null>(null);
  const lastTidy = useRef("");
  const grammarReady = view.grammar.state === "ready" && !!view.cfg?.grammar;
  const shiftKey = "Shift";

  useEffect(() => {
    if (!view.noteProblem) return;
    setProblemFor(view.noteProblem);
    const t = setTimeout(() => setProblemFor(null), 6000);
    return () => clearTimeout(t);
  }, [view.noteProblem]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? view.notes.filter((n) => n.text.toLowerCase().includes(q)) : view.notes;
  }, [view.notes, query]);

  return (
    <div className="page form-page">
      <SceneCard seed={53} options={{ horizon: 0.55, grid: false }} className="banner">
        <p className="banner-lead">Press {shiftKey} + {keyName} to start a note, and {keyName} again to stop.
          {view.cfg?.note_computer_audio && !navigator.userAgent.includes("Mac") ? " It records your mic and what's playing on this computer." : ""} Notes stay on this computer.</p>
      </SceneCard>
      <div className="notes-bar">
        <input type="text" className="notes-search" placeholder="Search notes" aria-label="Search notes"
               value={query} onChange={(e) => setQuery(e.target.value)} />
        <span className="muted">
          {query.trim() ? `${shown.length} of ${view.notes.length}` : `${view.notes.length} ${view.notes.length === 1 ? "note" : "notes"}`}
        </span>
      </div>
      <div className="form-scroll notes-scroll">
        {view.notes.length === 0 ? (
          <div className="notes-empty">
            <p className="field-label">No notes yet.</p>
            <p className="muted">
              Hold <kbd>{shiftKey}</kbd> and <kbd>{keyName}</kbd>, say what you want to remember, and let go.
              It lands here instead of being typed. Double-tap {keyName} while holding {shiftKey} for a long one.
            </p>
          </div>
        ) : shown.length === 0 ? (
          <p className="muted">No notes match "{query.trim()}".</p>
        ) : (
          <ul className="notes">
            {shown.map((n) => (
              <NoteCard key={n.id} note={n} query={query} grammarReady={grammarReady}
                        problem={problemFor && lastTidy.current === n.id ? problemFor.words : ""}
                        onTidy={(id) => { lastTidy.current = id; setProblemFor(null); ld().noteTidy(id); }} />
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
