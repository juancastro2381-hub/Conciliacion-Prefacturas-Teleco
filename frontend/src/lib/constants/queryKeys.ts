/**
 * queryKeys — Estructura completa de claves de caché para TanStack Query.
 */

export const comparisonKeys = {
  all: () => ["comparisons"] as const,
  lists: () => [...comparisonKeys.all(), "list"] as const,
  list: (filters: Record<string, any>) =>
    [...comparisonKeys.lists(), filters] as const,
  details: () => [...comparisonKeys.all(), "detail"] as const,
  detail: (id: string) => [...comparisonKeys.details(), id] as const,
  stats: () => [...comparisonKeys.all(), "stats"] as const,
  history: (id: string) => [...comparisonKeys.all(), "history", id] as const,
};
