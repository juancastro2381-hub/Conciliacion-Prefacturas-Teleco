"""
Comprehensive Integration & Regression Matrix for New Service Recognition,
Canonical Billing Identity Consolidation, and Evidence Guards (KB-R-009..KB-R-012).
Uses synthetic fixtures and read-only source file replays (zero DB writes).
"""
import datetime
from pathlib import Path
import random
import pytest

from src.application.use_cases.comparisons.calculate_comparison import _build_trace_report
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.calculation_engine import calculate_conciliation_for_provider
from src.domain.services.excel_parser import (
    parse_backup_jd,
    parse_prefactura_detail,
    parse_prefactura_summary,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
UPLOADED_ROOT = BACKEND_ROOT / "uploaded_files"


def _has_dir(comp_id: str) -> bool:
    return (UPLOADED_ROOT / comp_id).exists()


# ---------------------------------------------------------------------------
# TARGET CASES (Non-mutating Real File Replays)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _has_dir("0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9"), reason="Source files absent")
def test_ufinet_0cd0ae66_consolidated_new_service_pass():
    base = UPLOADED_ROOT / "0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9"
    prev_sum = parse_prefactura_summary(str(base / "PREFACTURA_PREV_UFINET - C&W Uso de Infraestructura agosto 2026.xlsx"))
    curr_sum = parse_prefactura_summary(str(base / "PREFACTURA_CURR_UFINET - C&W Uso de Infraestructura septiembre 2026.xlsx"))
    prev_det = parse_prefactura_detail(str(base / "PREFACTURA_PREV_UFINET - C&W Uso de Infraestructura agosto 2026.xlsx"))
    curr_det = parse_prefactura_detail(str(base / "PREFACTURA_CURR_UFINET - C&W Uso de Infraestructura septiembre 2026.xlsx"))
    bkp = parse_backup_jd(str(base / "BACKUP_JD_BackUp JD 20260930.xlsx"))

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=prev_sum,
        prefactura_curr_services=curr_sum,
        prefactura_prev_details=prev_det,
        prefactura_curr_details=curr_det,
        backup_records=bkp,
        month_current=datetime.date(2026, 9, 1),
        allowed_rate=0.0,
    )

    # Exactly 6 categories, NO phantom zero-tariff 7UR_UFINET card
    assert len(res) == 6
    assert "7UR_UFINET" not in res
    assert "07 UNIDADES DE RACK" in res
    assert "42 UNIDADES DE RACK" in res

    rack7 = res["07 UNIDADES DE RACK"]
    assert rack7["status"] == "PASS"
    assert rack7["contraprestacion"] == 1475089.0
    assert rack7["diferencia"] == 432692.63
    assert rack7["resultado_final"] == 432692.77
    assert rack7["diferencia_absoluta"] == 0.14
    assert rack7["absorbido_redondeo"] is True
    assert rack7["cantidad_prev"] == 0
    assert rack7["cantidad_curr"] == 1

    # Single evaluated & contributing activation movement
    ev = rack7["movements_evidence"]
    assert ev["total_evaluated"] == 1
    assert ev["total_contributing"] == 1
    assert ev["activaciones_count"] == 1
    assert len(rack7["abril"]["activaciones"]) == 1
    act = rack7["abril"]["activaciones"][0]
    assert act["marquilla"] == "01A48U06"
    assert act["dias"] == 16
    assert act["valor"] == 432692.77

    # Provenance preserved in MovementRecord.extra_info & KB-R-009 applied
    rec = ev["records"][0]
    assert rec["extra_info"]["raw_descripcion_servicio"] == "7UR_UFINET"
    assert rec["extra_info"]["canonical_infra"] == "7 UNIDADES DE RACK"
    assert rec["extra_info"]["display_infra"] == "07 UNIDADES DE RACK"
    ka = rack7["knowledge_audit"]
    assert ka["registry_version"] == "1.1.0"
    assert any(r["rule_id"] == "KB-R-009" for r in ka["applied_rules"])
    assert ka["requires_human_review"] is False

    # Trace aligns 1:1 with engine categories (no phantom 7UR_UFINET in trace summary)
    trace = _build_trace_report(ProviderEnum.UFINET, prev_sum, curr_sum, prev_det, curr_det, bkp, res)
    assert trace["backup_jd"]["unmapped_backup_records"] == []
    assert "07 UNIDADES DE RACK" in trace["backup_jd"]["novedades_por_infraestructura"]
    assert "7UR_UFINET" not in trace["backup_jd"]["novedades_por_infraestructura"]

    # Remaining 5 categories all stay PASS
    for k, v in res.items():
        assert v["status"] == "PASS", f"Expected {k} to remain PASS"


@pytest.mark.skipif(not _has_dir("30e7e8be-79c3-43bd-9057-0f0892717ed5"), reason="Source files absent")
def test_ufinet_30e7e8be_continuation_pass():
    base = UPLOADED_ROOT / "30e7e8be-79c3-43bd-9057-0f0892717ed5"
    prev_sum = parse_prefactura_summary(str(base / "PREFACTURA_PREV_UFINET - C&W Uso de Infraestructura septiembre 2026.xlsx"))
    curr_sum = parse_prefactura_summary(str(base / "PREFACTURA_CURR_UFINET - C&W Uso de Infraestructura octubre 2026.xlsx"))
    prev_det = parse_prefactura_detail(str(base / "PREFACTURA_PREV_UFINET - C&W Uso de Infraestructura septiembre 2026.xlsx"))
    curr_det = parse_prefactura_detail(str(base / "PREFACTURA_CURR_UFINET - C&W Uso de Infraestructura octubre 2026.xlsx"))
    bkp = parse_backup_jd(str(base / "BACKUP_JD_BackUp JD 20261031.xlsx"))

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=prev_sum,
        prefactura_curr_services=curr_sum,
        prefactura_prev_details=prev_det,
        prefactura_curr_details=curr_det,
        backup_records=bkp,
        month_current=datetime.date(2026, 10, 1),
        allowed_rate=0.0,
    )

    assert len(res) == 6
    assert "7UR_UFINET" not in res
    rack7 = res["07 UNIDADES DE RACK"]
    assert rack7["status"] == "PASS"
    assert rack7["diferencia"] == 378606.05
    assert rack7["resultado_final"] == 378606.18
    assert rack7["diferencia_absoluta"] == 0.13
    assert rack7["movements_evidence"]["total_contributing"] == 1
    assert rack7["movements_evidence"]["partial_period_count"] == 1
    assert len(rack7["abril"]["activaciones"]) == 0  # Day-1 cycle NOT misclassified as new activation!
    rule_ids = {r["rule_id"] for r in rack7["knowledge_audit"]["applied_rules"]}
    assert {"KB-R-002", "KB-R-009"}.issubset(rule_ids)


# ---------------------------------------------------------------------------
# SECTION 14 REGRESSION MATRIX (Synthetic & Isolated Scenarios)
# ---------------------------------------------------------------------------

def test_new_infrastructure_day1_and_midmonth_activations():
    contra = 1475089.00
    r55 = (contra / 30.0) * 0.55

    # Day-1 full month activation (30 days)
    res_day1 = calculate_conciliation_for_provider(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=[],
        prefactura_curr_services=[{"infraestructura": "07 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": contra, "total_55": round(r55 * 30, 2)}],
        prefactura_prev_details=[],
        prefactura_curr_details=[{"marquilla": "NEW_DAY1", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": round(r55 * 30, 2)}],
        backup_records=[{
            "marquilla": "NEW_DAY1", "nombre_tenedor": "HOLDER", "descripcion_servicio": "7UR_UFINET",
            "nombre_operador": "LIBERTY", "fecha_inicio_servicio": datetime.date(2026, 9, 1),
            "fecha_inicio_facturacion": datetime.date(2026, 9, 1), "fecha_final_facturacion": datetime.date(2026, 9, 30),
            "dias_facturacion": 30, "novedad": "Vigente", "valor_total_servicio": round(r55 * 30, 2), "row_num": 1,
        }],
        month_current=datetime.date(2026, 9, 30),
    )
    rk1 = res_day1["07 UNIDADES DE RACK"]
    assert rk1["status"] == "PASS"
    assert rk1["movements_evidence"]["total_contributing"] == 1
    assert rk1["abril"]["activaciones"][0]["dias"] == 30
    assert len(rk1["marzo"]["activaciones"]) == 0
    assert any(r["rule_id"] == "KB-R-010" for r in rk1["knowledge_audit"]["applied_rules"])


def test_new_billing_unit_inside_existing_infrastructure_no_existing_recalc():
    contra = 300000.00
    r55 = (contra * 0.55) / 30.0  # 5500/day
    full_month = round(r55 * 30, 2)  # 165000.00
    new_10d = round(r55 * 10, 2)     # 55000.00

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.MOVISTAR_FIJO,
        prefactura_prev_services=[{"infraestructura": "21 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": contra, "total_55": full_month}],
        prefactura_curr_services=[{"infraestructura": "21 UNIDADES DE RACK", "cantidad": 2, "contraprestacion": contra, "total_55": full_month + new_10d}],
        prefactura_prev_details=[{"marquilla": "EXIST_1", "descripcion_servicio": "MOVISTAR_21UR", "nombre_operador": "MOVISTAR", "total_55": full_month}],
        prefactura_curr_details=[
            {"marquilla": "EXIST_1", "descripcion_servicio": "MOVISTAR_21UR", "nombre_operador": "MOVISTAR", "total_55": full_month},
            {"marquilla": "NEW_2", "descripcion_servicio": "MOVISTAR_21UR", "nombre_operador": "MOVISTAR", "total_55": new_10d},
        ],
        backup_records=[
            {
                "marquilla": "EXIST_1", "nombre_tenedor": "H1", "descripcion_servicio": "MOVISTAR_21UR",
                "nombre_operador": "COLUMBUS", "fecha_inicio_servicio": datetime.date(2024, 1, 1),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 1), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 30, "novedad": "Vigente", "valor_total_servicio": full_month, "row_num": 10,
            },
            {
                "marquilla": "NEW_2", "nombre_tenedor": "H2", "descripcion_servicio": "MOVISTAR_21UR",
                "nombre_operador": "COLUMBUS", "fecha_inicio_servicio": datetime.date(2026, 9, 20),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 20), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 10, "novedad": "Vigente", "valor_total_servicio": new_10d, "row_num": 11,
            },
        ],
        month_current=datetime.date(2026, 9, 30),
    )

    rk21 = res["21 UNIDADES DE RACK"]
    assert rk21["status"] == "PASS"
    assert rk21["diferencia_absoluta"] == 0.0
    # Unchanged EXIST_1 must NOT generate a movement; only NEW_2 contributes
    assert rk21["movements_evidence"]["total_contributing"] == 1
    assert rk21["abril"]["activaciones"][0]["marquilla"] == "NEW_2"
    assert rk21["abril"]["activaciones"][0]["dias"] == 10
    assert len(rk21["marzo"]["activaciones"]) == 0


def test_duplicate_activations_prevent_double_counting_while_preserving_r003_and_shared_marquillas():
    contra = 300000.00
    r55 = (contra * 0.55) / 30.0  # 5500/day
    val_16d = round(r55 * 16, 2)   # 88000.00

    # Conflicting duplicate activation rows (one using 07 UNIDADES DE RACK, one 7UR_UFINET)
    res_dup = calculate_conciliation_for_provider(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=[],
        prefactura_curr_services=[{"infraestructura": "07 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": contra, "total_55": val_16d}],
        prefactura_prev_details=[],
        prefactura_curr_details=[{"marquilla": "DUP_MQ", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": val_16d}],
        backup_records=[
            {
                "marquilla": "DUP_MQ", "nombre_tenedor": "H", "descripcion_servicio": "07 UNIDADES DE RACK",
                "nombre_operador": "UFINET", "fecha_inicio_servicio": datetime.date(2026, 9, 14),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 14), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 16, "novedad": "Vigente", "valor_total_servicio": val_16d, "row_num": 1,
            },
            {
                "marquilla": "DUP_MQ", "nombre_tenedor": "H", "descripcion_servicio": "7UR_UFINET",
                "nombre_operador": "UFINET", "fecha_inicio_servicio": datetime.date(2026, 9, 14),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 14), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 16, "novedad": "Vigente", "valor_total_servicio": val_16d, "row_num": 2,
            },
        ],
        month_current=datetime.date(2026, 9, 30),
    )
    rk = res_dup["07 UNIDADES DE RACK"]
    assert rk["movements_evidence"]["activaciones_count"] == 1  # NO double counting!
    assert rk["resultado_final"] == val_16d
    assert rk["status"] == "PASS"
    assert rk["knowledge_audit"]["requires_human_review"] is True
    assert any(f["flag_code"] == "DUPLICATE_ACTIVATION_CONFLICT" for f in rk["knowledge_audit"]["human_review_flags"])

    # R-003 dual movement + CW shared marquilla in DATOS & MIXTO remain clean
    val_net_10d = round(r55 * 10, 2)
    res_shared = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=[{"infraestructura": "DATOS", "cantidad": 1, "contraprestacion": contra, "total_55": round(r55 * 30, 2)}],
        prefactura_curr_services=[
            {"infraestructura": "DATOS", "cantidad": 1, "contraprestacion": contra, "total_55": round(r55 * 30, 2)},
            {"infraestructura": "MIXTO", "cantidad": 1, "contraprestacion": contra, "total_55": val_net_10d},
        ],
        prefactura_prev_details=[{"marquilla": "72A03B15", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "CW", "total_55": round(r55 * 30, 2)}],
        prefactura_curr_details=[
            {"marquilla": "72A03B15", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "CW", "total_55": round(r55 * 30, 2)},
            {"marquilla": "72A03B15", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "CW", "total_55": val_net_10d},
        ],
        backup_records=[
            {
                "marquilla": "72A03B15", "nombre_tenedor": "H", "descripcion_servicio": "LAZUS_DATOS",
                "nombre_operador": "CW", "fecha_inicio_servicio": datetime.date(2025, 1, 1),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 1), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 30, "novedad": "Vigente", "valor_total_servicio": round(r55 * 30, 2), "row_num": 1,
            },
            {
                "marquilla": "72A03B15", "nombre_tenedor": "H", "descripcion_servicio": "LAZUS_MIXTO",
                "nombre_operador": "CW", "fecha_inicio_servicio": datetime.date(2026, 9, 10),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 10), "fecha_final_facturacion": datetime.date(2026, 9, 20),
                "dias_facturacion": 10, "novedad": "Cancelacion", "valor_total_servicio": val_net_10d, "row_num": 2,
            },
        ],
        month_current=datetime.date(2026, 9, 30),
    )
    assert res_shared["DATOS"]["status"] == "PASS"
    assert res_shared["MIXTO"]["status"] == "PASS"
    assert res_shared["MIXTO"]["movements_evidence"]["activaciones_count"] == 1
    assert res_shared["MIXTO"]["movements_evidence"]["cancelaciones_count"] == 1
    assert res_shared["MIXTO"]["knowledge_audit"]["requires_human_review"] is False


def test_missing_backup_evidence_preserves_fail_with_review_flag_and_no_phantom_cards():
    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=[],
        prefactura_curr_services=[{"infraestructura": "07 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": 1475089.0, "total_55": 432692.63}],
        prefactura_prev_details=[],
        prefactura_curr_details=[{"marquilla": "01A48U06", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": 432692.63}],
        backup_records=[
            # Non-billed unknown catalog row must NOT generate phantom PASS card or alert
            {
                "marquilla": "CAT_UNBILLED", "nombre_tenedor": "H", "descripcion_servicio": "UFINET_CATALOGO_EXTRA",
                "nombre_operador": "UFINET", "fecha_inicio_servicio": datetime.date(2020, 1, 1),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 1), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 30, "novedad": "Vigente", "valor_total_servicio": 0.0, "row_num": 99,
            }
        ],
        month_current=datetime.date(2026, 9, 30),
    )
    assert "UFINET_CATALOGO_EXTRA" not in res
    rk = res["07 UNIDADES DE RACK"]
    assert rk["status"] == "FAIL"
    assert rk["diferencia_absoluta"] == 432692.63
    assert rk["knowledge_audit"]["requires_human_review"] is True
    assert any(f["flag_code"] == "MISSING_OPERATIONAL_EVIDENCE" for f in rk["knowledge_audit"]["human_review_flags"])


def test_r004_strict_boundary_opposite_signs_and_row_order_invariance():
    contra = 300000.00
    r55 = (contra * 0.55) / 30.0  # 5500.0
    act_val = round(r55 * 10, 2)   # 55000.0

    # 1. Exact $1.00 COP -> PASS; $1.01 COP -> FAIL
    for diff_add, expected_status in [(1.00, "PASS"), (1.01, "FAIL")]:
        res = calculate_conciliation_for_provider(
            provider=ProviderEnum.CW,
            prefactura_prev_services=[],
            prefactura_curr_services=[{"infraestructura": "7 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": contra, "total_55": act_val + diff_add}],
            prefactura_prev_details=[],
            prefactura_curr_details=[{"marquilla": "MQ_TOL", "descripcion_servicio": "LAZUS_7UR", "nombre_operador": "CW", "total_55": act_val + diff_add}],
            backup_records=[{
                "marquilla": "MQ_TOL", "nombre_tenedor": "H", "descripcion_servicio": "LAZUS_7UR",
                "nombre_operador": "CW", "fecha_inicio_servicio": datetime.date(2026, 9, 20),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 20), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 10, "novedad": "Vigente", "valor_total_servicio": act_val, "row_num": 1,
            }],
            month_current=datetime.date(2026, 9, 30),
        )
        assert res["7 UNIDADES DE RACK"]["status"] == expected_status

    # 2. Opposite signs (-act_val vs +act_val) must NOT reconcile as PASS
    res_opp = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=[{"infraestructura": "7 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": contra, "total_55": act_val}],
        prefactura_curr_services=[{"infraestructura": "7 UNIDADES DE RACK", "cantidad": 0, "contraprestacion": contra, "total_55": 0.0}],
        prefactura_prev_details=[],
        prefactura_curr_details=[{"marquilla": "MQ_OPP", "descripcion_servicio": "LAZUS_7UR", "nombre_operador": "CW", "total_55": act_val}],
        backup_records=[{
            "marquilla": "MQ_OPP", "nombre_tenedor": "H", "descripcion_servicio": "LAZUS_7UR",
            "nombre_operador": "CW", "fecha_inicio_servicio": datetime.date(2026, 9, 20),
            "fecha_inicio_facturacion": datetime.date(2026, 9, 20), "fecha_final_facturacion": datetime.date(2026, 9, 30),
            "dias_facturacion": 10, "novedad": "Vigente", "valor_total_servicio": act_val, "row_num": 1,
        }],
        month_current=datetime.date(2026, 9, 30),
    )
    assert res_opp["7 UNIDADES DE RACK"]["status"] == "FAIL"
    assert res_opp["7 UNIDADES DE RACK"]["diferencia_absoluta"] == round(2 * act_val, 2)

    # 3. Determinism & row-order invariance across aliases
    rows = [
        {
            "marquilla": "M_A", "nombre_tenedor": "H", "descripcion_servicio": "7UR_UFINET",
            "nombre_operador": "UFINET", "fecha_inicio_servicio": datetime.date(2026, 9, 20),
            "fecha_inicio_facturacion": datetime.date(2026, 9, 20), "fecha_final_facturacion": datetime.date(2026, 9, 30),
            "dias_facturacion": 10, "novedad": "Vigente", "valor_total_servicio": act_val, "row_num": 2,
        },
        {
            "marquilla": "M_A", "nombre_tenedor": "H", "descripcion_servicio": "07 UNIDADES DE RACK",
            "nombre_operador": "UFINET", "fecha_inicio_servicio": datetime.date(2026, 9, 15),
            "fecha_inicio_facturacion": datetime.date(2026, 9, 15), "fecha_final_facturacion": datetime.date(2026, 9, 30),
            "dias_facturacion": 15, "novedad": "Vigente", "valor_total_servicio": round(r55 * 15, 2), "row_num": 1,
        },
    ]
    r1 = calculate_conciliation_for_provider(
        ProviderEnum.UFINET, [], [{"infraestructura": "07 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": contra, "total_55": round(r55 * 15, 2)}],
        [], [{"marquilla": "M_A", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": round(r55 * 15, 2)}],
        rows, datetime.date(2026, 9, 30),
    )
    rows_rev = list(reversed(rows))
    r2 = calculate_conciliation_for_provider(
        ProviderEnum.UFINET, [], [{"infraestructura": "07 UNIDADES DE RACK", "cantidad": 1, "contraprestacion": contra, "total_55": round(r55 * 15, 2)}],
        [], [{"marquilla": "M_A", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": round(r55 * 15, 2)}],
        rows_rev, datetime.date(2026, 9, 30),
    )
    assert r1["07 UNIDADES DE RACK"]["resultado_final"] == r2["07 UNIDADES DE RACK"]["resultado_final"]
    assert r1["07 UNIDADES DE RACK"]["abril"] == r2["07 UNIDADES DE RACK"]["abril"]


def test_w02_full_provenance_across_continuations_cancellations_and_remapping():
    """W-02: Partial continuations (delta>0 & delta<0), cancellations (PREV & CURR), and remaps preserve source lineage without fabricating missing fields."""
    contra = 300000.0
    r55 = (contra * 0.55) / 30.0  # 5500.0

    # 1. Partial continuation +delta (6d -> 16d), CURR early cancellation (end day 20 -> 10 unbilled), PREV detail removal
    val_prev_6 = round(r55 * 6, 2)     # 33000
    val_curr_16 = round(r55 * 16, 2)   # 88000
    val_prev_full = round(r55 * 30, 2) # 165000 (MQ_PREV_REMOVED cancelled full prev? no, 10d billed -> 10d canc)
    val_prev_rem = round(r55 * 20, 2)  # 110000

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=[
            {"infraestructura": "07 UNIDADES DE RACK", "cantidad": 3, "contraprestacion": contra, "total_55": val_prev_6 + val_prev_rem + val_prev_full},
            {"infraestructura": "SERVICIO DE VIDEO", "cantidad": 1, "contraprestacion": contra, "total_55": val_prev_full},
        ],
        prefactura_curr_services=[
            {"infraestructura": "07 UNIDADES DE RACK", "cantidad": 2, "contraprestacion": contra, "total_55": val_curr_16 + val_prev_rem},
            {"infraestructura": "SERVICIO DE DATOS", "cantidad": 1, "contraprestacion": contra, "total_55": val_prev_full},
        ],
        prefactura_prev_details=[
            {"marquilla": "MQ_CONT", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": val_prev_6},
            {"marquilla": "MQ_CANC_CURR", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": val_prev_full},
            {"marquilla": "MQ_PREV_GONE", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": val_prev_rem},
            {"marquilla": "MQ_REMAP", "descripcion_servicio": "UFINET_VIDEO", "nombre_operador": "UFINET", "total_55": val_prev_full},
        ],
        prefactura_curr_details=[
            {"marquilla": "MQ_CONT", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": val_curr_16},
            {"marquilla": "MQ_CANC_CURR", "descripcion_servicio": "7UR_UFINET", "nombre_operador": "UFINET", "total_55": val_prev_rem},
            {"marquilla": "MQ_REMAP", "descripcion_servicio": "UFINET_DATOS", "nombre_operador": "UFINET", "total_55": val_prev_full},
        ],
        backup_records=[
            {
                "marquilla": "MQ_CONT", "nombre_tenedor": "H", "descripcion_servicio": "7UR_UFINET",
                "nombre_operador": "UFINET", "fecha_inicio_servicio": datetime.date(2026, 9, 10),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 10), "fecha_final_facturacion": datetime.date(2026, 9, 30),
                "dias_facturacion": 16, "novedad": "Vigente", "valor_total_servicio": val_curr_16, "row_num": 501,
            },
            {
                "marquilla": "MQ_CANC_CURR", "nombre_tenedor": "H", "descripcion_servicio": "7UR_UFINET",
                "nombre_operador": "UFINET", "fecha_inicio_servicio": datetime.date(2026, 9, 1),
                "fecha_inicio_facturacion": datetime.date(2026, 9, 1), "fecha_final_facturacion": datetime.date(2026, 9, 20),
                "dias_facturacion": 20, "novedad": "Cancelacion", "valor_total_servicio": val_prev_rem, "row_num": 502,
            },
        ],
        month_current=datetime.date(2026, 9, 30),
    )

    recs = res["07 UNIDADES DE RACK"]["movements_evidence"]["records"]
    by_mq = {(r["marquilla"], r["tipo_novedad"], r["mes_periodo"]): r for r in recs}

    # Partial continuation (+10d CURR ACTIVACION) preserves raw_descripcion_servicio & source_row_num
    cont_rec = by_mq[("MQ_CONT", "ACTIVACION", "CURR")]
    assert cont_rec["extra_info"]["raw_descripcion_servicio"] == "7UR_UFINET"
    assert cont_rec["extra_info"]["canonical_infra"] == "7 UNIDADES DE RACK"
    assert cont_rec["extra_info"]["display_infra"] == "07 UNIDADES DE RACK"
    assert cont_rec["extra_info"]["source_row_num"] == 501

    # CURR cancellation preserves raw_descripcion_servicio, dates, & source_row_num
    canc_curr = by_mq[("MQ_CANC_CURR", "CANCELACION", "CURR")]
    assert canc_curr["extra_info"]["raw_descripcion_servicio"] == "7UR_UFINET"
    assert canc_curr["extra_info"]["source_row_num"] == 502
    assert canc_curr["extra_info"]["fecha_final_facturacion"] == "2026-09-20"

    # PREV removal from detail preserves detail provenance and does NOT fabricate source_row_num
    prev_gone = by_mq[("MQ_PREV_GONE", "CANCELACION", "PREV")]
    assert prev_gone["extra_info"]["raw_descripcion_servicio"] == "7UR_UFINET"
    assert "source_row_num" not in prev_gone["extra_info"]

    # Disjoint remapping preserves prev/curr raw descriptions on HumanReviewFlag
    datos_flags = res["SERVICIO DE DATOS"]["knowledge_audit"]["human_review_flags"]
    remap_flags = [f for f in datos_flags if f["flag_code"] == "CROSS_PERIOD_REMAPPING_DETECTED"]
    assert len(remap_flags) == 1
    assert remap_flags[0]["source_evidence"]["prev_raw_descriptions"] == ["UFINET_VIDEO"]
    assert remap_flags[0]["source_evidence"]["curr_raw_descriptions"] == ["UFINET_DATOS"]


def test_w03_w04_zero_tariff_order_trace_parity_and_no_category_flag_duplication():
    """W-03 & W-04: Unmapped zero-tariff contradictory dates do not leak into categories; global flags live in _trace without replicating onto every category."""
    prev_sum = [{"infraestructura": "FIBRA OPTICA", "cantidad": 1, "contraprestacion": 100000.0, "total_55": 55000.0}]
    curr_sum = [
        {"infraestructura": "FIBRA OPTICA", "cantidad": 1, "contraprestacion": 100000.0, "total_55": 55000.0},
        {"infraestructura": "SERVICIO DE DATOS", "cantidad": 1, "contraprestacion": 100000.0, "total_55": 55000.0},
    ]
    prev_det = [
        {"marquilla": "FO1", "descripcion_servicio": "CLARO FIJO_FIBRA OPTICA", "nombre_operador": "CLARO", "total_55": 55000.0},
        # Unmapped zero-tariff detail absent in curr must NOT generate phantom cancellation category
        {"marquilla": "UNMAP_PREV", "descripcion_servicio": "10 UNIDADES ENLACE", "nombre_operador": "CLARO", "total_55": 0.0},
    ]
    curr_det = [
        {"marquilla": "FO1", "descripcion_servicio": "CLARO FIJO_FIBRA OPTICA", "nombre_operador": "CLARO", "total_55": 55000.0},
        {"marquilla": "DT1", "descripcion_servicio": "CLARO FIJO_DATOS", "nombre_operador": "CLARO", "total_55": 55000.0},
    ]
    bkp = [
        # Genuine billed service with contradictory dates -> stays in SERVICIO DE DATOS as CONTRADICTORY_DATES
        {
            "marquilla": "DT1", "nombre_tenedor": "H", "descripcion_servicio": "CLARO FIJO_DATOS",
            "nombre_operador": "CLARO", "fecha_inicio_servicio": datetime.date(2026, 9, 20),
            "fecha_inicio_facturacion": datetime.date(2026, 9, 10), "fecha_final_facturacion": datetime.date(2026, 9, 30),
            "dias_facturacion": 10, "novedad": "Vigente", "valor_total_servicio": 55000.0, "row_num": 1,
        },
        # Unmapped zero-tariff record with contradictory dates -> escalated in _trace, NOT as phantom PASS card
        {
            "marquilla": "UNMAP_C", "nombre_tenedor": "H", "descripcion_servicio": "10 UNIDADES ENLACE",
            "nombre_operador": "CLARO", "fecha_inicio_servicio": datetime.date(2026, 9, 20),
            "fecha_inicio_facturacion": datetime.date(2026, 9, 10), "fecha_final_facturacion": datetime.date(2026, 9, 30),
            "dias_facturacion": 10, "novedad": "Vigente", "valor_total_servicio": 0.0, "row_num": 2,
        },
        # Known non-billed CLARO FIJO_TV METROS catalog row -> quiet catalog retention, no alert
        {
            "marquilla": "TV_01", "nombre_tenedor": "H", "descripcion_servicio": "CLARO FIJO_TV METROS",
            "nombre_operador": "CLARO", "fecha_inicio_servicio": datetime.date(2020, 1, 1),
            "fecha_inicio_facturacion": datetime.date(2026, 9, 1), "fecha_final_facturacion": datetime.date(2026, 9, 30),
            "dias_facturacion": 30, "novedad": "Vigente", "valor_total_servicio": 0.0, "row_num": 3,
        },
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_sum,
        prefactura_curr_services=curr_sum,
        prefactura_prev_details=prev_det,
        prefactura_curr_details=curr_det,
        backup_records=bkp,
        month_current=datetime.date(2026, 9, 30),
    )

    assert "10 UNIDADES ENLACE" not in res
    assert "CLARO FIJO_TV METROS" not in res
    # No unmapped_backup_flags replication across category dicts (W-04)
    for k, v in res.items():
        assert "unmapped_backup_flags" not in v["knowledge_audit"], f"Unexpected replicated key in {k}"

    # Genuine billed service DT1 still flagged for contradictory dates
    dt_flags = res["SERVICIO DE DATOS"]["knowledge_audit"]["human_review_flags"]
    assert any(f["flag_code"] == "CONTRADICTORY_DATES" and f["marquilla"] == "DT1" for f in dt_flags)
    # Unmapped zero-tariff record did not pollute FO1
    assert res["FIBRA OPTICA"]["knowledge_audit"]["requires_human_review"] is False

    # Trace uses identical is_phantom_zero_tariff predicate & captures deduplicated unmapped flags
    trace = _build_trace_report(ProviderEnum.CLARO_FIJO, prev_sum, curr_sum, prev_det, curr_det, bkp, res)
    bkp_trace = trace["backup_jd"]
    assert "10 UNIDADES ENLACE" not in bkp_trace["novedades_por_infraestructura"]
    assert "CLARO FIJO_TV METROS" not in bkp_trace["novedades_por_infraestructura"]
    assert bkp_trace["has_unmapped_review_flags"] is True
    assert len(bkp_trace["unmapped_review_flags"]) == 1
    assert bkp_trace["unmapped_review_flags"][0]["flag_code"] == "UNMAPPED_CONTRADICTORY_DATES"
    assert bkp_trace["unmapped_review_flags"][0]["marquilla"] == "UNMAP_C"

    by_desc = {x["raw_descripcion_servicio"]: x for x in bkp_trace["unmapped_backup_records"]}
    assert by_desc["10 UNIDADES ENLACE"]["decision"] == "ESCALATED_FOR_REVIEW"
    assert by_desc["CLARO FIJO_TV METROS"]["decision"] == "RETAINED_IN_TRACE_NON_BILLED_CATALOG"
    assert by_desc["CLARO FIJO_TV METROS"]["requires_human_review"] is False

