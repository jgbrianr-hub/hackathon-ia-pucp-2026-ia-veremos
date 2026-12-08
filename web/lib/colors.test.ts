import { expect, test } from "bun:test";
import { humidityScale, temperatureScale } from "./colors";

test("temperature scale is neutral at 0 °C, saturates at the ends and clamps beyond them", () => {
  expect(temperatureScale.color(0)).toBe("#efefef");
  expect(temperatureScale.color(-15)).toBe("#1757ac");
  expect(temperatureScale.color(-40)).toBe("#1757ac");
  expect(temperatureScale.color(15)).toBe("#c42b2c");
});

test("sequential scale goes light to dark", () => {
  expect(humidityScale.color(0)).toBe("#cce3fd");
  expect(humidityScale.color(100)).toBe("#0e3d7e");
});
