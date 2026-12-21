// The main window's view of the engine: one snapshot that engine messages keep current.
// Mic levels (about 31 a second) skip React entirely and go straight to the canvases.

import { useEffect, useReducer, useState } from "react";
import { ld, type EngineMessage, type Entry, type Snapshot } from "./bridge";

type Listener = (v: number) => void;
const listeners = new Set<Listener>();
export const levelBus = {
  on(fn: Listener) { listeners.add(fn); return () => { listeners.delete(fn); }; },
  emit(v: number) { listeners.forEach((fn) => fn(v)); },
};

export interface View extends Snapshot {
  partial: string;
  tried: { raw: string; text: string; changed: boolean; latency: number } | null;
  saveError: string;
  savedAt: number;
  noteProblem: { words: string; at: number } | null;
}

const EMPTY: View = {
  hello: null, cfg: null, state: { state: "loading", detail: "Starting the speech engine" },
  grammar: { state: "off", words: "Off" }, game: "", history: [], startup: false,
  partial: "", tried: null, saveError: "", savedAt: 0, notes: [], noteProblem: null,
  update: { state: "idle", current: "" },
};

type Action = { kind: "snapshot"; snap: Snapshot } | { kind: "msg"; msg: EngineMessage } | { kind: "clear" };

function reduce(v: View, a: Action): View {
  if (a.kind === "snapshot") return { ...v, ...a.snap };
  if (a.kind === "clear") return { ...v, history: [] };
  const m = a.msg;
  switch (m.type) {
    case "hello": return { ...v, hello: m, cfg: m.cfg, notes: m.notes ?? v.notes };
    case "notes": return { ...v, notes: m.notes };
    case "update": { const { type: _t, ...status } = m; return { ...v, update: status }; }
    case "noteProblem": return { ...v, noteProblem: { words: m.words, at: Date.now() } };
    case "state": return { ...v, state: { state: m.state, detail: m.detail },
                           partial: m.state === "listening" ? "" : v.partial };
    case "partial": return { ...v, partial: m.text };
    case "dictated": return { ...v, history: [m.entry, ...v.history].slice(0, 200), partial: "" };
    case "grammar": return { ...v, grammar: { state: m.state, words: m.words } };
    case "tried": return { ...v, tried: m.result };
    case "game": return { ...v, game: m.name };
    case "saved": return { ...v, cfg: m.cfg, saveError: "", savedAt: Date.now() };
    case "error": return m.about === "settings" ? { ...v, saveError: m.message } : v;
    case "startup": return { ...v, startup: m.on };
    default: return v;
  }
}

export function useEngine() {
  const [view, dispatch] = useReducer(reduce, EMPTY);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const off = ld().onEngine((msg) => {
      if (msg.type === "level") levelBus.emit(msg.value);
      else dispatch({ kind: "msg", msg });
    });
    ld().snapshot().then((snap) => { dispatch({ kind: "snapshot", snap }); setReady(true); });
    return off;
  }, []);
  return { view, ready, clearHistory: () => { ld().clearHistory(); dispatch({ kind: "clear" }); } };
}

export function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b);
  return s.length ? s[Math.floor(s.length / 2)] : 0;
}

export const words = (e: Entry) => (e.text.trim() ? e.text.trim().split(/\s+/).length : 0);

const APP_NAMES: Record<string, string> = {
  discord: "Discord", chrome: "Chrome", msedge: "Edge", firefox: "Firefox", notepad: "Notepad",
  code: "VS Code", winword: "Word", excel: "Excel", powerpnt: "PowerPoint", outlook: "Outlook",
  olk: "Outlook", explorer: "File Explorer", robloxplayerbeta: "Roblox",
  "valorant-win64-shipping": "Valorant", javaw: "Minecraft", "minecraft.windows": "Minecraft",
  steam: "Steam", steamwebhelper: "Steam", slack: "Slack", teams: "Teams", "ms-teams": "Teams",
  windowsterminal: "Terminal", electron: "Local Dictation", "local dictation": "Local Dictation",
};

export function friendlyApp(stem: string): string {
  if (!stem) return "";
  return APP_NAMES[stem.toLowerCase()] ?? stem.charAt(0).toUpperCase() + stem.slice(1);
}

export function typedNote(e: Entry): string {
  if (e.note) return `Saved to Notes in ${e.latency.toFixed(2)} s` + (e.grammar ? ", grammar fixed" : "");
  const app = friendlyApp(e.app);
  const note = app ? `Typed into ${app} in ${e.latency.toFixed(2)} s` : `Typed in ${e.latency.toFixed(2)} s`;
  return note + (e.grammar ? ", grammar fixed" : "");
}
