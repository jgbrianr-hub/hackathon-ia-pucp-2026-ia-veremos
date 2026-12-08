import { CELLS } from "./grid";
import type { DayValues, Forecast } from "./forecast";

export type Level = "good" | "warning" | "critical";

export type Crop = {
  id: string;
  name: string;
  frost: number; // °C: daily min at or below this damages the crop
  heat: number; // °C: daily max at or above this damages the crop
  optLow: number; // °C: optimal daily mean range
  optHigh: number;
};

// shortcut: reference thresholds from general agronomy literature, not calibrated per variety or
// growth stage; validate with INIA / Agencia Agraria Áncash before real use.
export const CROPS: Crop[] = [
  { id: "papa", name: "Papa", frost: -2, heat: 30, optLow: 10, optHigh: 20 },
  { id: "maiz", name: "Maíz", frost: 0, heat: 35, optLow: 12, optHigh: 26 },
  { id: "quinua", name: "Quinua", frost: -4, heat: 35, optLow: 8, optHigh: 22 },
  { id: "haba", name: "Haba", frost: -3, heat: 30, optLow: 8, optHigh: 20 },
  { id: "cebada", name: "Cebada", frost: -5, heat: 32, optLow: 7, optHigh: 22 },
  { id: "kiwicha", name: "Kiwicha", frost: 0, heat: 38, optLow: 13, optHigh: 28 },
];

export const HUMID_RH = 90;
export const WINDY_KMH = 40;

export type Assessment = { level: Level; reasons: string[] };

const RANK: Record<Level, number> = { good: 0, warning: 1, critical: 2 };
const worst = (a: Level, b: Level): Level => (RANK[b] > RANK[a] ? b : a);

export function assessDay(crop: Crop, v: DayValues): Assessment {
  const critical: string[] = [];
  const warning: string[] = [];
  if (v.tmin <= crop.frost) critical.push(`Helada dañina: mínima ${v.tmin} °C (tolera hasta ${crop.frost} °C)`);
  if (v.tmax >= crop.heat) critical.push(`Calor dañino: máxima ${v.tmax} °C (tolera hasta ${crop.heat} °C)`);
  if (v.tmean < crop.optLow) warning.push(`Frío para crecer: media ${v.tmean} °C (ideal ${crop.optLow}–${crop.optHigh} °C)`);
  if (v.tmean > crop.optHigh) warning.push(`Calor para crecer: media ${v.tmean} °C (ideal ${crop.optLow}–${crop.optHigh} °C)`);
  if (v.rh >= HUMID_RH) warning.push(`Humedad muy alta (${v.rh} %): riesgo de hongos`);
  if (v.wind >= WINDY_KMH) warning.push(`Viento fuerte (${v.wind} km/h)`);
  const level: Level = critical.length ? "critical" : warning.length ? "warning" : "good";
  return { level, reasons: [...critical, ...warning] };
}

/** Worst level over `length` days starting at `startDay` (clipped to the available data). */
export function assessWindow(crop: Crop, f: Forecast, cell: number, startDay: number, length: number): Assessment {
  let level: Level = "good";
  const reasons: string[] = [];
  for (let d = startDay; d < Math.min(startDay + length, f.days.length); d++) {
    const i = d * CELLS + cell;
    const a = assessDay(crop, { tmin: f.tmin[i], tmax: f.tmax[i], tmean: f.tmean[i], rh: f.rh[i], wind: f.wind[i] });
    level = worst(level, a.level);
    reasons.push(...a.reasons);
  }
  return { level, reasons };
}
