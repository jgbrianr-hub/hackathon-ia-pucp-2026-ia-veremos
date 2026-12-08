import { CELLS } from "./grid";

/** Daily aggregates per cell. Arrays are flat: value of (day, cell) at day * CELLS + cell. */
export type Forecast = {
  source: string;
  days: string[]; // local dates (UTC-5), YYYY-MM-DD
  tmin: number[]; // °C
  tmax: number[]; // °C
  tmean: number[]; // °C
  rh: number[]; // % mean
  wind: number[]; // km/h max
};

export type DayValues = { tmin: number; tmax: number; tmean: number; rh: number; wind: number };

export function dayValues(f: Forecast, day: number, cell: number): DayValues {
  const i = day * CELLS + cell;
  return { tmin: f.tmin[i], tmax: f.tmax[i], tmean: f.tmean[i], rh: f.rh[i], wind: f.wind[i] };
}

/** Mean of daily mean temperature over the whole period, per cell. */
export function periodMeans(f: Forecast): Float32Array {
  const out = new Float32Array(CELLS);
  for (let d = 0; d < f.days.length; d++)
    for (let c = 0; c < CELLS; c++) out[c] += f.tmean[d * CELLS + c] / f.days.length;
  return out;
}
