/**
 * config — Parámetros y configuraciones globales modulares del frontend.
 */

export const CONFIG = {
  pagination: {
    defaultPageSize: 10,
    pageSizeOptions: [10, 20, 50],
  },
  query: {
    staleTime: 1000 * 60 * 5,        // 5 minutos
    gcTime: 1000 * 60 * 10,          // 10 minutos (tiempo de recolección de basura)
    retry: 2,
    retryDelay: (attemptIndex: number) => Math.min(1000 * 2 ** attemptIndex, 30000),
    refetchOnWindowFocus: false,
    refetchOnReconnect: true,
  },
  ui: {
    toastDuration: 4000,             // Duración de las alertas toast en ms
    searchDebounceTime: 350,         // Tiempo de debounce en milisegundos
  },
  theme: {
    defaultTheme: "light",
  },
} as const;
