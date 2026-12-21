// What the engine sends and what pages can ask for, as exposed by electron/preload.cjs.

export type EngineState = "loading" | "ready" | "listening" | "transcribing" | "error";
export type GrammarState = "off" | "paused" | "starting" | "ready" | "error" | "missing";

export interface Settings {
  hotkey: string;
  microphone: string;
  device: string;
  gpu_model: string;
  cpu_model: string;
  language: string;
  show_talk_box: boolean;
  live_preview: boolean;
  beeps: boolean;
  min_seconds: number;
  trailing_space: boolean;
  hands_free: boolean;
  note_computer_audio: boolean;
  noise_reduction: string;
  game_mode: boolean;
  game_pause_dictation: boolean;
  extra_games: string[];
  check_updates: boolean;
  grammar: boolean;
  grammar_model: string;
  keep_slang: boolean;
  match_tone: boolean;
  fix_names: boolean;
  words: string[];
  replacements: Record<string, string>;
}

export interface Note {
  id: string;
  text: string;
  raw: string;
  grammar: boolean;
  seconds: number;
  created: number;
  edited: number | null;
}

export interface Entry {
  note?: boolean;
  text: string;
  raw: string;
  grammar: boolean;
  seconds: number;
  latency: number;
  app: string;
  time: number;
}

export interface UpdateStatus {
  state: "idle" | "dev" | "checking" | "none" | "downloading" | "ready" | "manual" | "error";
  current: string;
  version?: string;
  percent?: number;
  words?: string;
}

export interface Hello {
  version: string;
  platform: string;
  cfg: Settings;
  microphones: string[];
  keyNames: Record<string, string>;
  isMac: boolean;
  notes: Note[];
}

export interface Snapshot {
  hello: Hello | null;
  cfg: Settings | null;
  state: { state: EngineState; detail: string };
  grammar: { state: GrammarState; words: string };
  game: string;
  history: Entry[];
  startup: boolean;
  notes: Note[];
  update: UpdateStatus;
}

export type EngineMessage =
  | ({ type: "hello" } & Hello)
  | { type: "state"; state: EngineState; detail: string }
  | { type: "level"; value: number }
  | { type: "partial"; text: string }
  | { type: "dictated"; entry: Entry }
  | { type: "grammar"; state: GrammarState; words: string }
  | { type: "tried"; result: { raw: string; text: string; changed: boolean; latency: number } }
  | { type: "game"; name: string }
  | { type: "saved"; cfg: Settings }
  | { type: "error"; message: string; about?: string }
  | { type: "startup"; on: boolean }
  | { type: "notes"; notes: Note[] }
  | { type: "noteProblem"; words: string }
  | ({ type: "update" } & UpdateStatus);

export type TalkMessage =
  | { type: "begin"; hint: string; note?: boolean }
  | { type: "level"; value: number }
  | { type: "partial"; text: string }
  | { type: "transcribing" }
  | { type: "done"; text: string; note?: boolean }
  | { type: "error"; text: string }
  | { type: "cancel" }
  | { type: "dismiss" };

interface Bridge {
  snapshot(): Promise<Snapshot>;
  onEngine(callback: (msg: EngineMessage) => void): () => void;
  apply(cfg: Partial<Settings>): void;
  tryCleanup(text: string, app: string): void;
  setupGrammar(): void;
  noteUpdate(id: string, text: string): void;
  noteDelete(id: string): void;
  noteTidy(id: string): void;
  setStartup(on: boolean): Promise<boolean>;
  checkForUpdates(): void;
  installUpdate(): void;
  openDownloads(): void;
  clearHistory(): void;
  copy(text: string): void;
  openLog(): void;
  onTalk(callback: (msg: TalkMessage) => void): () => void;
  talkHidden(): void;
}

declare global {
  interface Window {
    ld: Bridge;
  }
}

export const ld = (): Bridge => window.ld;
