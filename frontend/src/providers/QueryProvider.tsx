"use client";

/**
 * QueryProvider — Proveedor de TanStack Query para el cliente.
 * Envuelve la aplicación con QueryClientProvider y DevTools.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { useState, type ReactNode } from "react";
import { CONFIG } from "@/lib/config";

interface QueryProviderProps {
  children: ReactNode;
}

export function QueryProvider({ children }: QueryProviderProps) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: CONFIG.query.staleTime,
            gcTime: CONFIG.query.gcTime,
            retry: CONFIG.query.retry,
            retryDelay: CONFIG.query.retryDelay,
            refetchOnWindowFocus: CONFIG.query.refetchOnWindowFocus,
            refetchOnReconnect: CONFIG.query.refetchOnReconnect,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <ReactQueryDevtools initialIsOpen={false} />
    </QueryClientProvider>
  );
}
