import { PROVIDER_LABELS } from "@/types/comparison";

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
  // Soporta formatos YYYY-MM y YYYY-MM-DD agregando la hora local al mediodía para evitar zonas horarias
  const parsedStr = dateStr.length === 7 ? `${dateStr}-01` : dateStr;
  const date = new Date(parsedStr + "T12:00:00");
  const month = date.toLocaleDateString("es-ES", { month: "long" });
  return month.charAt(0).toUpperCase() + month.slice(1);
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
