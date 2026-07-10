import { ComparisonStatus } from "@/types/comparison";

/**
 * status — Constantes y estilos asociados a los estados de comparación.
 */

export const STATUS_STYLING: Record<
  ComparisonStatus,
  { label: string; badgeClass: string }
> = {
  [ComparisonStatus.BORRADOR]: {
    label: "Borrador",
    badgeClass: "bg-neutral-500/10 text-neutral-600 dark:text-neutral-400 border-neutral-200 dark:border-neutral-800",
  },
  [ComparisonStatus.PROCESANDO]: {
    label: "Procesando",
    badgeClass: "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-200 dark:border-blue-800 animate-pulse",
  },
  [ComparisonStatus.COMPLETADA]: {
    label: "Completada",
    badgeClass: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-200 dark:border-emerald-800",
  },
  [ComparisonStatus.ERROR]: {
    label: "Error",
    badgeClass: "bg-red-500/10 text-red-600 dark:text-red-400 border-red-200 dark:border-red-800",
  },
  [ComparisonStatus.CANCELADA]: {
    label: "Cancelada",
    badgeClass: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-200 dark:border-amber-800",
  },
};
