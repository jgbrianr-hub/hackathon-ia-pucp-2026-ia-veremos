import { describe, expect, test } from "bun:test";
import { CROPS, assessDay, assessWindow } from "./crops";
import { makeForecast } from "./test-fixture";

const papa = CROPS.find((c) => c.id === "papa")!;
const mild = { tmin: 6, tmax: 20, tmean: 14, rh: 60, wind: 15 };

describe("assessDay", () => {
  test("mild day is suitable with no reasons", () => {
    expect(assessDay(papa, mild)).toEqual({ level: "good", reasons: [] });
  });

  test("frost at or below the crop's damage threshold is critical", () => {
    const r = assessDay(papa, { ...mild, tmin: papa.frost });
    expect(r.level).toBe("critical");
    expect(r.reasons[0]).toContain("Helada");
  });

  test("frost above the threshold is not critical", () => {
    expect(assessDay(papa, { ...mild, tmin: papa.frost + 0.1 }).level).toBe("good");
  });

  test("heat at or above the damage threshold is critical", () => {
    expect(assessDay(papa, { ...mild, tmax: papa.heat }).level).toBe("critical");
  });

  test("mean temperature outside the optimal range, high humidity or strong wind are warnings", () => {
    expect(assessDay(papa, { ...mild, tmean: papa.optLow - 1 }).level).toBe("warning");
    expect(assessDay(papa, { ...mild, tmean: papa.optHigh + 1 }).level).toBe("warning");
    expect(assessDay(papa, { ...mild, rh: 90 }).level).toBe("warning");
    expect(assessDay(papa, { ...mild, wind: 40 }).level).toBe("warning");
  });

  test("critical wins over warning and all reasons are kept", () => {
    const r = assessDay(papa, { ...mild, tmin: -5, rh: 95 });
    expect(r.level).toBe("critical");
    expect(r.reasons).toHaveLength(2);
  });
});

describe("assessWindow", () => {
  test("window level is the worst day and stops at the end of the data", () => {
    const f = makeForecast(3, mild);
    f.tmin[2 * 2450 + 5] = -10; // day 2, cell 5
    expect(assessWindow(papa, f, 5, 0, 7).level).toBe("critical");
    expect(assessWindow(papa, f, 5, 0, 2).level).toBe("good");
    expect(assessWindow(papa, f, 6, 0, 7).level).toBe("good");
  });
});
