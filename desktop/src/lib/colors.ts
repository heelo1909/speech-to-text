// Neon dusk tokens for canvas drawing (the CSS has the same values as variables).
export const C = {
  ink: "#070B1F", night: "#0B1230", panel: "#121B42", panelHi: "#1A2557", rule: "#28356F",
  text: "#EEF1FF", muted: "#9AA6D0", cyan: "#3EE6FF", violet: "#7B5CFF", magenta: "#E25BD6",
  rec: "#FF4FB8", lavender: "#B7C8FF", mint: "#5BF0C2", error: "#FF5C7A",
};

/** A hex colour with an alpha, as an rgba() string. */
export function ink(hex: string, alpha = 1): string {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${Math.max(0, Math.min(1, alpha))})`;
}

/** A canvas sized for the screen's pixel density; returns the context in CSS pixels. */
export function fitCanvas(canvas: HTMLCanvasElement): CanvasRenderingContext2D | null {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

/** Small seeded random numbers, so each scene looks the same every time it's drawn. */
export function seeded(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const reducedMotion = (): boolean =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
