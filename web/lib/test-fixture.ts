import { CELLS } from "./grid";
import type { DayValues, Forecast } from "./forecast";

/** Forecast where every cell and day has the same values. */
export function makeForecast(days: number, v: DayValues): Forecast {
  const fill = (x: number) => Array(days * CELLS).fill(x);
  return {
    source: "fixture",
    days: Array.from({ length: days }, (_, i) => `2024-07-0${i + 1}`),
    tmin: fill(v.tmin),
    tmax: fill(v.tmax),
    tmean: fill(v.tmean),
    rh: fill(v.rh),
    wind: fill(v.wind),
  };
}
