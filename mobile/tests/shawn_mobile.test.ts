import { describe, expect, it } from "vitest";
import { LANGUAGE_LABELS, validatePinFormat } from "../src/lib/api";

describe("$hawn Mobile Client", () => {
  it("supports English, ChiShona, and isiNdebele languages", () => {
    expect(Object.keys(LANGUAGE_LABELS)).toEqual(["en", "sn", "nd"]);
  });

  it("enforces 4-6 digit numeric PIN format before authorization requests", () => {
    expect(validatePinFormat("1234")).toBe(true);
    expect(validatePinFormat("123456")).toBe(true);
    expect(validatePinFormat("12a4")).toBe(false);
    expect(validatePinFormat("12")).toBe(false);
  });
});
