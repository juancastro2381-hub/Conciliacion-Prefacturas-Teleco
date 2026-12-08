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

// ============================================================
// Interfaces de Cálculo y Trazabilidad Forense (Fases 1 a 6)
// ============================================================

export interface FileSnapshotDTO {
  file_id: string | null;
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  sha256_checksum: string | null;
  storage_type: string;
}

export interface CalculationSnapshotDTO {
  engine_version: string;
  rules_version: string;
  rule_matrix_version: string;
  rule_versions_breakdown: Record<string, { name: string; version: string; priority: number }>;
  commercial_calendar_version: string;
  commercial_days_per_month: number;
  annual_ipc_rate: number;
  annual_ipc_config_id: string | null;
  decimal_tolerance_base: number;
  rounding_scale: number;
  tolerance_model_version: string;
  parser_version: string;
  movement_contract_version: string;
  calculation_timestamp: string;
  comparison_id: string;
  provider: string;
  previous_period: string;
  current_period: string;
  files_snapshot: FileSnapshotDTO[];
  configuration_fingerprint: string;
  metadata?: Record<string, any>;
}

export interface MovementRecordDTO {
  marquilla: string;
  nombre_tenedor: string;
  tipo_novedad: "ACTIVACION" | "CANCELACION";
  fecha_original: string | null;
  mes_periodo: "PREV" | "CURR";
  dia_original: number | null;
  dia_comercial: number;
  infraestructura: string;
  proveedor: string;
  valor_monetario: number;
  dias_impactados: number;
  source: string;
  contributes_to_calculation: boolean;
  motivo_calculo: string;
}

export interface MovementEvidenceDTO {
  total_evaluated: number;
  total_contributing: number;
  activaciones_count: number;
  cancelaciones_count: number;
  records: MovementRecordDTO[];
}

export interface ServiceConciliationResultDTO {
  status: "PASS" | "FAIL";
  absorbido_redondeo: boolean;
  motivo_status: string;
  tolerancia_aplicada: number;
  base_tolerance: number;
  contributing_lines: number;
  tolerance: number;
  diferencia_absoluta: number;
  contraprestacion: number;
  contraprestacion_prev: number;
  r55: number;
  contraprestacion_base: number;
  tarifa_diaria_55: number;
  cantidad_prev: number;
  cantidad_curr: number;
  diferencia_cantidad: number;
  diferencia: number;
  resultado_final: number;
  gap: number;
  exceso_tarifa_detectado: boolean;
  ajuste_tarifario_anual: number;
  tasa_ajuste: number;
  marzo?: {
    activaciones: Array<{ marquilla: string; nombre_tenedor: string; dia: number; valor: number }>;
    cancelaciones: Array<{ marquilla: string; nombre_tenedor: string; dia?: number; dias_sin_facturar?: number; valor: number }>;
    neto: number;
  };
  abril?: {
    activaciones: Array<{ marquilla: string; nombre_tenedor: string; dias: number; valor: number }>;
    cancelaciones: Array<{ marquilla: string; nombre_tenedor: string; dias_sin_facturar: number; valor: number }>;
    neto: number;
  };
  movements_evidence?: MovementEvidenceDTO;
  trace?: Record<string, any>;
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
  [Provider.CW]: "C&W",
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

export interface DashboardComparisonItem {
  id: string;
  name: string;
  provider: Provider;
  month_previous: string;
  month_current: string;
  status: ComparisonStatus;
  created_at: string;
  completed_at: string | null;
}

export interface DashboardServiceItem {
  infra: string;
  provider: Provider;
  comparison_id: string;
  comparison_name: string;
  status: "PASS" | "FAIL";
  delta_motor: number;
  delta_prefactura: number;
  diferencia: number;
  fecha: string;
  month_prev: string;
  month_curr: string;
  contraprestacion: number;
}

export interface DashboardKpis {
  pass_count: number;
  fail_count: number;
  unique_providers_count: number;
  unique_services_count: number;
  total_conciliated_value: number;
  total_pass_value: number;
  total_fail_value: number;
  valor_reclamable: number;
}

export interface DashboardSummary {
  total_count: number;
  status_counts: Record<string, number>;
  last_execution_at: string | null;
  recent_activities: DashboardComparisonItem[];
  last_ten_comparisons: DashboardComparisonItem[];
  last_completed: DashboardComparisonItem | null;
  completed_comparisons: DashboardComparisonItem[];
  unique_providers: string[];
  unique_services: string[];
  kpis: DashboardKpis;
  service_items: DashboardServiceItem[];
}
