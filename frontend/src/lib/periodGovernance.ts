/**
 * periodGovernance — Gobernanza determinista de fechas y períodos en frontend.
 * Alinea las reglas de UI/Zod con backend/src/domain/services/period_governance.py.
 */

export const MIN_SUPPORTED_YEAR = 2020;

export const SPANISH_MONTHS = [
  { value: "01", label: "Enero" },
  { value: "02", label: "Febrero" },
  { value: "03", label: "Marzo" },
  { value: "04", label: "Abril" },
  { value: "05", label: "Mayo" },
  { value: "06", label: "Junio" },
  { value: "07", label: "Julio" },
  { value: "08", label: "Agosto" },
  { value: "09", label: "Septiembre" },
  { value: "10", label: "Octubre" },
  { value: "11", label: "Noviembre" },
  { value: "12", label: "Diciembre" },
] as const;

const FIRST_OF_MONTH_REGEX = /^\d{4}-(0[1-9]|1[0-2])-01$/;

export function parseYearMonth(dateIso?: string | null): { year: number; month: number } | null {
  if (!dateIso || typeof dateIso !== "string") return null;
  const trimmed = dateIso.trim();
  if (!FIRST_OF_MONTH_REGEX.test(trimmed)) return null;
  const year = Number.parseInt(trimmed.slice(0, 4), 10);
  const month = Number.parseInt(trimmed.slice(5, 7), 10);
  if (!Number.isInteger(year) || !Number.isInteger(month) || month < 1 || month > 12) {
    return null;
  }
  return { year, month };
}

export function isValidFirstOfMonthIso(value?: string | null): boolean {
  const parsed = parseYearMonth(value);
  return parsed !== null && parsed.year >= MIN_SUPPORTED_YEAR;
}

export function getDynamicYears(referenceDate: Date = new Date()): string[] {
  const maxYear = referenceDate.getFullYear();
  const minYear = Math.min(MIN_SUPPORTED_YEAR, maxYear);
  const years: string[] = [];
  for (let y = maxYear; y >= minYear; y -= 1) {
    years.push(String(y));
  }
  return years;
}

export function isFuturePeriod(
  year: number,
  month: number,
  referenceDate: Date = new Date()
): boolean {
  const curYear = referenceDate.getFullYear();
  const curMonth = referenceDate.getMonth() + 1;
  if (year > curYear) return true;
  if (year === curYear && month > curMonth) return true;
  return false;
}

export function isFuturePeriodIso(
  dateIso?: string | null,
  referenceDate: Date = new Date()
): boolean {
  const parsed = parseYearMonth(dateIso);
  if (!parsed) return false;
  return isFuturePeriod(parsed.year, parsed.month, referenceDate);
}

export function derivePreviousMonthIso(monthCurrentIso?: string | null): string | null {
  const parsed = parseYearMonth(monthCurrentIso);
  if (!parsed || parsed.year < MIN_SUPPORTED_YEAR) return null;
  if (parsed.month === 1) {
    const prevYear = parsed.year - 1;
    if (prevYear < MIN_SUPPORTED_YEAR) return null;
    return `${prevYear}-12-01`;
  }
  const prevMonthStr = String(parsed.month - 1).padStart(2, "0");
  return `${parsed.year}-${prevMonthStr}-01`;
}

export function isConsecutivePeriod(
  monthPreviousIso?: string | null,
  monthCurrentIso?: string | null
): boolean {
  if (!isValidFirstOfMonthIso(monthPreviousIso) || !isValidFirstOfMonthIso(monthCurrentIso)) {
    return false;
  }
  return derivePreviousMonthIso(monthCurrentIso) === monthPreviousIso;
}

export function isAnnualCrossoverPeriod(
  monthPreviousIso?: string | null,
  monthCurrentIso?: string | null
): boolean {
  const prev = parseYearMonth(monthPreviousIso);
  const curr = parseYearMonth(monthCurrentIso);
  if (!prev || !curr) return false;
  return prev.month === 12 && curr.month === 1 && curr.year === prev.year + 1;
}

export function getDefaultAuditMonthIso(referenceDate: Date = new Date()): string {
  const y = referenceDate.getFullYear();
  const m = String(referenceDate.getMonth() + 1).padStart(2, "0");
  return `${y}-${m}-01`;
}

export function getMonthLabelFromNumber(month: number): string {
  const found = SPANISH_MONTHS.find((m) => Number.parseInt(m.value, 10) === month);
  return found ? found.label : "";
}

export function buildSuggestedComparisonName(
  providerLabel: string,
  monthPreviousIso?: string | null,
  monthCurrentIso?: string | null
): string {
  const prev = parseYearMonth(monthPreviousIso);
  const curr = parseYearMonth(monthCurrentIso);
  if (!providerLabel || !prev || !curr) return "";
  const prevName = getMonthLabelFromNumber(prev.month);
  const currName = getMonthLabelFromNumber(curr.month);
  if (prev.year === curr.year) {
    return `Comparación ${providerLabel} ${prevName} - ${currName} ${curr.year}`;
  }
  return `Comparación ${providerLabel} ${prevName} ${prev.year} - ${currName} ${curr.year}`;
}

export function detectNameYearMismatch(
  name: string,
  monthPreviousIso?: string | null,
  monthCurrentIso?: string | null
): string | null {
  const prev = parseYearMonth(monthPreviousIso);
  const curr = parseYearMonth(monthCurrentIso);
  if (!name || !prev || !curr) return null;
  const yearsInName = name.match(/\b(20\d{2})\b/g);
  if (!yearsInName || yearsInName.length === 0) return null;
  const allowedYears = new Set([String(prev.year), String(curr.year)]);
  const unexpected = yearsInName.filter((yr) => !allowedYears.has(yr));
  if (unexpected.length === 0) return null;
  return `El nombre menciona el año ${unexpected.join(", ")}, que no coincide con el período seleccionado (${prev.year}–${curr.year}).`;
}
