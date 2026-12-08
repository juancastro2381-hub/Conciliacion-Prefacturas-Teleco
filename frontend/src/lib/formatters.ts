import { PROVIDER_LABELS } from "@/types/comparison";
import { getMonthLabelFromNumber, parseYearMonth } from "./periodGovernance";

/**
 * formatCurrency — Formateador de moneda unificado para pesos colombianos (COP).
 */
export function formatCurrency(val?: number | null): string {
  if (val === undefined || val === null) return "$0.00";
  return new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency: "COP",
    minimumFractionDigits: 2,
  }).format(val);
}

/**
 * getMonthName — Traduce una fecha (YYYY-MM-DD o YYYY-MM) al nombre del mes en español capitalizado.
 */
export function getMonthName(dateStr?: string): string {
  if (!dateStr) return "";
  const parsedStr = dateStr.length === 7 ? `${dateStr}-01` : dateStr;
  const ym = parseYearMonth(parsedStr);
  if (ym) {
    return getMonthLabelFromNumber(ym.month);
  }
  const date = new Date(parsedStr + "T12:00:00");
  if (Number.isNaN(date.getTime())) return "";
  const month = date.toLocaleDateString("es-ES", { month: "long" });
  return month.charAt(0).toUpperCase() + month.slice(1);
}

/**
 * formatMonthYear — Formatea una fecha YYYY-MM-DD / YYYY-MM como "Mes Año" (ej. "Marzo 2026").
 */
export function formatMonthYear(dateStr?: string): string {
  if (!dateStr) return "";
  const parsedStr = dateStr.length === 7 ? `${dateStr}-01` : dateStr;
  const ym = parseYearMonth(parsedStr);
  if (ym) {
    return `${getMonthLabelFromNumber(ym.month)} ${ym.year}`;
  }
  const date = new Date(parsedStr + "T12:00:00");
  if (Number.isNaN(date.getTime())) return dateStr;
  const month = date.toLocaleDateString("es-ES", { month: "long" });
  const cap = month.charAt(0).toUpperCase() + month.slice(1);
  return `${cap} ${date.getFullYear()}`;
}

/**
 * formatPeriodRange — Formatea un rango de período incluyendo años (ej. "Marzo 2026 → Abril 2026").
 */
export function formatPeriodRange(prevStr?: string, currStr?: string): string {
  const prev = formatMonthYear(prevStr);
  const curr = formatMonthYear(currStr);
  if (!prev && !curr) return "Período por definir";
  return `${prev || "?"} → ${curr || "?"}`;
}

/**
 * getProviderLabel — Mapea la clave del proveedor con su etiqueta amigable.
 */
export function getProviderLabel(provider: string): string {
  return (PROVIDER_LABELS as any)[provider] || provider;
}

/**
 * formatSize — Formatea un tamaño en bytes a KB o MB.
 */
export function formatSize(bytes?: number | null): string {
  if (!bytes) return "0 KB";
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(1)} MB`;
}
