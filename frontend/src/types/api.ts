/**
 * Tipos genéricos de API — respuestas del backend.
 */

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export interface ApiError {
  detail: string;
  code?: string;
}

export interface HealthStatus {
  status: "healthy" | "degraded";
  database: string;
  version: string;
  environment: string;
}
