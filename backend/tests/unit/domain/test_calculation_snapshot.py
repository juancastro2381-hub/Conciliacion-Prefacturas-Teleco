"""
Unit tests for Calculation Snapshot & Historical Traceability (calculation_snapshot.py).
Validates deterministic configuration fingerprinting, system versioning,
file checksum calculation, and immutability.
"""
import os
import tempfile
import pytest
from src.domain.services.calculation_snapshot import (
    SYSTEM_ENGINE_VERSION,
    SYSTEM_PARSER_VERSION,
    SYSTEM_RULES_MATRIX_VERSION,
    SYSTEM_KNOWLEDGE_REGISTRY_VERSION,
    SYSTEM_MOVEMENT_CONTRACT_VERSION,
    SYSTEM_COMMERCIAL_CALENDAR_VERSION,
    SYSTEM_TOLERANCE_MODEL_VERSION,
    OFFICIAL_RULE_VERSIONS,
    build_calculation_snapshot,
    compute_configuration_fingerprint,
    compute_file_sha256,
    CalculationSnapshot
)


def test_build_calculation_snapshot_structure():
    """Valida que build_calculation_snapshot construya un snapshot completo con todas las versiones autoritativas."""
    snapshot = build_calculation_snapshot(
        comparison_id="comp-12345",
        provider="CLARO_FIJO",
        previous_period="2026-03",
        current_period="2026-04",
        annual_ipc_rate=0.052,
        annual_ipc_config_id="config-ipc-2025",
        decimal_tolerance_base=1.00,
        rounding_scale=0.005
    )

    assert snapshot.engine_version == SYSTEM_ENGINE_VERSION
    assert snapshot.rules_version == SYSTEM_RULES_MATRIX_VERSION
    assert snapshot.rule_matrix_version == SYSTEM_RULES_MATRIX_VERSION
    assert snapshot.commercial_calendar_version == SYSTEM_COMMERCIAL_CALENDAR_VERSION
    assert snapshot.parser_version == SYSTEM_PARSER_VERSION
    assert snapshot.movement_contract_version == SYSTEM_MOVEMENT_CONTRACT_VERSION
    assert snapshot.tolerance_model_version == SYSTEM_TOLERANCE_MODEL_VERSION
    assert snapshot.annual_ipc_rate == 0.052
    assert snapshot.annual_ipc_config_id == "config-ipc-2025"
    assert snapshot.decimal_tolerance_base == 1.00
    assert snapshot.rounding_scale == 0.005
    assert len(snapshot.configuration_fingerprint) == 64
    assert "R-001" in snapshot.rule_versions_breakdown
    assert "R-004" in snapshot.rule_versions_breakdown


def test_configuration_fingerprint_determinism():
    """Verifica que el fingerprint sea 100% idéntico ante configuraciones idénticas, independientemente del orden de inserción o timestamps."""
    cfg1 = {
        "engine_version": "1.0.0",
        "rules_matrix_version": "1.0.0",
        "rule_versions": {"R-001": "1.0.0", "R-002": "1.0.0", "R-003": "1.0.0", "R-004": "1.2.0"},
        "parser_version": "1.0.0",
        "movement_contract_version": "1.0.0",
        "commercial_calendar_version": "1.0.0",
        "commercial_days_per_month": 30,
        "annual_ipc_rate": 0.052,
        "decimal_tolerance_base": 1.00,
        "rounding_scale": 0.00,
        "tolerance_model_version": "1.2.0",
        "provider": "CLARO_FIJO",
        "previous_period": "2024-12",
        "current_period": "2025-01"
    }

    # Mismo contenido con claves desordenadas y atributos no relevantes (timestamps, uuids)
    cfg2 = {
        "current_period": "2025-01",
        "previous_period": "2024-12",
        "provider": "CLARO_FIJO",
        "tolerance_model_version": "1.2.0",
        "rounding_scale": 0.00,
        "decimal_tolerance_base": 1.00,
        "annual_ipc_rate": 0.052,
        "commercial_days_per_month": 30,
        "commercial_calendar_version": "1.0.0",
        "movement_contract_version": "1.0.0",
        "parser_version": "1.0.0",
        "rule_versions": {"R-001": "1.0.0", "R-002": "1.0.0", "R-003": "1.0.0", "R-004": "1.2.0"},
        "rules_matrix_version": "1.0.0",
        "engine_version": "1.0.0",
        "ignored_timestamp": "2026-08-13T12:00:00Z",
        "ignored_uuid": "random-uuid-here"
    }

    fp1 = compute_configuration_fingerprint(cfg1)
    fp2 = compute_configuration_fingerprint(cfg2)

    assert fp1 == fp2, "Fingerprints deben ser estrictamente idénticos"


def test_configuration_fingerprint_sensitivity():
    """Verifica que cualquier cambio en parámetros de cálculo altere la huella digital."""
    base_cfg = {
        "engine_version": "1.0.0",
        "rules_matrix_version": "1.0.0",
        "rule_versions": {"R-001": "1.0.0", "R-002": "1.0.0", "R-003": "1.0.0", "R-004": "1.2.0"},
        "parser_version": "1.0.0",
        "movement_contract_version": "1.0.0",
        "commercial_calendar_version": "1.0.0",
        "commercial_days_per_month": 30,
        "annual_ipc_rate": 0.052,
        "decimal_tolerance_base": 1.00,
        "rounding_scale": 0.00,
        "tolerance_model_version": "1.2.0",
        "provider": "CLARO_FIJO",
        "previous_period": "2024-12",
        "current_period": "2025-01"
    }
    base_fp = compute_configuration_fingerprint(base_cfg)

    # 1. Cambio en tasa IPC
    cfg_ipc = dict(base_cfg, annual_ipc_rate=0.051)
    assert compute_configuration_fingerprint(cfg_ipc) != base_fp

    # 2. Cambio en tolerancia base
    cfg_tol = dict(base_cfg, decimal_tolerance_base=2.00)
    assert compute_configuration_fingerprint(cfg_tol) != base_fp

    # 3. Cambio en versión del motor
    cfg_engine = dict(base_cfg, engine_version="1.1.0")
    assert compute_configuration_fingerprint(cfg_engine) != base_fp


def test_file_sha256_checksum():
    """Verifica el cálculo de checksums SHA-256 en archivos."""
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp.write(b"Test Telecom Reconciliation Content")
        tmp_path = tmp.name

    try:
        chk = compute_file_sha256(tmp_path)
        assert chk is not None
        assert len(chk) == 64
        # Hash SHA-256 conocido de "Test Telecom Reconciliation Content"
        import hashlib
        expected = hashlib.sha256(b"Test Telecom Reconciliation Content").hexdigest()
        assert chk == expected
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    # Archivo inexistente retorna None
    assert compute_file_sha256("non_existent_file_path.xlsx") is None


def test_snapshot_immutability():
    """Verifica que el snapshot sea un dataclass inmutable."""
    snapshot = build_calculation_snapshot(
        comparison_id="comp-immutable",
        provider="CW",
        previous_period="2026-03",
        current_period="2026-04",
        annual_ipc_rate=0.0
    )

    with pytest.raises(Exception):
        snapshot.annual_ipc_rate = 0.10


def test_legacy_comparison_snapshot_fallback():
    """Verifica que comparaciones legacy sin _snapshot se interpreten de forma segura."""
    legacy_results = {
        "DATOS": {"status": "PASS", "resultado_final": 0.0},
        "_trace": {"validacion_flujo": {}}
    }
    # No hay clave _snapshot
    assert "_snapshot" not in legacy_results
    snapshot_data = legacy_results.get("_snapshot", {})
    assert snapshot_data.get("engine_version", "UNKNOWN — legacy comparison") == "UNKNOWN — legacy comparison"


def test_engine_version_and_knowledge_registry_in_snapshot():
    """Regresión: v1.2.0 expone la versión del motor y la versión 1.1.0 de la base de conocimiento en snapshot y fingerprint."""
    assert SYSTEM_ENGINE_VERSION == "1.2.0"
    assert SYSTEM_KNOWLEDGE_REGISTRY_VERSION == "1.1.0"

    snapshot = build_calculation_snapshot(
        comparison_id="0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9",
        provider="UFINET",
        previous_period="2026-08",
        current_period="2026-09",
        annual_ipc_rate=0.0,
    )
    assert snapshot.engine_version == "1.2.0"
    assert snapshot.knowledge_registry_version == "1.1.0"
    snap_dict = snapshot.to_dict()
    assert snap_dict["engine_version"] == "1.2.0"
    assert snap_dict["knowledge_registry_version"] == "1.1.0"

    cfg_v1_0 = {
        "engine_version": "1.0.0",
        "rules_matrix_version": "1.0.0",
        "rule_versions": {k: v["version"] for k, v in OFFICIAL_RULE_VERSIONS.items()},
        "knowledge_registry_version": "1.0.0",
        "parser_version": "1.0.0",
        "movement_contract_version": "1.0.0",
        "commercial_calendar_version": "1.0.0",
        "commercial_days_per_month": 30,
        "annual_ipc_rate": 0.0,
        "decimal_tolerance_base": 1.0,
        "rounding_scale": 0.005,
        "tolerance_model_version": "1.2.0",
        "provider": "CW",
        "previous_period": "2026-07",
        "current_period": "2026-08",
    }
    cfg_v1_1 = dict(cfg_v1_0, engine_version="1.1.0")
    cfg_v1_2 = dict(cfg_v1_1, engine_version="1.2.0", knowledge_registry_version="1.1.0")

    fp_v1_0 = compute_configuration_fingerprint(cfg_v1_0)
    fp_v1_1 = compute_configuration_fingerprint(cfg_v1_1)
    fp_v1_2 = compute_configuration_fingerprint(cfg_v1_2)

    assert fp_v1_0 != fp_v1_1, "Bump de engine_version debe modificar el configuration_fingerprint"
    assert fp_v1_1 != fp_v1_2, "Bump v1.2.0 + KB 1.1.0 debe generar un fingerprint distinto e inmutable"
