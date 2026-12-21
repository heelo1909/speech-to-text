// Small building blocks shared by the tabs.

import { useId, type ReactNode } from "react";

const LAMP: Record<string, string> = {
  loading: "var(--muted)", ready: "var(--mint)", listening: "var(--rec)", transcribing: "var(--cyan)",
  error: "var(--error)", off: "var(--muted)", starting: "var(--cyan)", missing: "var(--error)",
  paused: "var(--muted)",
};

/** A lamp and a word. The word always says the state, so colour is never the only cue. */
export function StatusChip({ state, text, chip = true }: { state: string; text: string; chip?: boolean }) {
  return (
    <span className={chip ? "status-chip" : "status-inline"} role="status" aria-label={`Status: ${text}`}>
      <span className="lamp" style={{ "--lamp": LAMP[state] ?? "var(--muted)" } as React.CSSProperties} />
      {text}
    </span>
  );
}

/** The app's mark: a tiny polar plot with a cyan trace and one magenta point, glowing. */
export function AppMark({ size = 30 }: { size?: number }) {
  const id = useId();
  return (
    <svg width={size} height={size} viewBox="0 0 30 30" aria-hidden="true">
      <defs>
        <radialGradient id={id}><stop offset="0" stopColor="#7B5CFF" stopOpacity="0.35" /><stop offset="1" stopColor="#7B5CFF" stopOpacity="0" /></radialGradient>
      </defs>
      <circle cx="15" cy="15" r="13.5" fill={`url(#${id})`} stroke="#B7C8FF" strokeOpacity="0.8" strokeWidth="1.2" />
      <g stroke="#B7C8FF" strokeOpacity="0.4" fill="none">
        <circle cx="15" cy="15" r="7.8" />
        <path d="M1.5 15h27M15 1.5v27" />
      </g>
      <path d="M3.5 15 Q7.3 10.7 9.3 10.7 T15 15 T20.7 19.3 T26.5 15" fill="none" stroke="#3EE6FF" strokeWidth="1.5" />
      <circle cx="20.7" cy="9.3" r="2.6" fill="#E25BD6" />
    </svg>
  );
}

export function Switch({ checked, onChange, label, disabled }:
  { checked: boolean; onChange: (on: boolean) => void; label: string; disabled?: boolean }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} className="switch"
            disabled={disabled} onClick={() => onChange(!checked)}>
      <span className="track" /><span className="knob" />
    </button>
  );
}

/** A switch with its title and a line of help, the whole row clickable. */
export function SwitchRow({ title, help, checked, onChange, disabled }:
  { title: string; help: ReactNode; checked: boolean; onChange: (on: boolean) => void; disabled?: boolean }) {
  return (
    <div className={`switch-row${disabled ? " disabled" : ""}`}
         onClick={(e) => { if (!disabled && !(e.target as HTMLElement).closest(".switch")) onChange(!checked); }}>
      <div className="switch-text">
        <div className="field-label">{title}</div>
        <div className="muted">{help}</div>
      </div>
      <Switch checked={checked} onChange={onChange} label={title} disabled={disabled} />
    </div>
  );
}

export function Field({ label, help, children, error }:
  { label: string; help?: ReactNode; children: ReactNode; error?: string }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {error ? <span className="error-text">{error}</span> : help ? <span className="muted">{help}</span> : null}
    </label>
  );
}

export function CopyIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" aria-hidden="true">
      <rect x="7" y="7" width="9.5" height="9.5" rx="2" /><rect x="3.5" y="3.5" width="9.5" height="9.5" rx="2" />
    </svg>
  );
}

export function CheckIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="var(--mint)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4.5 10.5 8.5 14.5 15.5 6" />
    </svg>
  );
}
