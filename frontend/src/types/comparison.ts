/**
 * Tipos TypeScript — Comparación Prefacturas Teleco
 * Espejo exacto de los enums del backend (Fase 1 v2).
 */

// ============================================================
// Enums (deben coincidir 100% con backend Python enums)
// ============================================================

export enum Provider {
  CLARO_FIJO = "CLARO_FIJO",
  CW = "CW",
  MOVISTAR_FIJO = "MOVISTAR_FIJO",
  UFINET = "UFINET",
}

export enum ComparisonStatus {
  BORRADOR = "BORRADOR",
  PROCESANDO = "PROCESANDO",
  COMPLETADA = "COMPLETADA",
  ERROR = "ERROR",
  CANCELADA = "CANCELADA",
}

export enum StorageType {
  LOCAL = "LOCAL",
  S3 = "S3",
  MINIO = "MINIO",
}

export enum LogEventType {
  COMPARISON_CREATED = "COMPARISON_CREATED",
  FILE_UPLOADED = "FILE_UPLOADED",
  COMPARISON_EXECUTED = "COMPARISON_EXECUTED",
  EXPORT_GENERATED = "EXPORT_GENERATED",
  ERROR = "ERROR",
}

export enum LogSeverity {
  INFO = "INFO",
  WARNING = "WARNING",
  ERROR = "ERROR",
}

// ============================================================
// Interfaces de Dominio
// ============================================================

export interface Comparison {
  id: string;
  name: string;
  provider: Provider;
  month_previous: string; // ISO date string "YYYY-MM-DD"
  month_current: string;  // ISO date string "YYYY-MM-DD"
  status: ComparisonStatus;
  version: number;         // Control de versión (Ajuste v2)
  is_deleted: boolean;
  deleted_at: string | null;
  completed_at: string | null;      // Métricas Fase 6+
  execution_time_seconds: number | null; // Métricas Fase 6+
  created_at: string;
  updated_at: string;
  uploaded_files?: UploadedFile[];
  results?: Record<string, any>;
}

export interface UploadedFile {
  id: string;
  comparison_id: string;
  file_type: string;
  file_name: string;
  original_file_name: string | null; // Ajuste v2
  file_path: string;
  file_size: number | null;
  mime_type: string | null;
  checksum: string | null;
  storage_type: StorageType;
  uploaded_at: string;
}

export interface ComparisonLog {
  id: string;
  comparison_id: string;
  event_type: LogEventType;
  severity: LogSeverity;  // Ajuste v2
  message: string;
  created_at: string;
}

export interface Infrastructure {
  id: number;   // SMALLINT (1-8), no UUID
  code: string;
  name: string;
}

// ============================================================
// DTOs de Request
// ============================================================

export interface CreateComparisonRequest {
  name: string;
  provider: Provider;
  month_previous: string;
  month_current: string;
}

// ============================================================
// Display Helpers
// ============================================================

export const PROVIDER_LABELS: Record<Provider, string> = {
  [Provider.CLARO_FIJO]: "Claro Fijo",
  [Provider.CW]: "CW",
  [Provider.MOVISTAR_FIJO]: "Movistar Fijo",
  [Provider.UFINET]: "Ufinet",
};

export const STATUS_LABELS: Record<ComparisonStatus, string> = {
  [ComparisonStatus.BORRADOR]: "Borrador",
  [ComparisonStatus.PROCESANDO]: "Procesando",
  [ComparisonStatus.COMPLETADA]: "Completada",
  [ComparisonStatus.ERROR]: "Error",
  [ComparisonStatus.CANCELADA]: "Cancelada",
};
