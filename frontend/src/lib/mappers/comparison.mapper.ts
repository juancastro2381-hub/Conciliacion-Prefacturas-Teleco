import { ComparisonFormValues } from "@/lib/schemas/comparison.schema";
import { CreateComparisonRequest } from "@/types/comparison";

/**
 * ComparisonMapper — Mapea datos entre el modelo de la interfaz de usuario (UI) y
 * los contratos esperados por la API del backend.
 */
export const ComparisonMapper = {
  /**
   * Mapea los valores del formulario de creación a la petición del endpoint POST /api/v1/comparisons.
   */
  toCreateRequest(formValues: ComparisonFormValues): CreateComparisonRequest {
    return {
      name: formValues.name,
      provider: formValues.provider,
      month_previous: formValues.month_previous,
      month_current: formValues.month_current,
    };
  },
};
