"""
Calculation Snapshot & Historical Versioning — Servicio Central de Trazabilidad Forense.
Institucionaliza el snapshot de cálculo inmutable, la huella digital determinística
y el versionamiento autoritativo de todos los componentes del motor de conciliación.
"""
import hashlib
import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Optional


from src.domain.services.reconciliation_knowledge import KNOWLEDGE_REGISTRY_VERSION

# =====================================================================
#  Versiones Autoritativas del Sistema (Fase 5)
# =====================================================================
SYSTEM_ENGINE_VERSION = "1.2.0"
SYSTEM_PARSER_VERSION = "1.0.0"
SYSTEM_RULES_MATRIX_VERSION = "1.0.0"
SYSTEM_KNOWLEDGE_REGISTRY_VERSION = KNOWLEDGE_REGISTRY_VERSION
SYSTEM_MOVEMENT_CONTRACT_VERSION = "1.0.0"
SYSTEM_COMMERCIAL_CALENDAR_VERSION = "1.0.0"
SYSTEM_TOLERANCE_MODEL_VERSION = "1.2.0"

OFFICIAL_RULE_VERSIONS = {
    "R-001": {"name": "Calendario Comercial 30 Días", "version": "1.0.0", "priority": 10},
    "R-002": {"name": "Ajuste Tarifario Anual IPC (Enero)", "version": "1.0.0", "priority": 20},
    "R-003": {"name": "Independencia de Movimientos Duales", "version": "1.0.0", "priority": 30},
    "R-004": {"name": "Tolerancia Monetaria por Redondeo de Decimales ($1,00 COP Fijo)", "version": "1.2.0", "priority": 40},
}


def compute_file_sha256(file_path: str) -> Optional[str]:
    """Calcula el hash criptográfico SHA-256 del contenido de un archivo en disco."""
    if not file_path or not os.path.exists(file_path):
        return None
    h = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def compute_input_files_digest(files_snapshot: list[dict[str, Any]]) -> str:
    """
    Calcula el hash SHA-256 compuesto de los archivos de entrada según el orden canónico
    PREFACTURA_ANTERIOR : PREFACTURA_ACTUAL : BACKUP_JD
    """
    checksums_by_type = {}
    for f in files_snapshot:
        ftype = f.get("file_type", "")
        chk = f.get("sha256_checksum") or ""
        checksums_by_type[ftype] = chk

    sha_prev = checksums_by_type.get("PREFACTURA_PREV") or checksums_by_type.get("PREFACTURA_ANTERIOR", "")
    sha_curr = checksums_by_type.get("PREFACTURA_CURR") or checksums_by_type.get("PREFACTURA_ACTUAL", "")
    sha_backup = checksums_by_type.get("BACKUP_JD", "")

    raw = f"{sha_prev}:{sha_curr}:{sha_backup}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_configuration_fingerprint(config_dict: dict[str, Any]) -> str:
    """
    Genera una huella digital determinística SHA-256 a partir de los parámetros
    relevantes para el cálculo matemático y de reglas.

    Excluye estrictamente:
    - Timestamps
    - UUIDs aleatorios
    - Rutas absolutas del sistema de archivos local
    - Variables de entorno volátiles
    """
    # Claves autorizadas que determinan el resultado matemático
    relevant_keys = [
        "engine_version",
        "rules_matrix_version",
        "rule_versions",
        "knowledge_registry_version",
        "parser_version",
        "movement_contract_version",
        "commercial_calendar_version",
        "commercial_days_per_month",
        "annual_ipc_rate",
        "decimal_tolerance_base",
        "rounding_scale",
        "tolerance_model_version",
        "provider",
        "previous_period",
        "current_period"
    ]

    canonical_payload = {k: config_dict.get(k) for k in sorted(relevant_keys) if k in config_dict}
    serialized = json.dumps(canonical_payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class FileSnapshot:
    """Snapshot inmutable de un archivo de entrada asociado a la comparación."""
    file_id: Optional[str]
    file_name: str
    file_type: str
    file_size_bytes: int
    sha256_checksum: Optional[str]
    storage_type: str = "LOCAL"

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_id": self.file_id,
            "file_name": self.file_name,
            "file_type": self.file_type,
            "file_size_bytes": self.file_size_bytes,
            "sha256_checksum": self.sha256_checksum,
            "storage_type": self.storage_type
        }


@dataclass(frozen=True)
class CalculationSnapshot:
    """
    Snapshot inmutable y determinístico del cálculo de conciliación (Fase 5).
    Congela la totalidad de parámetros, versiones, archivos y metadatos forenses
    que justifican el resultado obtenido.
    """
    engine_version: str
    rules_version: str
    rule_matrix_version: str
    rule_versions_breakdown: dict[str, dict[str, Any]]
    commercial_calendar_version: str
    commercial_days_per_month: int
    annual_ipc_rate: float
    annual_ipc_config_id: Optional[str]
    decimal_tolerance_base: float
    rounding_scale: float
    tolerance_model_version: str
    parser_version: str
    movement_contract_version: str
    calculation_timestamp: str
    comparison_id: str
    provider: str
    previous_period: str
    current_period: str
    files_snapshot: list[dict[str, Any]]
    configuration_fingerprint: str
    metadata: dict[str, Any] = field(default_factory=dict)
    knowledge_registry_version: str = SYSTEM_KNOWLEDGE_REGISTRY_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "engine_version": self.engine_version,
            "rules_version": self.rules_version,
            "rule_matrix_version": self.rule_matrix_version,
            "rule_versions_breakdown": self.rule_versions_breakdown,
            "commercial_calendar_version": self.commercial_calendar_version,
            "commercial_days_per_month": self.commercial_days_per_month,
            "annual_ipc_rate": self.annual_ipc_rate,
            "annual_ipc_config_id": self.annual_ipc_config_id,
            "decimal_tolerance_base": self.decimal_tolerance_base,
            "rounding_scale": self.rounding_scale,
            "tolerance_model_version": self.tolerance_model_version,
            "parser_version": self.parser_version,
            "movement_contract_version": self.movement_contract_version,
            "calculation_timestamp": self.calculation_timestamp,
            "comparison_id": self.comparison_id,
            "provider": self.provider,
            "previous_period": self.previous_period,
            "current_period": self.current_period,
            "files_snapshot": self.files_snapshot,
            "configuration_fingerprint": self.configuration_fingerprint,
            "knowledge_registry_version": self.knowledge_registry_version,
            "metadata": self.metadata
        }


def build_calculation_snapshot(
    comparison_id: str,
    provider: str,
    previous_period: str,
    current_period: str,
    annual_ipc_rate: float,
    annual_ipc_config_id: Optional[str] = None,
    files: Optional[list[dict[str, Any]]] = None,
    decimal_tolerance_base: float = 1.00,
    rounding_scale: float = 0.005,
    extra_metadata: Optional[dict[str, Any]] = None,
    calculation_timestamp: Optional[str] = None
) -> CalculationSnapshot:
    """
    Construye de forma pura y determinística un CalculationSnapshot inmutable.
    """
    ts = calculation_timestamp or datetime.now(timezone.utc).isoformat()
    files_snap_list = []
    if files:
        for f in files:
            p = f.get("file_path", "")
            chk = f.get("checksum") or compute_file_sha256(p)
            size = f.get("file_size") or (os.path.getsize(p) if p and os.path.exists(p) else 0)
            snap = FileSnapshot(
                file_id=str(f.get("id")) if f.get("id") else None,
                file_name=f.get("file_name", ""),
                file_type=f.get("file_type", ""),
                file_size_bytes=size,
                sha256_checksum=chk,
                storage_type=f.get("storage_type", "LOCAL")
            )
            files_snap_list.append(snap.to_dict())

    config_for_fingerprint = {
        "engine_version": SYSTEM_ENGINE_VERSION,
        "rules_matrix_version": SYSTEM_RULES_MATRIX_VERSION,
        "rule_versions": {k: v["version"] for k, v in OFFICIAL_RULE_VERSIONS.items()},
        "knowledge_registry_version": SYSTEM_KNOWLEDGE_REGISTRY_VERSION,
        "parser_version": SYSTEM_PARSER_VERSION,
        "movement_contract_version": SYSTEM_MOVEMENT_CONTRACT_VERSION,
        "commercial_calendar_version": SYSTEM_COMMERCIAL_CALENDAR_VERSION,
        "commercial_days_per_month": 30,
        "annual_ipc_rate": round(float(annual_ipc_rate), 4),
        "decimal_tolerance_base": round(float(decimal_tolerance_base), 2),
        "rounding_scale": round(float(rounding_scale), 4),
        "tolerance_model_version": SYSTEM_TOLERANCE_MODEL_VERSION,
        "provider": provider,
        "previous_period": previous_period,
        "current_period": current_period
    }

    fingerprint = compute_configuration_fingerprint(config_for_fingerprint)

    return CalculationSnapshot(
        engine_version=SYSTEM_ENGINE_VERSION,
        rules_version=SYSTEM_RULES_MATRIX_VERSION,
        rule_matrix_version=SYSTEM_RULES_MATRIX_VERSION,
        rule_versions_breakdown=OFFICIAL_RULE_VERSIONS,
        commercial_calendar_version=SYSTEM_COMMERCIAL_CALENDAR_VERSION,
        commercial_days_per_month=30,
        annual_ipc_rate=annual_ipc_rate,
        annual_ipc_config_id=annual_ipc_config_id,
        decimal_tolerance_base=decimal_tolerance_base,
        rounding_scale=rounding_scale,
        tolerance_model_version=SYSTEM_TOLERANCE_MODEL_VERSION,
        parser_version=SYSTEM_PARSER_VERSION,
        movement_contract_version=SYSTEM_MOVEMENT_CONTRACT_VERSION,
        calculation_timestamp=ts,
        comparison_id=str(comparison_id),
        provider=provider,
        previous_period=str(previous_period),
        current_period=str(current_period),
        files_snapshot=files_snap_list,
        configuration_fingerprint=fingerprint,
        knowledge_registry_version=SYSTEM_KNOWLEDGE_REGISTRY_VERSION,
        metadata=extra_metadata or {}
    )
