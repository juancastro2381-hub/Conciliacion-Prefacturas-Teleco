import { AppRouterInstance } from "next/dist/shared/lib/app-router-context.shared-runtime";
import { ROUTES } from "@/lib/constants/routes";

/**
 * comparisonNavigation — Servicio centralizado de navegación para el dominio de Comparaciones.
 * Evita llamadas directas de enrutamiento distribuidas en múltiples componentes de UI.
 */
export function createComparisonNavigation(router: AppRouterInstance) {
  return {
    goToList: () => {
      router.push(ROUTES.COMPARISONS.LIST);
    },
    goToDetail: (id: string) => {
      router.push(ROUTES.COMPARISONS.DETAIL(id));
    },
    goToNew: () => {
      router.push(ROUTES.COMPARISONS.NEW);
    },
  };
}
