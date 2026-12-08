import { describe, expect, it } from "vitest";
import {
  derivePreviousMonthIso,
  detectNameYearMismatch,
  getDynamicYears,
  isAnnualCrossoverPeriod,
  isConsecutivePeriod,
  isFuturePeriodIso,
  isValidFirstOfMonthIso,
} from "@/lib/periodGovernance";

describe("periodGovernance", () => {
  it("generates dynamic bounded years starting from 2020 without hardcoded 2025 fallback", () => {
    const years = getDynamicYears(new Date(2026, 11, 8));
    expect(years[0]).toBe("2026");
    expect(years[years.length - 1]).toBe("2020");
    expect(years).not.toContain("2027");
  });

  it("rejects future months and validates day == 01", () => {
    const ref = new Date(2026, 11, 8); // Dec 2026
    expect(isFuturePeriodIso("2027-01-01", ref)).toBe(true);
    expect(isFuturePeriodIso("2026-12-01", ref)).toBe(false);
    expect(isValidFirstOfMonthIso("2026-04-01")).toBe(true);
    expect(isValidFirstOfMonthIso("2026-04-30")).toBe(false);
    expect(isValidFirstOfMonthIso("2019-12-01")).toBe(false);
  });

  it("derives consecutive previous months accurately across leap years and Dec->Jan boundaries", () => {
    expect(derivePreviousMonthIso("2026-01-01")).toBe("2025-12-01");
    expect(derivePreviousMonthIso("2024-03-01")).toBe("2024-02-01");
    expect(isConsecutivePeriod("2025-12-01", "2026-01-01")).toBe(true);
    expect(isConsecutivePeriod("2026-01-01", "2026-03-01")).toBe(false);
  });

  it("flags annual crossover strictly for Dec YYYY -> Jan YYYY+1", () => {
    expect(isAnnualCrossoverPeriod("2025-12-01", "2026-01-01")).toBe(true);
    expect(isAnnualCrossoverPeriod("2026-11-01", "2026-12-01")).toBe(false);
    expect(isAnnualCrossoverPeriod("2024-12-01", "2026-01-01")).toBe(false);
  });

  it("detects mismatches between custom comparison name years and selected periods", () => {
    expect(
      detectNameYearMismatch("Comparación Claro Marzo - Abril 2025", "2026-03-01", "2026-04-01")
    ).toContain("2025");
    expect(
      detectNameYearMismatch("Comparación Claro Dic 2025 - Ene 2026", "2025-12-01", "2026-01-01")
    ).toBeNull();
  });
});
