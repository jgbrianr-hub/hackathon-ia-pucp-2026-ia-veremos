import type { Level } from "./crops";

// Status palette (fixed): never reused for magnitude scales.
export const STATUS: Record<Level, { color: string; label: string; icon: string }> = {
  good: { color: "#0aac23", label: "Apto", icon: "✓" },
  warning: { color: "#fbb315", label: "Con riesgo", icon: "!" },
  critical: { color: "#dc3c3d", label: "No apto", icon: "✕" },
};

type Rgb = [number, number, number];
const hex = (h: string): Rgb => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as Rgb;
const toHex = (c: Rgb) => `#${c.map((x) => Math.round(x).toString(16).padStart(2, "0")).join("")}`;
const mix = (a: string, b: string, t: number) => {
  const [x, y] = [hex(a), hex(b)];
  return toHex(x.map((v, i) => v + (y[i] - v) * Math.min(1, Math.max(0, t))) as Rgb);
};

export type Scale = { min: number; max: number; unit: string; color: (v: number) => string };

// Diverging blue ↔ red with a neutral gray at 0 °C, where frost starts.
const BLUE = "#1757ac";
const NEUTRAL = "#efefef";
const RED = "#c42b2c";
export const temperatureScale: Scale = {
  min: -15,
  max: 15,
  unit: "°C",
  color: (t) => (t < 0 ? mix(NEUTRAL, BLUE, -t / 15) : mix(NEUTRAL, RED, t / 15)),
};

// Sequential single hue (blue), light → dark.
const sequential = (min: number, max: number, unit: string): Scale => ({
  min,
  max,
  unit,
  color: (v) => mix("#cce3fd", "#0e3d7e", (v - min) / (max - min)),
});
export const humidityScale = sequential(0, 100, "%");
export const windScale = sequential(0, 60, "km/h");
