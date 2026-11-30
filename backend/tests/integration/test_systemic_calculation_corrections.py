"""
Comprehensive regression test suite for systemic calculation engine corrections.
Validates:
1. Partial service continuation across months (no double counting).
2. Negative day variation semantic independence from cancellation duration.
3. Multi-detail consolidation without min_val.
4. Correct unbilled days formula: max(0, 30 - days_billed_prev).
5. Full 8-service audit of C&W Dec 2024 -> Jan 2025.
6. Order invariance and multi-provider generalization.
"""

import os
import datetime
from pathlib import Path
import pytest

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.calculation_engine import calculate_conciliation_for_provider
from src.domain.services.excel_parser import (
    parse_prefactura_summary,
    parse_prefactura_detail,
    parse_backup_jd,
)


# ---------------------------------------------------------------------------
# TEST 1: Partial service continuation (6 -> 16 days, e.g. 02A34U05)
# ---------------------------------------------------------------------------
def test_partial_service_continuation_prev_and_curr_net_increase():
    """
    Scenario:
    Previous month: 6 billed days ($149,601.23)
    Current month: 16 billed days ($419,681.32)
    Net variation must be +10 days ($262,300.83).
    Must NOT produce 24 + 16 = 40 days ($1,049,203.30).
    """
    contra_prev = 1360011.20
    contra_curr = 1430731.78
    r55_prev = (contra_prev * 0.55) / 30.0  # 24933.5386
    r55_curr = (contra_curr * 0.55) / 30.0  # 26230.0826

    val_prev = round(r55_prev * 6, 2)   # 149601.23
    val_curr = round(r55_curr * 16, 2)  # 419681.32

    prev_summary = [{"infraestructura": "7 UNIDADES DE RACK", "contraprestacion": contra_prev, "total_55": val_prev}]
    curr_summary = [{"infraestructura": "7 UNIDADES DE RACK", "contraprestacion": contra_curr, "total_55": val_curr}]

    prev_details = [
        {"marquilla": "02A34U05", "descripcion_servicio": "C&W_RACK_7UR", "nombre_operador": "C&W", "total_55": val_prev}
    ]
    curr_details = [
        {"marquilla": "02A34U05", "descripcion_servicio": "C&W_RACK_7UR", "nombre_operador": "C&W", "total_55": val_curr}
    ]
    backup_records = [
        {
            "marquilla": "02A34U05",
            "descripcion_servicio": "C&W_RACK_7UR",
            "nombre_operador": "C&W",
            "fecha_inicio_servicio": datetime.date(2025, 1, 14),
            "fecha_final_facturacion": datetime.date(2025, 1, 31),
            "dias_facturacion": 16,
            "novedad": "Vigente",
            "valor_total_servicio": val_curr
        }
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2025, 1, 31),
        allowed_rate=0.052
    )

    rack = res["7 UNIDADES DE RACK"]
    # IPC: val_prev * 0.052 = 7779.26
    # Net movement: 10 days * r55_curr = 262300.83
    # Total motor = 262300.83 + 7779.26 = 270080.09
    # Real delta = val_curr - val_prev = 270080.09
    assert rack["status"] == "PASS"
    assert rack["diferencia_absoluta"] <= 0.05
    assert len(rack["abril"]["activaciones"]) == 1
    assert rack["abril"]["activaciones"][0]["dias"] == 10
    assert len(rack["marzo"]["activaciones"]) == 0  # No fake reconstructed previous activation!


# ---------------------------------------------------------------------------
# TEST 2: Partial service continuation (10 -> 25 days)
# ---------------------------------------------------------------------------
def test_partial_service_continuation_10_to_25_days():
    """
    Scenario:
    Previous month: 10 billed days
    Current month: 25 billed days
    Net delta must be +15 days.
    """
    rate = 100000.00
    r55 = (rate * 0.55) / 30.0

    prev_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 10, 2)}]
    curr_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 25, 2)}]

    prev_details = [{"marquilla": "MQ_PARTIAL_10_25", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 10, 2)}]
    curr_details = [{"marquilla": "MQ_PARTIAL_10_25", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 25, 2)}]

    backup_records = [
        {
            "marquilla": "MQ_PARTIAL_10_25",
            "descripcion_servicio": "CLARO_DATOS",
            "nombre_operador": "CLARO",
            "fecha_inicio_servicio": datetime.date(2026, 4, 5),
            "dias_facturacion": 25,
            "novedad": "Vigente",
            "valor_total_servicio": round(r55 * 25, 2)
        }
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2026, 4, 30)
    )

    datos = res["SERVICIO DE DATOS"]
    assert datos["status"] == "PASS"
    assert datos["diferencia_absoluta"] <= 0.05
    assert len(datos["abril"]["activaciones"]) == 1
    assert datos["abril"]["activaciones"][0]["dias"] == 15
    assert len(datos["marzo"]["activaciones"]) == 0


# ---------------------------------------------------------------------------
# TEST 3: Partial continuation 20 -> 15 days WITHOUT cancellation evidence
# ---------------------------------------------------------------------------
def test_partial_continuation_reduction_without_cancellation_evidence():
    """
    Scenario:
    Previous month: 20 billed days
    Current month: 15 billed days
    Backup JD has novedad = 'Vigente', no cancellation date.
    Movement record must reflect continuing service with reduced days, NOT commercial cancellation.
    """
    rate = 120000.00
    r55 = (rate * 0.55) / 30.0

    prev_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 20, 2)}]
    curr_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 15, 2)}]

    prev_details = [{"marquilla": "MQ_REDUC_NOCANC", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 20, 2)}]
    curr_details = [{"marquilla": "MQ_REDUC_NOCANC", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 15, 2)}]

    backup_records = [
        {
            "marquilla": "MQ_REDUC_NOCANC",
            "descripcion_servicio": "CLARO_DATOS",
            "nombre_operador": "CLARO",
            "fecha_inicio_servicio": datetime.date(2026, 4, 15),
            "dias_facturacion": 15,
            "novedad": "Vigente",  # Active continuing service!
            "valor_total_servicio": round(r55 * 15, 2)
        }
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2026, 4, 30)
    )

    datos = res["SERVICIO DE DATOS"]
    assert datos["status"] == "PASS"
    assert datos["diferencia_absoluta"] <= 0.05
    # Movement evidence verification
    m_records = datos["movements_evidence"]["records"]
    assert len(m_records) == 1
    rec = m_records[0]
    # Classified semantically as continuing reduction without commercial cancellation
    assert rec["extra_info"].get("es_continuacion_sin_cancelacion") is True
    assert "Continuación parcial con reducción" in rec["motivo_calculo"]
    assert rec["dias_impactados"] == 5  # Exactly 20 - 15 = 5 days


# ---------------------------------------------------------------------------
# TEST 4: Partial continuation 20 -> 15 days WITH explicit cancellation evidence
# ---------------------------------------------------------------------------
def test_partial_continuation_with_explicit_cancellation_evidence():
    """
    Scenario:
    Previous month: 20 billed days
    Current month: 15 billed days
    Backup JD has novedad = 'CANCELACION' and fecha_final_facturacion = 2026-04-15.
    Cancellation duration derived from commercial calendar: 30 - 15 = 15 unbilled days.
    delta_days (-5) is NOT substituted for cancellation duration.
    """
    rate = 120000.00
    r55 = (rate * 0.55) / 30.0

    prev_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 20, 2)}]
    curr_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 15, 2)}]

    prev_details = [{"marquilla": "MQ_CANC_EXPL", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 20, 2)}]
    curr_details = [{"marquilla": "MQ_CANC_EXPL", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 15, 2)}]

    backup_records = [
        {
            "marquilla": "MQ_CANC_EXPL",
            "descripcion_servicio": "CLARO_DATOS",
            "nombre_operador": "CLARO",
            "fecha_inicio_servicio": datetime.date(2026, 4, 1),
            "fecha_final_facturacion": datetime.date(2026, 4, 15),
            "dias_facturacion": 15,
            "novedad": "CANCELACION",
            "valor_total_servicio": round(r55 * 15, 2)
        }
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2026, 4, 30)
    )

    datos = res["SERVICIO DE DATOS"]
    m_records = datos["movements_evidence"]["records"]
    assert len(m_records) == 1
    rec = m_records[0]
    assert rec["tipo_novedad"] == "CANCELACION"
    # Cancellation duration derived from date: 30 - 15 = 15 unbilled days
    assert rec["dias_impactados"] == 15
    assert rec["extra_info"].get("es_continuacion_sin_cancelacion") is False


# ---------------------------------------------------------------------------
# TEST 5: Partial continuation 15 -> 15 days (zero net day variation)
# ---------------------------------------------------------------------------
def test_partial_continuation_zero_net_day_variation():
    """
    Scenario:
    Previous month: 15 billed days
    Current month: 15 billed days
    Net day delta = 0 days. Zero movement impact.
    """
    rate = 100000.00
    r55 = (rate * 0.55) / 30.0

    prev_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 15, 2)}]
    curr_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 15, 2)}]

    prev_details = [{"marquilla": "MQ_ZERO_DIFF", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 15, 2)}]
    curr_details = [{"marquilla": "MQ_ZERO_DIFF", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 15, 2)}]

    backup_records = [
        {
            "marquilla": "MQ_ZERO_DIFF",
            "descripcion_servicio": "CLARO_DATOS",
            "nombre_operador": "CLARO",
            "fecha_inicio_servicio": datetime.date(2026, 4, 15),
            "dias_facturacion": 15,
            "novedad": "Vigente",
            "valor_total_servicio": round(r55 * 15, 2)
        }
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2026, 4, 30)
    )

    datos = res["SERVICIO DE DATOS"]
    assert datos["status"] == "PASS"
    assert datos["diferencia_absoluta"] == 0.00
    assert len(datos["abril"]["activaciones"]) == 0
    assert len(datos["marzo"]["activaciones"]) == 0


# ---------------------------------------------------------------------------
# TEST 6: Unbilled days formula for full-month service (max(0, 30 - 30) = 0)
# ---------------------------------------------------------------------------
def test_unbilled_days_formula_for_full_month_service():
    """
    Scenario:
    A service that billed 30 full days in the previous month.
    unbilled_days_prev = max(0, 30 - 30) = 0 days.
    Must NOT inject an artificial minimum 1 unbilled day.
    """
    rate = 100000.00
    r55 = (rate * 0.55) / 30.0

    prev_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 30, 2)}]
    curr_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 30, 2)}]

    prev_details = [{"marquilla": "MQ_FULL_MONTH", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 30, 2)}]
    curr_details = [{"marquilla": "MQ_FULL_MONTH", "descripcion_servicio": "CLARO_DATOS", "nombre_operador": "CLARO", "total_55": round(r55 * 30, 2)}]

    backup_records = [
        {
            "marquilla": "MQ_FULL_MONTH",
            "descripcion_servicio": "CLARO_DATOS",
            "nombre_operador": "CLARO",
            "fecha_inicio_servicio": datetime.date(2026, 3, 1),
            "dias_facturacion": 30,
            "novedad": "Vigente",
            "valor_total_servicio": round(r55 * 30, 2)
        }
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2026, 4, 30)
    )

    datos = res["SERVICIO DE DATOS"]
    assert datos["status"] == "PASS"
    assert datos["diferencia_absoluta"] == 0.00
    assert len(datos["marzo"]["activaciones"]) == 0
    assert len(datos["marzo"]["cancelaciones"]) == 0


# ---------------------------------------------------------------------------
# TEST 7: Multi-detail consolidation (13 + 12 = 25 billed days, unbilled = 5)
# ---------------------------------------------------------------------------
def test_multi_row_detail_prev_consolidation():
    """
    Scenario:
    Previous month: 2 detail rows for 05A04A05:
    Row 1: 13 billed days ($32,413.54)
    Row 2: 12 billed days ($29,920.19)
    Total billed = 25 days.
    Unbilled days = max(0, 30 - 25) = 5 days.
    Must NOT classify the 12-day row as a cancellation via min_val.
    """
    contra_prev = 136001.12
    contra_curr = 143073.18
    r55_prev = (contra_prev * 0.55) / 30.0  # 2493.3538
    r55_curr = (contra_curr * 0.55) / 30.0  # 2623.0082

    val_row1 = 32413.54  # 13 days
    val_row2 = 29920.19  # 12 days
    val_prev_total = val_row1 + val_row2  # 62333.73 (25 days)
    val_curr = 78690.09  # 30 full days

    prev_summary = [{"infraestructura": "DATOS", "contraprestacion": contra_prev, "total_55": val_prev_total}]
    curr_summary = [{"infraestructura": "DATOS", "contraprestacion": contra_curr, "total_55": val_curr}]

    prev_details = [
        {"marquilla": "05A04A05", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "LAZUS COLOMBIA S.A.S.", "total_55": val_row1},
        {"marquilla": "05A04A05", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "LAZUS COLOMBIA S.A.S.", "total_55": val_row2},
    ]
    curr_details = [
        {"marquilla": "05A04A05", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "LAZUS COLOMBIA S.A.S.", "total_55": val_curr}
    ]

    backup_records = [
        {
            "marquilla": "05A04A05",
            "descripcion_servicio": "LAZUS_DATOS",
            "nombre_operador": "LAZUS COLOMBIA S.A.S.",
            "fecha_inicio_servicio": datetime.date(2024, 12, 18),
            "dias_facturacion": 30,
            "novedad": "Vigente",
            "valor_total_servicio": val_curr
        }
    ]

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2025, 1, 31),
        allowed_rate=0.052
    )

    datos = res["DATOS"]
    # Exactly 5 unbilled days: 5 * r55_curr = 13115.01
    # IPC: 62333.73 * 0.052 = 3241.35
    # Total motor = 13115.01 + 3241.35 = 16356.36
    # Real delta = 78690.09 - 62333.73 = 16356.36
    assert datos["status"] == "PASS"
    assert datos["diferencia_absoluta"] <= 0.05
    assert len(datos["marzo"]["activaciones"]) == 1
    assert datos["marzo"]["activaciones"][0]["dia"] == 5  # Exactly 5 days!
    assert len(datos["marzo"]["cancelaciones"]) == 0     # min_val cancellation eliminated!


# ---------------------------------------------------------------------------
# TEST 8: Real Data Audit of C&W Dec 2024 -> Jan 2025 (All 8 services)
# ---------------------------------------------------------------------------
def test_cw_dec2024_jan2025_real_data_all_eight_services():
    """
    Validates all 8 services of C&W Dec 2024 -> Jan 2025 using real uploaded files:
    1. 7 UNIDADES DE RACK: PASS (residual <= $1.00 COP, $786k error eliminated).
    2. DATOS: FAIL (residual dynamically evaluated > $1.00 COP under R-004, $2,623 error eliminated).
    3. VIDEO: FAIL (residual $1.63 COP > $1.00 COP under frozen R-004 policy).
    4. FIBRA OPTICA: PASS.
    5. INTERWAN: PASS.
    6. MIXTO: PASS.
    7. SERVICIO DE PUERTO OPTICO: PASS.
    8. VOZ: PASS.
    """
    cw_dir = Path("backend/uploaded_files/88824e2c-240b-40bc-a234-164780df9483")
    prev_file = str(cw_dir / "PREFACTURA_PREV_C&W Uso de Infraestructura diciembre 2024.xlsx")
    curr_file = str(cw_dir / "PREFACTURA_CURR_C&W Uso de Infraestructura enero 2025.xlsx")
    backup_file = str(cw_dir / "BACKUP_JD_BackUp JD 20250131.xlsx")

    if not (os.path.exists(prev_file) and os.path.exists(curr_file) and os.path.exists(backup_file)):
        pytest.skip("Archivos reales de C&W Dic 2024 -> Ene 2025 no disponibles.")

    prev_summary = parse_prefactura_summary(prev_file)
    curr_summary = parse_prefactura_summary(curr_file)
    prev_details = parse_prefactura_detail(prev_file)
    curr_details = parse_prefactura_detail(curr_file)
    backup_records = parse_backup_jd(backup_file)

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2025, 1, 31),
        allowed_rate=0.052
    )

    # 1. 7 UNIDADES DE RACK: PASS
    rack = results["7 UNIDADES DE RACK"]
    assert rack["status"] == "PASS"
    assert rack["diferencia_absoluta"] <= 1.00
    assert rack["diferencia_absoluta"] == pytest.approx(0.01, abs=0.05)

    # 2. DATOS: FAIL under R-004 ($1.00 COP fixed), but $2,623 calculation error removed
    datos = results["DATOS"]
    assert datos["status"] == "FAIL"
    assert datos["diferencia_absoluta"] > 1.00
    assert datos["diferencia_absoluta"] < 10.00  # Residual is ~3.62 COP, NOT 2,626.61 COP!

    # 3. VIDEO: FAIL under R-004 ($1.63 COP > $1.00 COP)
    video = results["VIDEO"]
    assert video["status"] == "FAIL"
    assert video["diferencia_absoluta"] == pytest.approx(1.63, abs=0.05)

    # 4-8. Remaining 5 services must be PASS
    assert results["FIBRA OPTICA"]["status"] == "PASS"
    assert results["INTERWAN"]["status"] == "PASS"
    assert results["MIXTO"]["status"] == "PASS"
    assert results["SERVICIO DE PUERTO OPTICO"]["status"] == "PASS"
    assert results["VOZ"]["status"] == "PASS"


# ---------------------------------------------------------------------------
# TEST 9: Order Invariance & Generalization Across Providers
# ---------------------------------------------------------------------------
def test_order_invariance_and_provider_generalization():
    """
    Validates that reversing the order of input detail records produces
    100% identical numerical results and identical status outcomes across providers.
    """
    rate = 150000.00
    r55 = (rate * 0.55) / 30.0

    summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": rate, "total_55": round(r55 * 30 * 2, 2)}]
    details_forward = [
        {"marquilla": "MQ_ORDER_1", "descripcion_servicio": "MOVISTAR_DATOS", "nombre_operador": "MOVISTAR", "total_55": round(r55 * 30, 2)},
        {"marquilla": "MQ_ORDER_2", "descripcion_servicio": "MOVISTAR_DATOS", "nombre_operador": "MOVISTAR", "total_55": round(r55 * 30, 2)},
    ]
    details_reversed = list(reversed(details_forward))

    backup = [
        {"marquilla": "MQ_ORDER_1", "descripcion_servicio": "MOVISTAR_DATOS", "nombre_operador": "MOVISTAR", "fecha_inicio_servicio": datetime.date(2026, 4, 1), "dias_facturacion": 30, "novedad": "Vigente", "valor_total_servicio": round(r55 * 30, 2)},
        {"marquilla": "MQ_ORDER_2", "descripcion_servicio": "MOVISTAR_DATOS", "nombre_operador": "MOVISTAR", "fecha_inicio_servicio": datetime.date(2026, 4, 1), "dias_facturacion": 30, "novedad": "Vigente", "valor_total_servicio": round(r55 * 30, 2)},
    ]

    res_fwd = calculate_conciliation_for_provider(
        provider=ProviderEnum.MOVISTAR_FIJO,
        prefactura_prev_services=summary,
        prefactura_curr_services=summary,
        prefactura_prev_details=details_forward,
        prefactura_curr_details=details_forward,
        backup_records=backup,
        month_current=datetime.date(2026, 4, 30)
    )

    res_rev = calculate_conciliation_for_provider(
        provider=ProviderEnum.MOVISTAR_FIJO,
        prefactura_prev_services=summary,
        prefactura_curr_services=summary,
        prefactura_prev_details=details_reversed,
        prefactura_curr_details=details_reversed,
        backup_records=backup,
        month_current=datetime.date(2026, 4, 30)
    )

    for k in res_fwd:
        assert res_fwd[k]["status"] == res_rev[k]["status"]
        assert res_fwd[k]["resultado_final"] == res_rev[k]["resultado_final"]
        assert res_fwd[k]["diferencia_absoluta"] == res_rev[k]["diferencia_absoluta"]


# ---------------------------------------------------------------------------
# TEST 10: Previous-period reconstruction guard requires billing evidence (Req 5.B)
# ---------------------------------------------------------------------------
def test_previous_period_reconstruction_guard_requires_billing_evidence():
    """
    Requisito 5.B:
    Verifica que:
    1. Un registro sin facturación previa (val_prev_55 == 0.0) NO manufacture una activación previa sintética.
    2. Un registro con facturación previa parcial legítima (0.0 < val_prev_55 < full_month_rate_prev - 100)
       reconstruya los días no facturados del mes previo y los clasifique como PARTIAL_PERIOD.
    """
    contra_rate = 300000.00
    r55 = (contra_rate * 0.55) / 30.0  # 5500.0 COP/día

    # Caso 1: val_prev_55 == 0.0
    summary_zero = [{"infraestructura": "FIBRA OPTICA", "contraprestacion": contra_rate, "total_55": 0.0}]
    curr_summary = [{"infraestructura": "FIBRA OPTICA", "contraprestacion": contra_rate, "total_55": round(r55 * 30, 2)}]
    prev_details_zero = []  # Sin registro en prefactura anterior -> val_prev_55 == 0.0
    curr_details = [{"marquilla": "MQ_ZERO_PREV", "descripcion_servicio": "CLARO FIJO_FIBRA OPTICA", "nombre_operador": "CLARO", "total_55": round(r55 * 30, 2)}]
    backup_zero = [{
        "marquilla": "MQ_ZERO_PREV",
        "descripcion_servicio": "CLARO FIJO_FIBRA OPTICA",
        "nombre_operador": "CLARO",
        "fecha_inicio_servicio": datetime.date(2026, 7, 15),  # Mes anterior
        "fecha_inicio_facturacion": datetime.date(2026, 8, 1),
        "fecha_final_facturacion": datetime.date(2026, 8, 31),
        "dias_facturacion": 30,
        "novedad": "Vigente",
        "valor_total_servicio": round(r55 * 30, 2)
    }]

    res_zero = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=summary_zero,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details_zero,
        prefactura_curr_details=curr_details,
        backup_records=backup_zero,
        month_current=datetime.date(2026, 8, 31)
    )

    fo_zero = res_zero["FIBRA OPTICA"]
    ev_zero = fo_zero["movements_evidence"]
    assert ev_zero["total_contributing"] == 0, "No debe manufacturar activación cuando val_prev_55 == 0"
    assert ev_zero["activaciones_count"] == 0
    assert ev_zero["partial_period_count"] == 0
    assert fo_zero["resultado_final"] == 0.0

    # Caso 2: 0 < val_prev_55 < full_month_rate_prev - 100 (2 días facturados en julio = 11,000 COP)
    val_prev_partial = round(r55 * 2, 2)
    prev_summary_part = [{"infraestructura": "FIBRA OPTICA", "contraprestacion": contra_rate, "total_55": val_prev_partial}]
    prev_details_part = [{"marquilla": "MQ_PARTIAL", "descripcion_servicio": "CLARO FIJO_FIBRA OPTICA", "nombre_operador": "CLARO", "total_55": val_prev_partial}]
    curr_details_part = [{"marquilla": "MQ_PARTIAL", "descripcion_servicio": "CLARO FIJO_FIBRA OPTICA", "nombre_operador": "CLARO", "total_55": round(r55 * 30, 2)}]
    backup_part = [{
        "marquilla": "MQ_PARTIAL",
        "descripcion_servicio": "CLARO FIJO_FIBRA OPTICA",
        "nombre_operador": "CLARO",
        "fecha_inicio_servicio": datetime.date(2026, 7, 28),
        "fecha_inicio_facturacion": datetime.date(2026, 8, 1),
        "fecha_final_facturacion": datetime.date(2026, 8, 31),
        "dias_facturacion": 30,
        "novedad": "Vigente",
        "valor_total_servicio": round(r55 * 30, 2)
    }]

    res_part = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary_part,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details_part,
        prefactura_curr_details=curr_details_part,
        backup_records=backup_part,
        month_current=datetime.date(2026, 8, 31)
    )

    fo_part = res_part["FIBRA OPTICA"]
    ev_part = fo_part["movements_evidence"]
    assert ev_part["total_contributing"] == 1
    assert ev_part["activaciones_count"] == 0
    assert ev_part["partial_period_count"] == 1
    assert ev_part["records"][0]["tipo_novedad"] == "PARTIAL_PERIOD"
    assert ev_part["records"][0]["dias_impactados"] == 28
    assert ev_part["records"][0]["valor_monetario"] == round(r55 * 28, 2)


# ---------------------------------------------------------------------------
# TEST 11: Exact Target Regression (Comparison d710088d, Req 5.C)
# ---------------------------------------------------------------------------
def test_target_comparison_claro_fijo_fibra_optica_exact_regression():
    """
    Requisito 5.C:
    Regresión exacta para el caso objetivo:
    Provider: CLARO_FIJO
    Comparison: d710088d-b694-45ca-997e-f04a257662bb
    Period: July 2026 -> August 2026
    Infrastructure: FIBRA OPTICA

    Métricas requeridas:
    - 15 evaluados
    - 1 contribuyente
    - 0 activaciones
    - 0 cancelaciones
    - 1 PARTIAL_PERIOD
    - 14 NO_EVENT
    - Delta Motor = 233,036.01 COP
    - Delta Real = 233,036.01 COP
    - Difference = 0.00 COP
    - Status = PASS
    - R-004 <= 1.00 COP
    """
    target_dir = Path(__file__).resolve().parent.parent.parent / "uploaded_files" / "d710088d-b694-45ca-997e-f04a257662bb"
    if not target_dir.exists():
        target_dir = Path(__file__).resolve().parent.parent.parent / "uploaded_files" / "d710088b-b694-45ca-997e-f04a257662bb"

    p_curr_path = target_dir / "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura agosto 2026.xlsx"
    p_prev_path = target_dir / "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura julio 2026.xlsx"
    b_jd_path = target_dir / "BACKUP_JD_Backup JD 20260831.xlsx"

    p_curr_s = parse_prefactura_summary(str(p_curr_path))
    p_prev_s = parse_prefactura_summary(str(p_prev_path))
    p_curr_d = parse_prefactura_detail(str(p_curr_path))
    p_prev_d = parse_prefactura_detail(str(p_prev_path))
    b_jd = parse_backup_jd(str(b_jd_path))

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=p_prev_s,
        prefactura_curr_services=p_curr_s,
        prefactura_prev_details=p_prev_d,
        prefactura_curr_details=p_curr_d,
        backup_records=b_jd,
        month_current=datetime.date(2026, 8, 31)
    )

    fo = res["FIBRA OPTICA"]
    ev = fo["movements_evidence"]

    assert ev["total_evaluated"] == 15
    assert ev["total_contributing"] == 1
    assert ev["activaciones_count"] == 0
    assert ev["cancelaciones_count"] == 0
    assert ev["partial_period_count"] == 1
    assert ev["no_event_count"] == 14

    rec = ev["records"][0]
    assert rec["marquilla"] == "01FS37S01"
    assert rec["tipo_novedad"] == "PARTIAL_PERIOD"
    assert rec["dias_impactados"] == 28

    assert round(fo["resultado_final"], 2) == 233036.01
    assert round(fo["diferencia"], 2) == 233036.01
    assert round(fo["diferencia_absoluta"], 2) == 0.00
    assert fo["status"] == "PASS"
    assert fo["tolerancia_aplicada"] <= 1.00


# ---------------------------------------------------------------------------
# TEST 12: Cross-service regression for Claro Fijo August 2026 (Req 5.D)
# ---------------------------------------------------------------------------
def test_claro_fijo_cross_service_regression_august_2026():
    """
    Requisito 5.D:
    Verifica que todos los servicios de Claro Fijo (julio -> agosto 2026) permanezcan en PASS:
    - DATOS
    - VOZ
    - MIXTO
    - 42 UNIDADES DE RACK
    - VIDEO
    - INTERWAN
    - PUERTO OPTICO
    - FIBRA OPTICA
    - FIBRA OPTICA TV
    """
    target_dir = Path(__file__).resolve().parent.parent.parent / "uploaded_files" / "d710088d-b694-45ca-997e-f04a257662bb"
    if not target_dir.exists():
        target_dir = Path(__file__).resolve().parent.parent.parent / "uploaded_files" / "d710088b-b694-45ca-997e-f04a257662bb"

    p_curr_path = target_dir / "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura agosto 2026.xlsx"
    p_prev_path = target_dir / "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura julio 2026.xlsx"
    b_jd_path = target_dir / "BACKUP_JD_Backup JD 20260831.xlsx"

    p_curr_s = parse_prefactura_summary(str(p_curr_path))
    p_prev_s = parse_prefactura_summary(str(p_prev_path))
    p_curr_d = parse_prefactura_detail(str(p_curr_path))
    p_prev_d = parse_prefactura_detail(str(p_prev_path))
    b_jd = parse_backup_jd(str(b_jd_path))

    res = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=p_prev_s,
        prefactura_curr_services=p_curr_s,
        prefactura_prev_details=p_prev_d,
        prefactura_curr_details=p_curr_d,
        backup_records=b_jd,
        month_current=datetime.date(2026, 8, 31)
    )

    required_services = [
        "SERVICIO DE DATOS",
        "SERVICIO DE VOZ",
        "SERVICIO MIXTO (VOZ - DATOS)",
        "42 UNIDADES DE RACK",
        "SERVICIO DE VIDEO",
        "SERVICIO DE INTERWAN",
        "SERVICIO DE PUERTO OPTICO",
        "FIBRA OPTICA",
        "FIBRA OPTICA TV"
    ]

    for s in required_services:
        assert s in res, f"Servicio {s} no encontrado en resultados"
        assert res[s]["status"] == "PASS", f"Servicio {s} no pasó la conciliación: {res[s]}"
        assert res[s]["diferencia_absoluta"] <= 1.00


# ---------------------------------------------------------------------------
# TEST 13: Determinism & Order Invariance on Target Comparison (Req 5.F)
# ---------------------------------------------------------------------------
def test_determinism_input_order_invariance_target_case():
    """
    Requisito 5.F:
    El mismo input debe producir exactamente el mismo resultado y clasificación
    de movimientos independientemente del orden de los registros de entrada.
    """
    target_dir = Path(__file__).resolve().parent.parent.parent / "uploaded_files" / "d710088d-b694-45ca-997e-f04a257662bb"
    if not target_dir.exists():
        target_dir = Path(__file__).resolve().parent.parent.parent / "uploaded_files" / "d710088b-b694-45ca-997e-f04a257662bb"

    p_curr_s = parse_prefactura_summary(str(target_dir / "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura agosto 2026.xlsx"))
    p_prev_s = parse_prefactura_summary(str(target_dir / "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura julio 2026.xlsx"))
    p_curr_d = parse_prefactura_detail(str(target_dir / "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura agosto 2026.xlsx"))
    p_prev_d = parse_prefactura_detail(str(target_dir / "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura julio 2026.xlsx"))
    b_jd = parse_backup_jd(str(target_dir / "BACKUP_JD_Backup JD 20260831.xlsx"))

    res_fwd = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=p_prev_s,
        prefactura_curr_services=p_curr_s,
        prefactura_prev_details=p_prev_d,
        prefactura_curr_details=p_curr_d,
        backup_records=b_jd,
        month_current=datetime.date(2026, 8, 31)
    )

    res_rev = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=list(reversed(p_prev_s)),
        prefactura_curr_services=list(reversed(p_curr_s)),
        prefactura_prev_details=list(reversed(p_prev_d)),
        prefactura_curr_details=list(reversed(p_curr_d)),
        backup_records=list(reversed(b_jd)),
        month_current=datetime.date(2026, 8, 31)
    )

    for infra in res_fwd:
        assert res_fwd[infra]["status"] == res_rev[infra]["status"]
        assert res_fwd[infra]["resultado_final"] == res_rev[infra]["resultado_final"]
        assert res_fwd[infra]["diferencia_absoluta"] == res_rev[infra]["diferencia_absoluta"]
        assert res_fwd[infra]["movements_evidence"]["total_evaluated"] == res_rev[infra]["movements_evidence"]["total_evaluated"]
        assert res_fwd[infra]["movements_evidence"]["total_contributing"] == res_rev[infra]["movements_evidence"]["total_contributing"]
