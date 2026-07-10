/**
 * API de Comparaciones — Capa de acceso a datos del frontend.
 */

import { apiDelete, apiGet, apiPost } from "@/lib/api/client";
import type { PaginatedResponse } from "@/types/api";
import type { Comparison, CreateComparisonRequest } from "@/types/comparison";

const BASE = "/api/v1/comparisons";

export const comparisonsApi = {
  /**
   * Listar comparaciones activas con paginación.
   */
  list: (page = 1, size = 20): Promise<PaginatedResponse<Comparison>> =>
    apiGet<PaginatedResponse<Comparison>>(
      `${BASE}?page=${page}&size=${size}`
    ),

  /**
   * Obtener comparación por ID.
   */
  getById: (id: string): Promise<Comparison> =>
    apiGet<Comparison>(`${BASE}/${id}`),

  /**
   * Crear nueva comparación.
   */
  create: (data: CreateComparisonRequest): Promise<Comparison> =>
    apiPost<Comparison, CreateComparisonRequest>(BASE, data),

  /**
   * Soft delete de una comparación.
   */
  delete: (id: string): Promise<void> => apiDelete(`${BASE}/${id}`),
};
