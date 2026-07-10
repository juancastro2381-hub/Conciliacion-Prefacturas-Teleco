/**
 * routes — Definición de rutas del frontend.
 */

export const ROUTES = {
  HOME: "/",
  COMPARISONS: {
    LIST: "/comparisons",
    NEW: "/comparisons/new",
    DETAIL: (id: string) => `/comparisons/${id}`,
  },
} as const;
