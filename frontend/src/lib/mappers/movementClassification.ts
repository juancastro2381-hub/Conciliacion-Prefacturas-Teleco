/**
 * movementClassification — Pure presentation mapper for canonical backend movement types.
 * Never infers movement semantics in the browser; maps only canonical backend values.
 */

export type CanonicalMovementType =
  | "ACTIVACION"
  | "CANCELACION"
  | "PARTIAL_PERIOD"
  | "NO_EVENT";

export interface MovementPresentation {
  label: string;
  shortLabel: string;
  textClass: string;
}

export const MOVEMENT_PRESENTATION: Record<
  CanonicalMovementType,
  MovementPresentation
> = {
  ACTIVACION: {
    label: "Activación",
    shortLabel: "Act.",
    textClass: "text-emerald-600 dark:text-emerald-400",
  },
  CANCELACION: {
    label: "Cancelación",
    shortLabel: "Canc.",
    textClass: "text-rose-600 dark:text-rose-400",
  },
  PARTIAL_PERIOD: {
    label: "Continuación de período parcial",
    shortLabel: "Cont. parcial",
    textClass: "text-amber-600 dark:text-amber-400",
  },
  NO_EVENT: {
    label: "Sin novedad",
    shortLabel: "Sin nov.",
    textClass: "text-muted-foreground",
  },
};

export interface MovementCountsSummary {
  activaciones: number;
  cancelaciones: number;
  partialPeriod: number;
  noEvent: number;
}

export function normalizeCanonicalMovementType(
  raw?: string | null
): CanonicalMovementType | null {
  if (!raw || typeof raw !== "string") return null;
  const normalized = raw.trim().toUpperCase();
  if (
    normalized === "ACTIVACION" ||
    normalized === "CANCELACION" ||
    normalized === "PARTIAL_PERIOD" ||
    normalized === "NO_EVENT"
  ) {
    return normalized;
  }
  return null;
}

export function resolveRowMovementType(
  row: any,
  period: "PREV" | "CURR",
  legacyFallback: "ACTIVACION" | "CANCELACION",
  evidenceRecords?: any[]
): CanonicalMovementType {
  const direct = normalizeCanonicalMovementType(row?.tipo_novedad);
  if (direct) return direct;

  if (Array.isArray(evidenceRecords) && row?.marquilla) {
    const matched = evidenceRecords.find(
      (rec) =>
        rec?.marquilla === row.marquilla && rec?.mes_periodo === period
    );
    const fromEvidence = normalizeCanonicalMovementType(matched?.tipo_novedad);
    if (fromEvidence) return fromEvidence;
  }

  return legacyFallback;
}

export function summarizeMovementCounts(
  rowsWithTypes: Array<{ canonicalType: CanonicalMovementType }>
): MovementCountsSummary {
  const counts: MovementCountsSummary = {
    activaciones: 0,
    cancelaciones: 0,
    partialPeriod: 0,
    noEvent: 0,
  };
  for (const item of rowsWithTypes) {
    if (item.canonicalType === "ACTIVACION") counts.activaciones += 1;
    else if (item.canonicalType === "CANCELACION") counts.cancelaciones += 1;
    else if (item.canonicalType === "PARTIAL_PERIOD") counts.partialPeriod += 1;
    else if (item.canonicalType === "NO_EVENT") counts.noEvent += 1;
  }
  return counts;
}

export function formatMovementBreakdown(
  counts: {
    activaciones: number;
    cancelaciones: number;
    partialPeriod: number;
    noEvent?: number;
  },
  includeNoEvent = false
): string {
  const parts = [`${counts.activaciones} Act.`, `${counts.cancelaciones} Canc.`];
  if (counts.partialPeriod > 0) {
    parts.push(`${counts.partialPeriod} Cont. parcial`);
  }
  if (includeNoEvent && (counts.noEvent ?? 0) > 0) {
    parts.push(`${counts.noEvent} Sin novedad`);
  }
  return parts.join(" / ");
}
