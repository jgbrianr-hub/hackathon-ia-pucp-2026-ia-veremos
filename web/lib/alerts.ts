import { CELLS } from "./grid";
import type { Forecast } from "./forecast";

// Calibrated on the 2024 data so alerts stay rare: ≤ 0 °C fired almost daily in a few cells.
export const FROST_C = -1;
export const STORM_KMH = 60;
// shortcut: no elevation model in the data, so "inhabited/agricultural" = period mean ≥ 4 °C
// (roughly below ~4300 m); swap for a DEM + land-use mask when available.
export const INHABITED_MEAN_C = 4;
const WINDOW_DAYS = 2; // selected day and the next one

export type Alert = {
  key: string;
  day: number;
  kind: "frost" | "wind";
  scope: "zone" | "parcel";
  cells: number[];
  value: number; // worst min temperature (°C) or max wind (km/h)
};

/** Urgent alerts for the selected day and the next one. `means` = periodMeans(f). */
export function findAlerts(f: Forecast, means: ArrayLike<number>, startDay: number, parcel: number | null): Alert[] {
  const alerts: Alert[] = [];
  for (let day = startDay; day < Math.min(startDay + WINDOW_DAYS, f.days.length); day++) {
    const base = day * CELLS;
    const frost: number[] = [];
    const wind: number[] = [];
    for (let c = 0; c < CELLS; c++) {
      if (means[c] < INHABITED_MEAN_C) continue;
      if (f.tmin[base + c] <= FROST_C) frost.push(c);
      if (f.wind[base + c] >= STORM_KMH) wind.push(c);
    }
    const date = f.days[day];
    if (frost.length)
      alerts.push({ key: `zone-frost-${date}`, day, kind: "frost", scope: "zone", cells: frost, value: Math.min(...frost.map((c) => f.tmin[base + c])) });
    if (wind.length)
      alerts.push({ key: `zone-wind-${date}`, day, kind: "wind", scope: "zone", cells: wind, value: Math.max(...wind.map((c) => f.wind[base + c])) });
    if (parcel !== null) {
      if (f.tmin[base + parcel] <= FROST_C)
        alerts.push({ key: `parcel-${parcel}-frost-${date}`, day, kind: "frost", scope: "parcel", cells: [parcel], value: f.tmin[base + parcel] });
      if (f.wind[base + parcel] >= STORM_KMH)
        alerts.push({ key: `parcel-${parcel}-wind-${date}`, day, kind: "wind", scope: "parcel", cells: [parcel], value: f.wind[base + parcel] });
    }
  }
  return alerts;
}

export function alertText(a: Alert, f: Forecast): { title: string; body: string } {
  const where = a.scope === "parcel" ? "en tu parcela" : `en ${a.cells.length} zona(s) poblada(s)`;
  const date = new Date(`${f.days[a.day]}T12:00:00`).toLocaleDateString("es-PE", { weekday: "long", day: "numeric", month: "long" });
  return a.kind === "frost"
    ? {
        title: `⚠️ Helada ${where}`,
        body: `${date}: mínima de hasta ${a.value} °C. Protege cultivos y animales, abriga a niños y adultos mayores.`,
      }
    : {
        title: `⚠️ Viento fuerte ${where}`,
        body: `${date}: ráfagas de hasta ${a.value} km/h. Asegura techos, invernaderos y evita zonas expuestas.`,
      };
}
