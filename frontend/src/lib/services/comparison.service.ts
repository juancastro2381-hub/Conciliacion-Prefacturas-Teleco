import { apiDelete, apiGet, apiPost, apiPostMultipart } from "@/lib/api/client";
import type { PaginatedResponse } from "@/types/api";
import type {
  Comparison,
  CreateComparisonRequest,
  DashboardSummary,
  UploadedFile,
} from "@/types/comparison";

const BASE_URL = "/api/v1/comparisons";

/**
 * ComparisonService — Centraliza todas las peticiones HTTP del dominio de Comparaciones
 * para desacoplar el motor de renderizado y React Query de la comunicación directa.
 */
export const ComparisonService = {
  /**
   * Obtiene la lista de comparaciones activas con paginación.
   */
  async getComparisons(
    page = 1,
    size = 20,
    includeResults = true
  ): Promise<PaginatedResponse<Comparison>> {
    return apiGet<PaginatedResponse<Comparison>>(
      `${BASE_URL}?page=${page}&size=${size}&include_results=${includeResults}`
    );
  },

  /**
   * Obtiene el resumen agregado del Centro de Control en una sola llamada.
   */
  async getDashboardSummary(): Promise<DashboardSummary> {
    return apiGet<DashboardSummary>(`${BASE_URL}/dashboard-summary`);
  },

  /**
   * Obtiene el detalle de una comparación específica mediante su identificador.
   */
  async getComparisonById(id: string): Promise<Comparison> {
    return apiGet<Comparison>(`${BASE_URL}/${id}`);
  },

  /**
   * Envía la creación de una nueva comparación al servidor.
   */
  async createComparison(request: CreateComparisonRequest): Promise<Comparison> {
    return apiPost<Comparison, CreateComparisonRequest>(BASE_URL, request);
  },

  /**
   * Realiza un Soft Delete de la comparación especificada.
   */
  async deleteComparison(id: string): Promise<void> {
    return apiDelete(`${BASE_URL}/${id}`);
  },

  /**
   * Sube un archivo (prefactura o backup) para una comparación.
   */
  async uploadFile(comparisonId: string, fileType: string, file: File): Promise<UploadedFile> {
    const formData = new FormData();
    formData.append("file", file);
    return apiPostMultipart<UploadedFile>(
      `${BASE_URL}/${comparisonId}/files?file_type=${fileType}`,
      formData
    );
  },

  /**
   * Dispara el cálculo de la comparación en el motor de conciliación.
   */
  async calculate(comparisonId: string): Promise<Comparison> {
    return apiPost<Comparison, undefined>(`${BASE_URL}/${comparisonId}/calculate`, undefined);
  },
};

