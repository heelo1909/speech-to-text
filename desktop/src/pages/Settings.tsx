import { useEffect, useMemo, useState } from "react";
import { Field, SwitchRow } from "../components/bits";
import { SceneCard } from "../components/canvases";
import { ld, type Settings } from "../lib/bridge";
import type { View } from "../lib/store";

const HOTKEYS = ["right ctrl", "right alt", "right shift", "right cmd", "caps lock", "scroll lock",
                 "pause", "insert", "f8", "f9", "f10"];
const LANGUAGES: [string, string][] = [["English", "en"], ["Detect automatically", "auto"]];
const MODELS: [string, string][] = [["Fast (large-v3-turbo)", "large-v3-turbo"], ["Most accurate (large-v3)", "large-v3"]];
const NOISE: [string, string][] = [["Off", "off"], ["Light", "light"], ["Strong", "strong"]];
const FIXES_HELP = "One per line, written as: what it hears = what to type. For example: chat gpt = ChatGPT";

interface Draft { cfg: Settings; words: string; fixes: string; games: string }

const toDraft = (cfg: Settings): Draft => ({
  cfg: { ...cfg },
  words: cfg.words.join("\n"),
  fixes: Object.entries(cfg.replacements).map(([k, v]) => `${k} = ${v}`).join("\n"),
  games: cfg.extra_games.join("\n"),
});

function parseFixes(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  text.split("\n").forEach((raw, i) => {
    const line = raw.trim();
    if (!line || line.startsWith("#")) return;
    if (!line.includes("=")) throw new Error(`Line ${i + 1} needs an = between what it hears and what to type.`);
    const [heard, ...rest] = line.split("=");
    const typed = rest.join("=").trim();
    if (!heard.trim() || !typed) throw new Error(`Line ${i + 1} needs words on both sides of the =.`);
    out[heard.trim()] = typed;
  });
  return out;
}

const lines = (s: string) => s.split("\n").map((x) => x.trim()).filter(Boolean);

function Select({ value, options, onChange, label }:
  { value: string; options: [string, string][]; onChange: (v: string) => void; label: string }) {
  const known = options.some(([, v]) => v === value);
  return (
    <select value={value} aria-label={label} onChange={(e) => onChange(e.target.value)}>
      {options.map(([text, v]) => <option key={v} value={v}>{text}</option>)}
      {!known && <option value={value}>{value} (from the settings file)</option>}
    </select>
  );
}

function UpdatesPanel({ view }: { view: View }) {
  const u = view.update;
  const version = u.current || view.hello?.version || "";
  const words = u.words || (u.state === "idle" ? "Not checked yet." : "");
  return (
    <div className="updates">
      <div className="updates-line">
        <span className="field-label">Version {version}</span>
        <span className={u.state === "error" ? "error-text" : "muted"} role="status">{words}</span>
      </div>
      {u.state === "downloading" && (
        <div className="update-bar" role="progressbar" aria-valuenow={u.percent ?? 0} aria-valuemin={0} aria-valuemax={100}>
          <span style={{ width: `${u.percent ?? 0}%` }} />
        </div>
      )}
      <div className="updates-actions">
        {u.state === "ready" ? (
          <button className="btn primary" onClick={() => ld().installUpdate()}>Restart to update to {u.version}</button>
        ) : u.state === "manual" ? (
          <button className="btn primary" onClick={() => ld().openDownloads()}>Download version {u.version}</button>
        ) : u.state !== "dev" ? (
          <button className="btn" disabled={u.state === "checking" || u.state === "downloading"}
                  onClick={() => ld().checkForUpdates()}>
            {u.state === "checking" ? "Checking…" : "Check for updates"}
          </button>
        ) : null}
      </div>
    </div>
  );
}

export function SettingsPage({ view }: { view: View }) {
  const saved = view.cfg!;
  const hello = view.hello!;
  const [draft, setDraft] = useState<Draft>(() => toDraft(saved));
  const [fixError, setFixError] = useState("");
  const [status, setStatus] = useState("");
  useEffect(() => { setDraft(toDraft(saved)); }, [view.savedAt]);          // re-sync after a save
  useEffect(() => { if (view.savedAt) setStatus("Saved."); }, [view.savedAt]);
  useEffect(() => { if (view.saveError) setStatus(view.saveError); }, [view.saveError]);

  const set = (patch: Partial<Settings>) => { setDraft((d) => ({ ...d, cfg: { ...d.cfg, ...patch } })); setStatus(""); };
  const dirty = useMemo(() => JSON.stringify(toDraft(saved)) !== JSON.stringify(draft), [saved, draft]);
  const c = draft.cfg;
  const keyName = (k: string) => hello.keyNames[k] ?? (k.length <= 3 ? k.toUpperCase() : k);
  const mics: [string, string][] = [["Windows default", ""], ...hello.microphones.map((m) => [m, m] as [string, string])];
  if (hello.isMac) mics[0] = ["System default", ""];

  function save() {
    let replacements: Record<string, string>;
    try {
      replacements = parseFixes(draft.fixes);
    } catch (e) {
      setFixError((e as Error).message);
      setStatus("Fix the corrections list, then save again.");
      return;
    }
    setFixError("");
    ld().apply({ ...c, words: lines(draft.words), extra_games: lines(draft.games), replacements });
  }

  return (
    <div className="page form-page">
      <SceneCard seed={37} options={{ horizon: 0.55, grid: false }} className="banner">
        <p className="banner-lead">Your hotkey, microphone, and how dictation behaves while you talk.</p>
      </SceneCard>
      <div className="form-scroll">
        <div className="form">
          <h2 className="section">Talking</h2>
          <Field label="Hotkey" help="Hold this key while you talk. Pick one your games don't use.">
            <Select label="Hotkey" value={c.hotkey} onChange={(v) => set({ hotkey: v })}
                    options={HOTKEYS.filter((k) => hello.isMac || k !== "right cmd").map((k) => [keyName(k), k])} />
          </Field>
          <Field label="Microphone" help="The default follows the input set in your system's sound settings.">
            <Select label="Microphone" value={c.microphone} onChange={(v) => set({ microphone: v })} options={mics} />
          </Field>
          <Field label="Language" help="English is faster and more accurate if it's all you speak.">
            <Select label="Language" value={c.language} onChange={(v) => set({ language: v })} options={LANGUAGES} />
          </Field>
          <Field label="Speech model" help="Most accurate is about twice as slow and uses more graphics memory. Try it if it often mishears you.">
            <Select label="Speech model" value={c.gpu_model} onChange={(v) => set({ gpu_model: v })} options={MODELS} />
          </Field>
          <Field label="Noise reduction" help="Turns down fans, hiss and game music. Whisper already handles most noise, so leave it off unless you're somewhere loud.">
            <Select label="Noise reduction" value={c.noise_reduction} onChange={(v) => set({ noise_reduction: v })} options={NOISE} />
          </Field>

          <h2 className="section">While you talk</h2>
          <SwitchRow title="Hands-free with a double tap" checked={c.hands_free} onChange={(on) => set({ hands_free: on })}
            help="Double-tap the hotkey to keep listening without holding it. Tap once more to finish, or press Esc to throw it away." />
          <SwitchRow title="Show the talk box" checked={c.show_talk_box} onChange={(on) => set({ show_talk_box: on })}
            help="A small box at the bottom of the screen shows it's listening." />
          <SwitchRow title="Show words as you speak" checked={c.live_preview} onChange={(on) => set({ live_preview: on })}
            help="Updates about once a second while you talk. Uses a little more GPU." />
          <SwitchRow title="Notes record computer audio" checked={c.note_computer_audio} onChange={(on) => set({ note_computer_audio: on })}
            help={navigator.userAgent.includes("Mac") ? "Not available on Mac yet: notes use the microphone only."
                  : "Shift + hotkey starts a note. Besides your mic, it records what's playing on this computer, like a call or a video, only while the note is on."} />
          <SwitchRow title="Beeps" checked={c.beeps} onChange={(on) => set({ beeps: on })}
            help="A short tone when it starts and stops listening." />

          <h2 className="section">Typing</h2>
          <SwitchRow title="Add a space after each dictation" checked={c.trailing_space} onChange={(on) => set({ trailing_space: on })}
            help="Keeps back-to-back dictations from running together." />

          <h2 className="section">Gaming</h2>
          <SwitchRow title="Game mode" checked={c.game_mode} onChange={(on) => set({ game_mode: on })}
            help="While VALORANT, Roblox or Minecraft is running, the grammar model pauses to free about 2 GB of graphics memory. It starts again when you close the game." />
          <SwitchRow title="Turn off dictation during games" checked={c.game_pause_dictation} disabled={!c.game_mode}
            onChange={(on) => set({ game_pause_dictation: on })}
            help="Ignore the hotkey while a game is running, so you can't start dictating by accident." />
          <Field label="Other games" help="One program name per line, like FortniteClient-Win64-Shipping.exe.">
            <textarea rows={2} value={draft.games} onChange={(e) => { setDraft({ ...draft, games: e.target.value }); setStatus(""); }} />
          </Field>

          <h2 className="section">Vocabulary</h2>
          <Field label="Words to listen for" help="One per line. Friends' names, your town and school, game terms: anything it mishears. Whisper listens for these while you talk.">
            <textarea rows={4} value={draft.words} onChange={(e) => { setDraft({ ...draft, words: e.target.value }); setStatus(""); }} />
          </Field>
          <Field label="Corrections" help={FIXES_HELP} error={fixError}>
            <textarea rows={4} value={draft.fixes} onChange={(e) => { setDraft({ ...draft, fixes: e.target.value }); setStatus(""); }} />
          </Field>

          <h2 className="section">Updates</h2>
          <UpdatesPanel view={view} />
          <SwitchRow title="Check for updates automatically" checked={c.check_updates !== false}
            onChange={(on) => set({ check_updates: on })}
            help="Looks for new versions on GitHub when the app starts and every few hours. Nothing about you is sent." />

          <h2 className="section">Startup</h2>
          <SwitchRow title={hello.isMac ? "Open at login" : "Start with Windows"} checked={view.startup}
            onChange={(on) => ld().setStartup(on)} help="Runs quietly in the background after you sign in. Applies right away." />
        </div>
      </div>
      <footer className="form-footer">
        <button className="btn primary" disabled={!dirty} onClick={save}>Save changes</button>
        <span className={view.saveError || fixError ? "error-text" : "muted"} role="status">{status}</span>
      </footer>
    </div>
  );
}
