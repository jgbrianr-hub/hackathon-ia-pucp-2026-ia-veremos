import { describe, expect, test } from "bun:test";
import { findAlerts } from "./alerts";
import { periodMeans } from "./forecast";
import { makeForecast } from "./test-fixture";

const mild = { tmin: 6, tmax: 20, tmean: 14, rh: 60, wind: 15 };

describe("findAlerts", () => {
  test("no alerts on mild days", () => {
    const f = makeForecast(3, mild);
    expect(findAlerts(f, periodMeans(f), 0, null)).toEqual([]);
  });

  test("frost in an inhabited cell on the selected or next day raises a zone alert", () => {
    const f = makeForecast(3, mild);
    f.tmin[1 * 2450 + 10] = -1.5; // next day
    f.tmin[2 * 2450 + 11] = -4; // two days ahead: outside the window
    const alerts = findAlerts(f, periodMeans(f), 0, null);
    expect(alerts).toHaveLength(1);
    expect(alerts[0]).toMatchObject({ kind: "frost", scope: "zone", day: 1, cells: [10], value: -1.5 });
  });

  test("frost in a cell that is always cold (glacier/peak) is ignored for the zone", () => {
    const f = makeForecast(2, { ...mild, tmean: 1, tmin: -3 });
    expect(findAlerts(f, periodMeans(f), 0, null)).toEqual([]);
  });

  test("the saved parcel gets its own alert even in a cold cell", () => {
    const f = makeForecast(2, { ...mild, tmean: 1, tmin: -3 });
    const alerts = findAlerts(f, periodMeans(f), 0, 7);
    expect(alerts.map((a) => [a.scope, a.kind, a.day])).toEqual([
      ["parcel", "frost", 0],
      ["parcel", "frost", 1],
    ]);
    expect(new Set(alerts.map((a) => a.key)).size).toBe(2);
  });

  test("strong wind in an inhabited cell raises a wind alert", () => {
    const f = makeForecast(2, mild);
    f.wind[3] = 65;
    const alerts = findAlerts(f, periodMeans(f), 0, null);
    expect(alerts).toHaveLength(1);
    expect(alerts[0]).toMatchObject({ kind: "wind", day: 0, value: 65 });
  });
});
