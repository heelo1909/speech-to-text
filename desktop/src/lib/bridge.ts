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
  noise_reduction: string;
  game_mode: boolean;
  game_pause_dictation: boolean;
  extra_games: string[];
  grammar: boolean;
  grammar_model: string;
  keep_slang: boolean;
  match_tone: boolean;
  fix_names: boolean;
  words: string[];
  replacements: Record<string, string>;
}

export interface Entry {
  text: string;
  raw: string;
  grammar: boolean;
  seconds: number;
  latency: number;
  app: string;
  time: number;
}

export interface Hello {
  version: string;
  platform: string;
  cfg: Settings;
  microphones: string[];
  keyNames: Record<string, string>;
  isMac: boolean;
}

export interface Snapshot {
  hello: Hello | null;
  cfg: Settings | null;
  state: { state: EngineState; detail: string };
  grammar: { state: GrammarState; words: string };
  game: string;
  history: Entry[];
  startup: boolean;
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
  | { type: "startup"; on: boolean };

export type TalkMessage =
  | { type: "begin"; hint: string }
  | { type: "level"; value: number }
  | { type: "partial"; text: string }
  | { type: "transcribing" }
  | { type: "done"; text: string }
  | { type: "error"; text: string }
  | { type: "cancel" }
  | { type: "dismiss" };

interface Bridge {
  snapshot(): Promise<Snapshot>;
  onEngine(callback: (msg: EngineMessage) => void): () => void;
  apply(cfg: Partial<Settings>): void;
  tryCleanup(text: string, app: string): void;
  setupGrammar(): void;
  setStartup(on: boolean): Promise<boolean>;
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
