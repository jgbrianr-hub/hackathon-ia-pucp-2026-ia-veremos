// Builds public/data/forecast.json (daily aggregates per grid cell) from the model CSV.
// Usage: bun scripts/build-forecast.ts <path/to/promedio4_v3_8semillas.csv>
import assert from "node:assert/strict";
import { CELLS, GRID, cellIndex } from "../lib/grid";
import type { Forecast } from "../lib/forecast";

const csvPath = process.argv[2];
if (!csvPath) throw new Error("Usage: bun scripts/build-forecast.ts <csv>");

const LOCAL_OFFSET_H = -5; // Peru, no DST
const SLOTS_PER_DAY = 8;

type Acc = { tmin: number; tmax: number; tsum: number; rhsum: number; wmax: number; n: number };
const byDay = new Map<string, Acc[]>();

const lines = (await Bun.file(csvPath).text()).split(/\r?\n/);
assert.equal(lines[0], "id,RH,T,U,V", "unexpected CSV header");

for (let i = 1; i < lines.length; i++) {
  if (!lines[i]) continue;
  const [id, rhS, tS, uS, vS] = lines[i].split(",");
  const [stamp, rowS, colS] = id.split("_");
  const row = Number(rowS);
  const col = Number(colS);
  assert.ok(row < GRID.rows && col < GRID.cols, `cell out of grid: ${id}`);

  const utc = Date.UTC(+stamp.slice(0, 4), +stamp.slice(4, 6) - 1, +stamp.slice(6, 8), +stamp.slice(8, 10));
  const day = new Date(utc + LOCAL_OFFSET_H * 3600_000).toISOString().slice(0, 10);
  let cells = byDay.get(day);
  if (!cells) {
    cells = Array.from({ length: CELLS }, () => ({ tmin: Infinity, tmax: -Infinity, tsum: 0, rhsum: 0, wmax: 0, n: 0 }));
    byDay.set(day, cells);
  }
  const a = cells[cellIndex(row, col)];
  const t = Number(tS) - 273.15;
  const wind = Math.hypot(Number(uS), Number(vS)) * 3.6;
  a.tmin = Math.min(a.tmin, t);
  a.tmax = Math.max(a.tmax, t);
  a.tsum += t;
  a.rhsum += Number(rhS);
  a.wmax = Math.max(a.wmax, wind);
  a.n++;
}

// Keep only complete local days (the first and last local days are partial).
const days = [...byDay.keys()].sort().filter((d) => byDay.get(d)!.every((a) => a.n === SLOTS_PER_DAY));
const r1 = (x: number) => Math.round(x * 10) / 10;
const out: Forecast = {
  source: "promedio4_v3_8semillas (ensemble mean of 8 seeds, model v3)",
  days,
  tmin: [],
  tmax: [],
  tmean: [],
  rh: [],
  wind: [],
};
for (const d of days)
  for (const a of byDay.get(d)!) {
    out.tmin.push(r1(a.tmin));
    out.tmax.push(r1(a.tmax));
    out.tmean.push(r1(a.tsum / a.n));
    out.rh.push(Math.round(a.rhsum / a.n));
    out.wind.push(Math.round(a.wmax));
  }

// Self-check against raw rows: Huaraz-area cell (27, 18) on 2024-07-02 local = UTC 07-02 06h .. 07-03 03h.
// The source has no 2024-07-31 UTC slots, so local days 07-30 and 07-31 are incomplete and dropped.
assert.equal(days.length, 31);
assert.equal(days[0], "2024-07-02");
assert.ok(!days.includes("2024-07-30") && days.includes("2024-08-01"));
const raw = lines.filter((l) => /^(20240702(06|09|12|15|18|21)|20240703(00|03))_27_18,/.test(l)).map((l) => Number(l.split(",")[2]) - 273.15);
assert.equal(raw.length, SLOTS_PER_DAY);
assert.equal(out.tmin[cellIndex(27, 18)], r1(Math.min(...raw)));
assert.equal(out.tmax[cellIndex(27, 18)], r1(Math.max(...raw)));

await Bun.write("public/data/forecast.json", JSON.stringify(out));
console.log(`OK: ${days.length} days (${days[0]} → ${days.at(-1)}), ${CELLS} cells`);
