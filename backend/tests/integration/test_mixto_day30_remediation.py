"""
Comprehensive regression tests for PHASE — MIXTO DAY-30 RECONCILIATION ROOT CAUSE REMEDIATION.

Covers all 15 requirements in Section 11:
1. Existing previous-prefactura record with zero monetary value and valid Day-30 evidence.
2. Previous-prefactura record completely absent.
3. Positive previous-period partial billing.
4. February 28 (non-leap vs leap year).
5. February 29 (leap year).
6. Calendar day 31 normalization.
7. Ordinary mid-month activation.
8. Legitimate cancellation.
9. Partial-period continuation.
10. All four providers (CW, CLARO_FIJO, MOVISTAR_FIJO, UFINET).
11. All 17 identified Day-30 / Feb-28 records across the 6 affected comparisons.
12. Exact MIXTO target case (2ee409d2-6f3b-489c-8d9c-a492c3cf9592).
13. Previous FIBRA OPTICA correction protection (d710088d-b694-45ca-997e-f04a257662bb).
14. Deterministic results regardless of input ordering.
15. No synthetic activation without previous-prefactura record presence (and same-sign R-004 invariants).
"""

import datetime
from pathlib import Path
import pytest

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.calculation_engine import (
    calculate_conciliation_for_provider,
    resolve_previous_period_reconstruction,
)
from src.domain.services.excel_parser import (
    parse_backup_jd,
    parse_prefactura_detail,
    parse_prefactura_summary,
)

UPLOADED_DIR = Path(__file__).resolve().parent.parent.parent / "uploaded_files"


def _load_comparison_inputs(cid: str, prev_name: str, curr_name: str, bkp_name: str):
    base = UPLOADED_DIR / cid
    prev_path = base / prev_name
    curr_path = base / curr_name
    bkp_path = base / bkp_name
    if not (prev_path.exists() and curr_path.exists() and bkp_path.exists()):
        pytest.skip(f"Fixture files for comparison {cid} not present in {base}")
    return (
        parse_prefactura_summary(str(prev_path)),
        parse_prefactura_summary(str(curr_path)),
        parse_prefactura_detail(str(prev_path)),
        parse_prefactura_detail(str(curr_path)),
        parse_backup_jd(str(bkp_path)),
    )


# ---------------------------------------------------------------------------
# 1-6 & 15: Unit tests for resolve_previous_period_reconstruction
# ---------------------------------------------------------------------------
class TestResolvePreviousPeriodReconstruction:
    """Tests unitarios de la regla de reconstrucción previa y fecha de inicio de facturación (Step 4)."""

    def test_case_a_existing_zero_value_day30_aug1_billing_routes_to_curr(self):
        # Service Jul 30, Billing Aug 1 -> CURR ACTIVACION 30d (KB-R-001)
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=82703.28,
            full_month_rate_prev=82703.28,
            r55_prev=2756.776,
            init_serv=datetime.date(2026, 7, 30),
            init_fact=datetime.date(2026, 8, 1),
            month_current=datetime.date(2026, 8, 31),
        )
        assert res.action == "APPLY_MOVEMENT"
        assert res.target_period == "CURR"
        assert res.tipo_novedad == "ACTIVACION"
        assert res.dias_impactados == 30
        assert res.rule_id == "KB-R-001"
        assert res.requires_human_review is False

    def test_case_a_explicit_prev_billing_start_routes_to_prev(self):
        # Service and Billing both on Jul 30 -> PREV ACTIVACION 30d (KB-R-005)
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=82703.28,
            full_month_rate_prev=82703.28,
            r55_prev=2756.776,
            init_serv=datetime.date(2026, 7, 30),
            init_fact=datetime.date(2026, 7, 30),
            month_current=datetime.date(2026, 8, 31),
        )
        assert res.action == "APPLY_MOVEMENT"
        assert res.target_period == "PREV"
        assert res.tipo_novedad == "ACTIVACION"
        assert res.dias_impactados == 30
        assert res.rule_id == "KB-R-005"

    def test_case_b_absent_from_prev_prefactura_never_manufactures_activation(self):
        # Ausente en prev_details -> nunca manufacturar activación
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=False,
            val_prev_55=0.0,
            val_curr_55=82703.28,
            full_month_rate_prev=82703.28,
            r55_prev=2756.776,
            init_serv=datetime.date(2026, 7, 30),
            init_fact=datetime.date(2026, 8, 1),
            month_current=datetime.date(2026, 8, 31),
        )
        assert res.action == "NO_MOVEMENT"
        assert res.dias_impactados == 0
        assert res.rule_id == "KB-R-003"

    def test_case_c_positive_partial_billing_preserves_partial_period(self):
        # 2 días facturados en mes anterior -> 28 días faltantes PARTIAL_PERIOD en PREV
        r55 = 2756.776
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=round(r55 * 2, 2),
            val_curr_55=82703.28,
            full_month_rate_prev=82703.28,
            r55_prev=r55,
            init_serv=datetime.date(2026, 7, 28),
            init_fact=datetime.date(2026, 8, 1),
            month_current=datetime.date(2026, 8, 31),
        )
        assert res.action == "APPLY_MOVEMENT"
        assert res.target_period == "PREV"
        assert res.tipo_novedad == "PARTIAL_PERIOD"
        assert res.dias_impactados == 28
        assert res.rule_id == "KB-R-002"

    def test_unsupported_zero_value_mid_month_flags_human_review(self):
        # Presente con $0.00 pero inicio a mitad de mes (día 15 != 30) -> requiere revisión humana
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=82703.28,
            full_month_rate_prev=82703.28,
            r55_prev=2756.776,
            init_serv=datetime.date(2026, 7, 15),
            init_fact=datetime.date(2026, 8, 1),
            month_current=datetime.date(2026, 8, 31),
        )
        assert res.action == "FLAG_HUMAN_REVIEW"
        assert res.dias_impactados == 0
        assert res.requires_human_review is True
        assert res.rule_id == "KB-R-004"

    def test_unsupported_zero_value_zero_current_billing_returns_no_movement(self):
        # Presente con $0.00 y día 30 pero sin facturación actual -> no activa
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=0.0,
            full_month_rate_prev=82703.28,
            r55_prev=2756.776,
            init_serv=datetime.date(2026, 7, 30),
            init_fact=datetime.date(2026, 8, 1),
            month_current=datetime.date(2026, 8, 31),
        )
        assert res.action == "NO_MOVEMENT"
        assert res.dias_impactados == 0

    def test_feb_28_non_leap_year_normalizes_to_day30_curr(self):
        # 28 Feb 2026 (no bisiesto) + 1 Mar facturación -> CURR ACTIVACION 30 días
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=31013.41,
            full_month_rate_prev=31013.41,
            r55_prev=1033.78,
            init_serv=datetime.date(2026, 2, 28),
            init_fact=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 3, 31),
        )
        assert res.action == "APPLY_MOVEMENT"
        assert res.target_period == "CURR"
        assert res.tipo_novedad == "ACTIVACION"
        assert res.dias_impactados == 30

    def test_feb_28_leap_year_is_commercial_day_28_flags_human_review(self):
        # En año bisiesto 2024, Feb 28 NO es el último día del mes (día comercial 28) -> FLAG_HUMAN_REVIEW
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=31013.41,
            full_month_rate_prev=31013.41,
            r55_prev=1033.78,
            init_serv=datetime.date(2024, 2, 28),
            init_fact=datetime.date(2024, 3, 1),
            month_current=datetime.date(2024, 3, 31),
        )
        assert res.action == "FLAG_HUMAN_REVIEW"
        assert res.dias_impactados == 0
        assert res.requires_human_review is True

    def test_feb_29_leap_year_normalizes_to_day30_curr(self):
        # 29 Feb 2024 (bisiesto) + 1 Mar facturación -> CURR ACTIVACION 30 días
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=31013.41,
            full_month_rate_prev=31013.41,
            r55_prev=1033.78,
            init_serv=datetime.date(2024, 2, 29),
            init_fact=datetime.date(2024, 3, 1),
            month_current=datetime.date(2024, 3, 31),
        )
        assert res.action == "APPLY_MOVEMENT"
        assert res.target_period == "CURR"
        assert res.tipo_novedad == "ACTIVACION"
        assert res.dias_impactados == 30

    def test_calendar_day_31_normalizes_to_day30_curr(self):
        # Día 31 de mes (ej. 2026-07-31) + 1 Ago facturación -> CURR ACTIVACION 30 días
        res = resolve_previous_period_reconstruction(
            present_in_prev_prefactura=True,
            val_prev_55=0.0,
            val_curr_55=82703.28,
            full_month_rate_prev=82703.28,
            r55_prev=2756.776,
            init_serv=datetime.date(2026, 7, 31),
            init_fact=datetime.date(2026, 8, 1),
            month_current=datetime.date(2026, 8, 31),
        )
        assert res.action == "APPLY_MOVEMENT"
        assert res.target_period == "CURR"
        assert res.tipo_novedad == "ACTIVACION"
        assert res.dias_impactados == 30


# ---------------------------------------------------------------------------
# 7-10 & 15: Synthetic end-to-end engine & cross-provider tests
# ---------------------------------------------------------------------------
def test_ordinary_mid_month_activation_current_period():
    # Req 7: Activación ordinaria en el mes actual (15 de agosto -> 15 días activos)
    contra = 150369.61
    r55 = (contra * 0.55) / 30.0
    val_curr = round(r55 * 15, 2)

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": 0.0}],
        prefactura_curr_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_curr}],
        prefactura_prev_details=[],
        prefactura_curr_details=[{"marquilla": "MQ_ACT_MID", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_curr}],
        backup_records=[{
            "marquilla": "MQ_ACT_MID",
            "descripcion_servicio": "LAZUS_MIXTO",
            "nombre_operador": "LIBERTY",
            "fecha_inicio_servicio": datetime.date(2026, 8, 15),
            "fecha_inicio_facturacion": datetime.date(2026, 8, 15),
            "fecha_final_facturacion": datetime.date(2026, 8, 31),
            "dias_facturacion": 15,
            "novedad": "Activación",
            "valor_total_servicio": val_curr,
        }],
        month_current=datetime.date(2026, 8, 31),
    )

    mixto = res["MIXTO"]
    assert mixto["status"] == "PASS"
    assert mixto["diferencia"] == val_curr
    assert mixto["resultado_final"] == val_curr
    assert mixto["diferencia_absoluta"] == 0.0
    assert mixto["movements_evidence"]["activaciones_count"] == 1
    assert mixto["movements_evidence"]["records"][0]["dias_impactados"] == 15


def test_legitimate_cancellation_current_period():
    # Req 8: Cancelación legítima (fin 13 de agosto -> 17 días sin facturar, delta negativo)
    contra = 150369.61
    r55 = (contra * 0.55) / 30.0
    val_prev = round(r55 * 30, 2)
    val_curr = round(r55 * 13, 2)

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_prev}],
        prefactura_curr_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_curr}],
        prefactura_prev_details=[{"marquilla": "MQ_CANC", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_prev}],
        prefactura_curr_details=[{"marquilla": "MQ_CANC", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_curr}],
        backup_records=[{
            "marquilla": "MQ_CANC",
            "descripcion_servicio": "LAZUS_MIXTO",
            "nombre_operador": "LIBERTY",
            "fecha_inicio_servicio": datetime.date(2024, 7, 23),
            "fecha_inicio_facturacion": datetime.date(2026, 8, 1),
            "fecha_final_facturacion": datetime.date(2026, 8, 13),
            "dias_facturacion": 13,
            "novedad": "Cancelación",
            "valor_total_servicio": val_curr,
        }],
        month_current=datetime.date(2026, 8, 31),
    )

    mixto = res["MIXTO"]
    assert mixto["status"] == "PASS"
    assert mixto["diferencia"] < 0
    assert mixto["resultado_final"] < 0
    assert mixto["diferencia_absoluta"] <= 0.02
    assert mixto["movements_evidence"]["cancelaciones_count"] == 1
    assert mixto["movements_evidence"]["records"][0]["dias_impactados"] == 17


def test_partial_period_continuation_across_months():
    # Req 9: Continuación parcial (2 días facturados en julio -> 30 días en agosto -> +2 días PARTIAL_PERIOD)
    contra = 150369.61
    r55 = (contra * 0.55) / 30.0
    val_prev = round(r55 * 28, 2)
    val_curr = round(r55 * 30, 2)

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_prev}],
        prefactura_curr_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_curr}],
        prefactura_prev_details=[{"marquilla": "MQ_PART", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_prev}],
        prefactura_curr_details=[{"marquilla": "MQ_PART", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_curr}],
        backup_records=[{
            "marquilla": "MQ_PART",
            "descripcion_servicio": "LAZUS_MIXTO",
            "nombre_operador": "LIBERTY",
            "fecha_inicio_servicio": datetime.date(2026, 7, 2),
            "fecha_inicio_facturacion": datetime.date(2026, 8, 1),
            "fecha_final_facturacion": datetime.date(2026, 8, 31),
            "dias_facturacion": 30,
            "novedad": "Vigente",
            "valor_total_servicio": val_curr,
        }],
        month_current=datetime.date(2026, 8, 31),
    )

    mixto = res["MIXTO"]
    assert mixto["status"] == "PASS"
    assert mixto["diferencia_absoluta"] <= 0.02
    assert mixto["movements_evidence"]["partial_period_count"] == 1
    assert mixto["movements_evidence"]["records"][0]["tipo_novedad"] == "PARTIAL_PERIOD"
    assert mixto["movements_evidence"]["records"][0]["dias_impactados"] == 2


def test_day30_prev_service_curr_billing_plus_cancellation_net_consistency():
    # Modela PA02A02C08, 17A04A13, 09T04H42, 09T04H41 bajo KB-R-001 + KB-R-007:
    # Servicio inicia ene-30 ($0.00 en PREV), facturación inicia feb-01 (+30d ACTIVACION en CURR)
    # y cancela feb-05 (-25d CANCELACION en CURR). Ambos en abril (CURR); neto = +5d.
    contra = 150369.61
    r55 = (contra * 0.55) / 30.0
    val_curr = round(r55 * 5, 2)

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=[{"infraestructura": "DATOS", "contraprestacion": contra, "total_55": 0.0}],
        prefactura_curr_services=[{"infraestructura": "DATOS", "contraprestacion": contra, "total_55": val_curr}],
        prefactura_prev_details=[{"marquilla": "MQ_D30_CANC", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "LIBERTY", "total_55": 0.0}],
        prefactura_curr_details=[{"marquilla": "MQ_D30_CANC", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "LIBERTY", "total_55": val_curr}],
        backup_records=[{
            "marquilla": "MQ_D30_CANC",
            "descripcion_servicio": "LAZUS_DATOS",
            "nombre_operador": "LIBERTY",
            "fecha_inicio_servicio": datetime.date(2026, 1, 30),
            "fecha_inicio_facturacion": datetime.date(2026, 2, 1),
            "fecha_final_facturacion": datetime.date(2026, 2, 5),
            "dias_facturacion": 5,
            "novedad": "Cancelación",
            "valor_total_servicio": val_curr,
        }],
        month_current=datetime.date(2026, 2, 28),
    )

    datos = res["DATOS"]
    assert datos["status"] == "PASS"
    assert datos["diferencia_absoluta"] <= 0.05
    assert datos["movements_evidence"]["activaciones_count"] == 1
    assert datos["movements_evidence"]["cancelaciones_count"] == 1
    assert len(datos["marzo"]["activaciones"]) == 0
    assert len(datos["abril"]["activaciones"]) == 1
    assert datos["abril"]["activaciones"][0]["dias"] == 30
    assert datos["abril"]["cancelaciones"][0]["dias_sin_facturar"] == 25
    assert all(m["mes_periodo"] == "CURR" for m in datos["movements_evidence"]["records"])


def test_service_and_billing_both_in_prev_period_day30():
    # Req 2 & Cat B: Servicio e inicio de facturación ambos en PREV (2026-07-30) -> PREV ACTIVACION (KB-R-005)
    contra = 150369.61
    val_curr = round(contra * 0.55, 2)
    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": 0.0}],
        prefactura_curr_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_curr}],
        prefactura_prev_details=[{"marquilla": "MQ_PREV_BOTH", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": 0.0}],
        prefactura_curr_details=[{"marquilla": "MQ_PREV_BOTH", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_curr}],
        backup_records=[{
            "marquilla": "MQ_PREV_BOTH",
            "descripcion_servicio": "LAZUS_MIXTO",
            "nombre_operador": "LIBERTY",
            "fecha_inicio_servicio": datetime.date(2026, 7, 30),
            "fecha_inicio_facturacion": datetime.date(2026, 7, 30),
            "fecha_final_facturacion": datetime.date(2026, 8, 31),
            "dias_facturacion": 30,
            "novedad": "Vigente",
            "valor_total_servicio": val_curr,
        }],
        month_current=datetime.date(2026, 8, 31),
    )

    mixto = res["MIXTO"]
    assert mixto["status"] == "PASS"
    assert len(mixto["marzo"]["activaciones"]) == 1
    assert len(mixto["abril"]["activaciones"]) == 0
    rec = mixto["movements_evidence"]["records"][0]
    assert rec["mes_periodo"] == "PREV"
    assert rec["extra_info"]["kb_rule_id"] == "KB-R-005"


def test_ambiguous_or_contradictory_dates_flag_human_review_no_synthetic_impact():
    # Req 5, 6, 18, 20: Missing billing start, contradictory dates, and ambiguous mid-month zero-prev
    # deben escalar a revisión humana con 0 contribución financiera sintética.
    contra = 150369.61
    val_curr = round(contra * 0.55, 2)

    scenarios = [
        # Missing fecha_inicio_facturacion
        {
            "marquilla": "MQ_MISS_FACT",
            "fecha_inicio_servicio": datetime.date(2026, 7, 30),
            "fecha_inicio_facturacion": None,
            "fecha_final_facturacion": datetime.date(2026, 8, 31),
        },
        # Contradictory: fecha_inicio_facturacion < fecha_inicio_servicio
        {
            "marquilla": "MQ_CONTRA",
            "fecha_inicio_servicio": datetime.date(2026, 8, 10),
            "fecha_inicio_facturacion": datetime.date(2026, 8, 1),
            "fecha_final_facturacion": datetime.date(2026, 8, 31),
        },
        # Ambiguous: mid-month start (July 15) with $0.00 in prev and Day 1 Aug billing
        {
            "marquilla": "MQ_AMBIG",
            "fecha_inicio_servicio": datetime.date(2026, 7, 15),
            "fecha_inicio_facturacion": datetime.date(2026, 8, 1),
            "fecha_final_facturacion": datetime.date(2026, 8, 31),
        },
    ]

    for sc in scenarios:
        res = calculate_conciliation_for_provider(
            provider=ProviderEnum.CW,
            prefactura_prev_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": 0.0}],
            prefactura_curr_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_curr}],
            prefactura_prev_details=[{"marquilla": sc["marquilla"], "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": 0.0}],
            prefactura_curr_details=[{"marquilla": sc["marquilla"], "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_curr}],
            backup_records=[{
                "marquilla": sc["marquilla"],
                "descripcion_servicio": "LAZUS_MIXTO",
                "nombre_operador": "LIBERTY",
                "fecha_inicio_servicio": sc["fecha_inicio_servicio"],
                "fecha_inicio_facturacion": sc["fecha_inicio_facturacion"],
                "fecha_final_facturacion": sc["fecha_final_facturacion"],
                "dias_facturacion": 30,
                "novedad": "Vigente",
                "valor_total_servicio": val_curr,
            }],
            month_current=datetime.date(2026, 8, 31),
        )
        mixto = res["MIXTO"]
        assert mixto["resultado_final"] == 0.0
        assert mixto["movements_evidence"]["total_contributing"] == 0
        ka = mixto["knowledge_audit"]
        assert ka["requires_human_review"] is True
        assert len(ka["human_review_flags"]) == 1
        assert ka["human_review_flags"][0]["marquilla"] == sc["marquilla"]
        assert ka["human_review_flags"][0]["rule_id"] == "KB-R-004"


def test_reuse_of_approved_rule_kb_r001_in_future_equivalent_comparison():
    # Req 17: Reutilización determinística de KB-R-001 en período futuro (Oct 30 2027 -> Nov 1 2027)
    contra = 200000.00
    val_curr = round(contra * 0.55, 2)

    for prov, infra, desc, oper in [
        (ProviderEnum.MOVISTAR_FIJO, "SERVICIO DE DATOS", "MOVISTAR_DATOS", "MOVISTAR"),
        (ProviderEnum.UFINET, "SERVICIO DE DATOS", "UFINET_DATOS", "UFINET"),
    ]:
        res = calculate_conciliation_for_provider(
            provider=prov,
            prefactura_prev_services=[{"infraestructura": infra, "contraprestacion": contra, "total_55": 0.0}],
            prefactura_curr_services=[{"infraestructura": infra, "contraprestacion": contra, "total_55": val_curr}],
            prefactura_prev_details=[{"marquilla": "MQ_FUT_2027", "descripcion_servicio": desc, "nombre_operador": oper, "total_55": 0.0}],
            prefactura_curr_details=[{"marquilla": "MQ_FUT_2027", "descripcion_servicio": desc, "nombre_operador": oper, "total_55": val_curr}],
            backup_records=[{
                "marquilla": "MQ_FUT_2027",
                "descripcion_servicio": desc,
                "nombre_operador": oper,
                "fecha_inicio_servicio": datetime.date(2027, 10, 30),
                "fecha_inicio_facturacion": datetime.date(2027, 11, 1),
                "fecha_final_facturacion": datetime.date(2027, 11, 30),
                "dias_facturacion": 30,
                "novedad": "Vigente",
                "valor_total_servicio": val_curr,
            }],
            month_current=datetime.date(2027, 11, 30),
        )
        svc = res[infra]
        assert svc["status"] == "PASS"
        assert svc["resultado_final"] == val_curr
        assert len(svc["marzo"]["activaciones"]) == 0
        assert len(svc["abril"]["activaciones"]) == 1
        rec = svc["movements_evidence"]["records"][0]
        assert rec["mes_periodo"] == "CURR"
        assert rec["extra_info"]["kb_rule_id"] == "KB-R-001"
        assert rec["extra_info"]["kb_rule_version"] == "1.0.0"
        assert svc["knowledge_audit"]["applied_rules"][0]["rule_id"] == "KB-R-001"


@pytest.mark.parametrize(
    "provider,infra,desc,oper",
    [
        (ProviderEnum.CW, "MIXTO", "LAZUS_MIXTO", "LIBERTY NETWORKS"),
        (ProviderEnum.CLARO_FIJO, "SERVICIO DE DATOS", "CLARO FIJO_DATOS", "CLARO"),
        (ProviderEnum.MOVISTAR_FIJO, "SERVICIO DE DATOS", "MOVISTAR_DATOS", "MOVISTAR"),
        (ProviderEnum.UFINET, "SERVICIO DE DATOS", "UFINET_DATOS", "UFINET"),
    ],
)
def test_all_four_providers_day30_presence_vs_absence(provider, infra, desc, oper):
    # Req 10 & 15: Aplica de forma sistémica a los 4 proveedores
    contra = 120000.00
    val_curr = round(contra * 0.55, 2)  # 66,000.00
    bkp = [{
        "marquilla": "MQ_PROV_D30",
        "descripcion_servicio": desc,
        "nombre_operador": oper,
        "fecha_inicio_servicio": datetime.date(2026, 7, 30),
        "fecha_inicio_facturacion": datetime.date(2026, 8, 1),
        "fecha_final_facturacion": datetime.date(2026, 8, 31),
        "dias_facturacion": 30,
        "novedad": "Vigente",
        "valor_total_servicio": val_curr,
    }]

    # Con presencia en prev_details ($0.00) -> recupera 30 días y concilia PASS
    res_present = calculate_conciliation_for_provider(
        provider=provider,
        prefactura_prev_services=[{"infraestructura": infra, "contraprestacion": contra, "total_55": 0.0}],
        prefactura_curr_services=[{"infraestructura": infra, "contraprestacion": contra, "total_55": val_curr}],
        prefactura_prev_details=[{"marquilla": "MQ_PROV_D30", "descripcion_servicio": desc, "nombre_operador": oper, "total_55": 0.0}],
        prefactura_curr_details=[{"marquilla": "MQ_PROV_D30", "descripcion_servicio": desc, "nombre_operador": oper, "total_55": val_curr}],
        backup_records=bkp,
        month_current=datetime.date(2026, 8, 31),
    )
    assert res_present[infra]["status"] == "PASS"
    assert res_present[infra]["resultado_final"] == val_curr
    assert res_present[infra]["movements_evidence"]["activaciones_count"] == 1
    assert res_present[infra]["movements_evidence"]["records"][0]["mes_periodo"] == "CURR"
    assert res_present[infra]["movements_evidence"]["records"][0]["extra_info"]["kb_rule_id"] == "KB-R-001"

    # Sin presencia en prev_details -> NO fabrica activación sintética
    res_absent = calculate_conciliation_for_provider(
        provider=provider,
        prefactura_prev_services=[{"infraestructura": infra, "contraprestacion": contra, "total_55": 0.0}],
        prefactura_curr_services=[{"infraestructura": infra, "contraprestacion": contra, "total_55": val_curr}],
        prefactura_prev_details=[],
        prefactura_curr_details=[{"marquilla": "MQ_PROV_D30", "descripcion_servicio": desc, "nombre_operador": oper, "total_55": val_curr}],
        backup_records=bkp,
        month_current=datetime.date(2026, 8, 31),
    )
    assert res_absent[infra]["resultado_final"] == 0.0
    assert res_absent[infra]["movements_evidence"]["total_contributing"] == 0
    assert res_absent[infra]["status"] == "FAIL"


def test_same_sign_reconciliation_and_r004_strict_one_peso_boundary():
    # Verifica preservación de fórmula oficial abs(motor - real) y tolerancia R-004 == $1.00 COP
    contra = 100000.00
    r55 = (contra * 0.55) / 30.0
    val_motor_15d = round(r55 * 15, 2)

    def _run(val_curr_override: float):
        return calculate_conciliation_for_provider(
            provider=ProviderEnum.CW,
            prefactura_prev_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": 0.0}],
            prefactura_curr_services=[{"infraestructura": "MIXTO", "contraprestacion": contra, "total_55": val_curr_override}],
            prefactura_prev_details=[],
            prefactura_curr_details=[{"marquilla": "MQ_TOL", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "LIBERTY", "total_55": val_curr_override}],
            backup_records=[{
                "marquilla": "MQ_TOL",
                "descripcion_servicio": "LAZUS_MIXTO",
                "nombre_operador": "LIBERTY",
                "fecha_inicio_servicio": datetime.date(2026, 8, 15),
                "fecha_inicio_facturacion": datetime.date(2026, 8, 15),
                "fecha_final_facturacion": datetime.date(2026, 8, 31),
                "dias_facturacion": 15,
                "novedad": "Activación",
                "valor_total_servicio": val_curr_override,
            }],
            month_current=datetime.date(2026, 8, 31),
        )["MIXTO"]

    # Exactamente $1.00 COP -> PASS
    exact_1 = _run(round(val_motor_15d + 1.00, 2))
    assert exact_1["diferencia_absoluta"] == 1.00
    assert exact_1["tolerancia_aplicada"] == 1.00
    assert exact_1["status"] == "PASS"

    # $1.01 COP -> FAIL
    over_1 = _run(round(val_motor_15d + 1.01, 2))
    assert over_1["diferencia_absoluta"] == 1.01
    assert over_1["status"] == "FAIL"

    # Signos opuestos (+val vs -val) NO deben pasar jamás
    opposite = _run(-val_motor_15d)
    assert opposite["diferencia"] == -val_motor_15d
    assert opposite["resultado_final"] == val_motor_15d
    assert opposite["diferencia_absoluta"] == round(2 * val_motor_15d, 2)
    assert opposite["status"] == "FAIL"


# ---------------------------------------------------------------------------
# 12 & 14: Exact MIXTO target case (2ee409d2) & order invariance
# ---------------------------------------------------------------------------
def test_target_comparison_2ee409d2_cw_mixto_and_all_services():
    # Req 12: Exact target comparison 2ee409d2-6f3b-489c-8d9c-a492c3cf9592 (CW Jul->Aug 2026)
    prev_s, curr_s, prev_d, curr_d, bkp = _load_comparison_inputs(
        "2ee409d2-6f3b-489c-8d9c-a492c3cf9592",
        "PREFACTURA_PREV_C&W Uso de Infraestructura julio 2026 (1).xlsx",
        "PREFACTURA_CURR_C&W Uso de Infraestructura agosto 2026 (1).xlsx",
        "BACKUP_JD_Backup JD 20260831 (1).xlsx",
    )

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prev_s,
        prefactura_curr_services=curr_s,
        prefactura_prev_details=prev_d,
        prefactura_curr_details=curr_d,
        backup_records=bkp,
        month_current=datetime.date(2026, 8, 31),
    )

    expected_cw_services = {
        "DATOS", "INTERWAN", "VIDEO", "MIXTO",
        "FIBRA OPTICA", "VOZ", "7 UNIDADES DE RACK", "SERVICIO DE PUERTO OPTICO",
    }
    assert expected_cw_services.issubset(set(res.keys()))
    for infra in expected_cw_services:
        assert res[infra]["status"] == "PASS", f"{infra} failed: {res[infra]}"
        assert res[infra]["diferencia_absoluta"] <= 1.00

    mixto = res["MIXTO"]
    assert round(mixto["diferencia"], 2) == 41351.64
    assert round(mixto["resultado_final"], 2) == 41351.65
    assert round(mixto["diferencia_absoluta"], 2) == 0.01
    assert mixto["status"] == "PASS"
    assert mixto["absorbido_redondeo"] is True
    assert mixto["tolerancia_aplicada"] == 1.00

    ev = mixto["movements_evidence"]
    assert ev["total_evaluated"] == 210
    assert ev["total_contributing"] == 3
    assert ev["activaciones_count"] == 1
    assert ev["partial_period_count"] == 1
    assert ev["cancelaciones_count"] == 1

    by_mq = {m["marquilla"]: m for m in ev["records"]}
    assert set(by_mq.keys()) == {"21A04C38", "66T01C12", "66A01B14"}
    assert by_mq["21A04C38"]["tipo_novedad"] == "ACTIVACION"
    assert by_mq["21A04C38"]["mes_periodo"] == "CURR"
    assert by_mq["21A04C38"]["fecha_original"] == "2026-08-01"
    assert by_mq["21A04C38"]["dias_impactados"] == 30
    assert by_mq["21A04C38"]["valor_monetario"] == 82703.29
    assert by_mq["21A04C38"]["extra_info"]["kb_rule_id"] == "KB-R-001"
    assert by_mq["21A04C38"]["extra_info"]["kb_case_id"] == "KB-C-001"

    # Ninguna activación de julio (PREV) debe atribuirse a 21A04C38
    assert [a["marquilla"] for a in mixto["marzo"]["activaciones"]] == ["66T01C12"]
    assert mixto["marzo"]["neto"] == 5513.55
    assert [a["marquilla"] for a in mixto["abril"]["activaciones"]] == ["21A04C38"]
    assert mixto["abril"]["neto"] == 35838.10
    assert mixto["knowledge_audit"]["requires_human_review"] is False

    assert by_mq["66T01C12"]["tipo_novedad"] == "PARTIAL_PERIOD"
    assert by_mq["66T01C12"]["mes_periodo"] == "PREV"
    assert by_mq["66T01C12"]["dias_impactados"] == 2
    assert by_mq["66T01C12"]["valor_monetario"] == 5513.55

    assert by_mq["66A01B14"]["tipo_novedad"] == "CANCELACION"
    assert by_mq["66A01B14"]["mes_periodo"] == "CURR"
    assert by_mq["66A01B14"]["dias_impactados"] == 17
    assert by_mq["66A01B14"]["valor_monetario"] == 46865.19


def test_target_comparison_2ee409d2_input_order_determinism():
    # Req 14: Determinismo independiente del orden de entrada
    prev_s, curr_s, prev_d, curr_d, bkp = _load_comparison_inputs(
        "2ee409d2-6f3b-489c-8d9c-a492c3cf9592",
        "PREFACTURA_PREV_C&W Uso de Infraestructura julio 2026 (1).xlsx",
        "PREFACTURA_CURR_C&W Uso de Infraestructura agosto 2026 (1).xlsx",
        "BACKUP_JD_Backup JD 20260831 (1).xlsx",
    )

    res_fwd = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prev_s,
        prefactura_curr_services=curr_s,
        prefactura_prev_details=prev_d,
        prefactura_curr_details=curr_d,
        backup_records=bkp,
        month_current=datetime.date(2026, 8, 31),
    )
    res_rev = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=list(reversed(prev_s)),
        prefactura_curr_services=list(reversed(curr_s)),
        prefactura_prev_details=list(reversed(prev_d)),
        prefactura_curr_details=list(reversed(curr_d)),
        backup_records=list(reversed(bkp)),
        month_current=datetime.date(2026, 8, 31),
    )

    for infra in res_fwd:
        assert res_fwd[infra]["status"] == res_rev[infra]["status"]
        assert res_fwd[infra]["resultado_final"] == res_rev[infra]["resultado_final"]
        assert res_fwd[infra]["diferencia_absoluta"] == res_rev[infra]["diferencia_absoluta"]
        assert res_fwd[infra]["movements_evidence"]["total_contributing"] == res_rev[infra]["movements_evidence"]["total_contributing"]


# ---------------------------------------------------------------------------
# 11: All 17 identified Day-30 / Feb-28 records across the 6 comparisons
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "cid,provider,month_curr,rate,prev_f,curr_f,bkp_f,infra,expected_mqs,expected_status,expected_motor,expected_diff",
    [
        (
            "b6a24cd4-d268-49f3-a135-dd7a4649edaf", ProviderEnum.CW, datetime.date(2026, 2, 1), 0.0,
            "PREFACTURA_PREV_C&W Uso de Infraestructura enero 2026.xlsx",
            "PREFACTURA_CURR_C&W Uso de Infraestructura febrero 2026.xlsx",
            "BACKUP_JD_Backup JD 20260228_.xlsx",
            "DATOS", ["PA02A02C06", "PA02A02C07", "PA02A02C08"], "PASS", 1736769.00, 0.11,
        ),
        (
            "88824e2c-240b-40bc-a234-164780df9483", ProviderEnum.CW, datetime.date(2025, 1, 1), 0.052,
            "PREFACTURA_PREV_C&W Uso de Infraestructura diciembre 2024.xlsx",
            "PREFACTURA_CURR_C&W Uso de Infraestructura enero 2025.xlsx",
            "BACKUP_JD_BackUp JD 20250131.xlsx",
            "DATOS", ["PA02A02C04", "PA02A02C05"], "FAIL", 4047593.03, 3.62,
        ),
        (
            "2ee409d2-6f3b-489c-8d9c-a492c3cf9592", ProviderEnum.CW, datetime.date(2026, 8, 1), 0.0,
            "PREFACTURA_PREV_C&W Uso de Infraestructura julio 2026 (1).xlsx",
            "PREFACTURA_CURR_C&W Uso de Infraestructura agosto 2026 (1).xlsx",
            "BACKUP_JD_Backup JD 20260831 (1).xlsx",
            "MIXTO", ["21A04C38"], "PASS", 41351.65, 0.01,
        ),
        (
            "77a9c2bf-2a08-4f0d-ad96-2a7765b26deb", ProviderEnum.CW, datetime.date(2026, 6, 1), 0.0,
            "PREFACTURA_PREV_C&W Uso de Infraestructura mayo 2026.xlsx",
            "PREFACTURA_CURR_C&W Uso de Infraestructura junio 2026.xlsx",
            "BACKUP_JD_BackUp JD 20260630.xlsx",
            "VIDEO", ["05A04B16"], "PASS", 36182.32, 0.01,
        ),
        (
            "77a9c2bf-2a08-4f0d-ad96-2a7765b26deb", ProviderEnum.CW, datetime.date(2026, 6, 1), 0.0,
            "PREFACTURA_PREV_C&W Uso de Infraestructura mayo 2026.xlsx",
            "PREFACTURA_CURR_C&W Uso de Infraestructura junio 2026.xlsx",
            "BACKUP_JD_BackUp JD 20260630.xlsx",
            "FIBRA OPTICA", ["01FS30A40"], "PASS", 424544.16, 0.00,
        ),
        (
            "7571d883-6423-4043-b999-8130e5878b66", ProviderEnum.CW, datetime.date(2026, 3, 1), 0.0,
            "PREFACTURA_PREV_C&W Uso de Infraestructura febrero 2026.xlsx",
            "PREFACTURA_CURR_C&W Uso de Infraestructura marzo 2026.xlsx",
            "BACKUP_JD_BackUp JD 20260331.xlsx",
            "VIDEO", ["17A04A08", "17A04H08", "17A04H10", "17A04A13"], "PASS", 995530.72, 0.07,
        ),
        (
            "f8e28905-5fd7-4940-a660-450ac960d662", ProviderEnum.CLARO_FIJO, datetime.date(2026, 1, 1), 0.051,
            "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura diciembre 2025.xlsx",
            "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura enero 2026.xlsx",
            "BACKUP_JD_Backup JD 20260131.xlsx",
            "SERVICIO DE DATOS", ["09T04H42", "09T04H41", "09A04J08", "09A04J13", "09A04K02"], "FAIL", 4550465.16, 5.73,
        ),
    ],
)
def test_all_17_day30_feb28_records_restored_across_6_comparisons(
    cid, provider, month_curr, rate, prev_f, curr_f, bkp_f,
    infra, expected_mqs, expected_status, expected_motor, expected_diff,
):
    # Req 11: Verifica individualmente los 17 registros distribuidos en las 6 comparaciones afectadas
    prev_s, curr_s, prev_d, curr_d, bkp = _load_comparison_inputs(cid, prev_f, curr_f, bkp_f)
    res = calculate_conciliation_for_provider(
        provider=provider,
        prefactura_prev_services=prev_s,
        prefactura_curr_services=curr_s,
        prefactura_prev_details=prev_d,
        prefactura_curr_details=curr_d,
        backup_records=bkp,
        month_current=month_curr,
        allowed_rate=rate,
    )

    svc = res[infra]
    assert svc["status"] == expected_status
    assert svc["resultado_final"] == pytest.approx(expected_motor, abs=0.01)
    assert svc["diferencia_absoluta"] == pytest.approx(expected_diff, abs=0.01)

    curr_acts = {
        m["marquilla"]: m
        for m in svc["movements_evidence"]["records"]
        if m["mes_periodo"] == "CURR" and m["tipo_novedad"] == "ACTIVACION"
    }
    prev_acts_mqs = {
        m["marquilla"]
        for m in svc["movements_evidence"]["records"]
        if m["mes_periodo"] == "PREV" and m["tipo_novedad"] == "ACTIVACION"
    }
    for mq in expected_mqs:
        assert mq in curr_acts, f"Expected {mq} as CURR ACTIVACION in {cid} ({infra})"
        assert mq not in prev_acts_mqs, f"{mq} must NOT be in PREV in {cid} ({infra})"
        assert curr_acts[mq]["dias_impactados"] == 30
        assert curr_acts[mq]["extra_info"]["kb_rule_id"] == "KB-R-001"


# ---------------------------------------------------------------------------
# 13: Protection of previous FIBRA OPTICA correction (d710088d)
# ---------------------------------------------------------------------------
def test_fibra_optica_d710088d_protection_intact():
    # Req 13: La corrección previa de CLARO_FIJO / FIBRA OPTICA permanece intacta
    prev_s, curr_s, prev_d, curr_d, bkp = _load_comparison_inputs(
        "d710088d-b694-45ca-997e-f04a257662bb",
        "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura julio 2026.xlsx",
        "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura agosto 2026.xlsx",
        "BACKUP_JD_Backup JD 20260831.xlsx",
    )

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_s,
        prefactura_curr_services=curr_s,
        prefactura_prev_details=prev_d,
        prefactura_curr_details=curr_d,
        backup_records=bkp,
        month_current=datetime.date(2026, 8, 31),
    )

    fo = res["FIBRA OPTICA"]
    ev = fo["movements_evidence"]
    assert ev["total_evaluated"] == 15
    assert ev["total_contributing"] == 1
    assert ev["activaciones_count"] == 0
    assert ev["cancelaciones_count"] == 0
    assert ev["partial_period_count"] == 1
    assert ev["no_event_count"] == 14
    assert ev["records"][0]["marquilla"] == "01FS37S01"
    assert ev["records"][0]["tipo_novedad"] == "PARTIAL_PERIOD"
    assert fo["diferencia"] == 233036.01
    assert fo["resultado_final"] == 233036.01
    assert fo["diferencia_absoluta"] == 0.00
    assert fo["status"] == "PASS"
