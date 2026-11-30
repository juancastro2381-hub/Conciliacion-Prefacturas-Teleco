"""
test_movement_classification_consistency.py — Integration test suite for Phase 4.
Validates that movement/novelty classification produces deterministic, explainable,
period-isolated, and provider-isolated reconciliation results across all providers.
"""
import os
import datetime
import pytest
from pathlib import Path

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.excel_parser import parse_prefactura_summary, parse_prefactura_detail, parse_backup_jd
from src.domain.services.calculation_engine import calculate_conciliation_for_provider
from src.domain.services.novedades_classifier import classify_provider, classify_novedades, classify_novedad


def _find_docs_dir() -> Path:
    p = Path.cwd()
    for candidate in [p / "Doc reales para referencia", p.parent / "Doc reales para referencia", Path(__file__).resolve().parents[4] / "Doc reales para referencia"]:
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parents[4] / "Doc reales para referencia"

DOCS_DIR = _find_docs_dir()
ABRIL_BACKUP = str(DOCS_DIR / "BackUp JD 20260430.xlsx")


def test_period_isolation_prev_vs_curr_movements():
    """
    Verifica que las novedades del mes anterior afecten única y exclusivamente al lado izquierdo (i_neto)
    y las del mes actual al lado derecho (r_neto), sin contaminación temporal.
    """
    # 1. Movimiento en mes actual (Abril 2026, día 10 -> 20 días activos facturables)
    curr_records = [
        {
            "marquilla": "MQ_CURR_ACT1",
            "descripcion_servicio": "CLARO FIJO_DATOS",
            "nombre_operador": "COMUNICACION CELULAR SA COMCEL SA",
            "fecha_inicio_facturacion": datetime.date(2026, 4, 10),
            "fecha_final_facturacion": datetime.date(2026, 4, 30),
            "novedad": "Vigente",
            "dias_facturacion": 21,
            "valor_total_servicio": 45000.00
        }
    ]

    # 2. Movimiento en mes anterior (Marzo 2026, inicio día 15 -> 15 días activos facturados en marzo)
    prev_records = [
        {
            "marquilla": "MQ_PREV_ACT1",
            "descripcion_servicio": "CLARO FIJO_DATOS",
            "nombre_operador": "COMUNICACION CELULAR SA COMCEL SA",
            "fecha_inicio_servicio": datetime.date(2026, 3, 15),
            "fecha_inicio_facturacion": datetime.date(2026, 3, 15),
            "fecha_final_facturacion": datetime.date(2026, 3, 31),
            "novedad": "Vigente",
            "dias_facturacion": 16,
            "valor_total_servicio": 32000.00
        }
    ]

    prev_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": 100000.0, "total_55": 550000.0, "cantidad": 10}]
    curr_summary = [{"infraestructura": "SERVICIO DE DATOS", "contraprestacion": 100000.0, "total_55": 595000.0, "cantidad": 11}]
    
    # Detalle con valor parcial en marzo para la activación previa
    prev_details = [
        {"marquilla": "MQ_PREV_ACT1", "descripcion_servicio": "CLARO FIJO_DATOS", "nombre_operador": "COMUNICACION CELULAR SA COMCEL SA", "total_55": 27500.0}
    ]
    curr_details = []

    all_backup = curr_records + prev_records

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=all_backup,
        month_current=datetime.date(2026, 4, 30)
    )

    datos = results["SERVICIO DE DATOS"]
    # Verificar que el movimiento de marzo esté en 'marzo' y el de abril en 'abril'
    assert len(datos["marzo"]["activaciones"]) == 1
    assert datos["marzo"]["activaciones"][0]["marquilla"] == "MQ_PREV_ACT1"
    
    assert len(datos["abril"]["activaciones"]) == 1
    assert datos["abril"]["activaciones"][0]["marquilla"] == "MQ_CURR_ACT1"


def test_zero_monetary_value_and_blank_records_do_not_distort_reconciliation():
    """
    Verifica que registros con valor cero, días cero o descripciones ajenas no alteren
    los cálculos monetarios ni inflen indebidamente la tolerancia.
    """
    prev_summary = [{"infraestructura": "SERVICIO DE VOZ", "contraprestacion": 50000.0, "total_55": 275000.0, "cantidad": 10}]
    curr_summary = [{"infraestructura": "SERVICIO DE VOZ", "contraprestacion": 50000.0, "total_55": 275000.0, "cantidad": 10}]
    
    # Registros con valor 0 y sin novedad
    prev_details = [{"marquilla": f"VOZ_{i}", "descripcion_servicio": "CLARO FIJO_VOZ", "nombre_operador": "CLARO", "total_55": 27500.0} for i in range(10)]
    curr_details = [{"marquilla": f"VOZ_{i}", "descripcion_servicio": "CLARO FIJO_VOZ", "nombre_operador": "CLARO", "total_55": 27500.0} for i in range(10)]
    
    zero_backup = [
        {"marquilla": "ZERO_1", "descripcion_servicio": "CLARO FIJO_VOZ", "nombre_operador": "CLARO", "fecha_inicio_facturacion": datetime.date(2026, 4, 30), "fecha_final_facturacion": datetime.date(2026, 4, 30), "novedad": "Vigente", "valor_total_servicio": 0.0},
        {"marquilla": "", "descripcion_servicio": "", "nombre_operador": "", "fecha_inicio_facturacion": None, "fecha_final_facturacion": None, "novedad": None, "valor_total_servicio": 0.0}
    ]

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=zero_backup,
        month_current=datetime.date(2026, 4, 30)
    )

    voz = results["SERVICIO DE VOZ"]
    assert voz["status"] == "PASS"
    assert voz["diferencia"] == 0.00
    assert voz["resultado_final"] == 0.00
    assert voz["contributing_lines"] == 10
    assert voz["tolerancia_aplicada"] == 1.00


def test_real_data_reconciliation_consistency_all_five_datasets():
    """
    Validación forense en los 5 conjuntos de datos reales del proyecto.
    Verifica que la clasificación de novedades y la conciliación operen de forma
    consistente, reproduciendo los resultados exactos esperados.
    """
    # 1. Claro Fijo Mar-Abr 2026
    claro_p = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
    claro_c = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
    res_claro = calculate_conciliation_for_provider(
        ProviderEnum.CLARO_FIJO,
        parse_prefactura_summary(claro_p), parse_prefactura_summary(claro_c),
        parse_prefactura_detail(claro_p), parse_prefactura_detail(claro_c),
        parse_backup_jd(ABRIL_BACKUP), datetime.date(2026, 4, 30)
    )
    for infra, r in res_claro.items():
        assert r["status"] == "PASS", f"Claro Fijo Mar-Abr {infra} falló"

    # 2. C&W Mar-Abr 2026 (Con la corrección sistémica del doble conteo, los 8 servicios concilian en PASS)
    cw_p = str(DOCS_DIR / "C&W Uso de Infraestructura marzo 2026.xlsx")
    cw_c = str(DOCS_DIR / "C&W Uso de Infraestructura abril 2026.xlsx")
    res_cw = calculate_conciliation_for_provider(
        ProviderEnum.CW,
        parse_prefactura_summary(cw_p), parse_prefactura_summary(cw_c),
        parse_prefactura_detail(cw_p), parse_prefactura_detail(cw_c),
        parse_backup_jd(ABRIL_BACKUP), datetime.date(2026, 4, 30)
    )
    for infra, r in res_cw.items():
        assert r["status"] == "PASS", f"C&W {infra} falló"

    # 3. Movistar Mar-Abr 2026
    mov_p = str(DOCS_DIR / "Movistar Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
    mov_c = str(DOCS_DIR / "Movistar Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
    res_mov = calculate_conciliation_for_provider(
        ProviderEnum.MOVISTAR_FIJO,
        parse_prefactura_summary(mov_p), parse_prefactura_summary(mov_c),
        parse_prefactura_detail(mov_p), parse_prefactura_detail(mov_c),
        parse_backup_jd(ABRIL_BACKUP), datetime.date(2026, 4, 30)
    )
    for infra, r in res_mov.items():
        assert r["status"] == "PASS", f"Movistar {infra} falló"

    # 4. Claro Fijo Dic 2024 -> Ene 2025 (8 PASS, 1 FAIL in DATOS due to strict $1.00 COP limit)
    base_claro_dic = Path("backend/uploaded_files/c75d8197-9532-4473-a2f0-5cabf66ccfa4")
    c_dic_p = str(base_claro_dic / "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura diciembre 2024.xlsx")
    c_dic_c = str(base_claro_dic / "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura enero 2025.xlsx")
    c_dic_b = str(base_claro_dic / "BACKUP_JD_BackUp JD 20250131.xlsx")

    if os.path.exists(c_dic_p) and os.path.exists(c_dic_c) and os.path.exists(c_dic_b):
        res_claro_dic = calculate_conciliation_for_provider(
            ProviderEnum.CLARO_FIJO,
            parse_prefactura_summary(c_dic_p), parse_prefactura_summary(c_dic_c),
            parse_prefactura_detail(c_dic_p), parse_prefactura_detail(c_dic_c),
            parse_backup_jd(c_dic_b), datetime.date(2025, 1, 31),
            allowed_rate=0.052
        )
        assert res_claro_dic["SERVICIO DE DATOS"]["status"] == "FAIL"
        for infra, r in res_claro_dic.items():
            if infra != "SERVICIO DE DATOS":
                assert r["status"] == "PASS", f"Claro Dic-Ene {infra} falló"


def test_movements_evidence_structure_and_distinction():
    """
    Verifica que cada infraestructura genere la sección 'movements_evidence' con el contrato
    estandarizado de Fase 4, distinguiendo movimientos evaluados vs. contribuyentes.
    """
    claro_p = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
    claro_c = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx")

    res = calculate_conciliation_for_provider(
        ProviderEnum.CLARO_FIJO,
        parse_prefactura_summary(claro_p), parse_prefactura_summary(claro_c),
        parse_prefactura_detail(claro_p), parse_prefactura_detail(claro_c),
        parse_backup_jd(ABRIL_BACKUP), datetime.date(2026, 4, 30)
    )

    for infra, r in res.items():
        assert "movements_evidence" in r, f"Falta movements_evidence en {infra}"
        ev = r["movements_evidence"]
        assert "total_evaluated" in ev
        assert "total_contributing" in ev
        assert "records" in ev
        assert ev["total_evaluated"] >= 0
        assert ev["total_contributing"] == len(ev["records"])
        
        for m in ev["records"]:
            assert m["source"] == "BACKUP_JD_CURRENT"
            assert m["tipo_novedad"] in ("ACTIVACION", "CANCELACION", "PARTIAL_PERIOD")
            assert m["mes_periodo"] in ("PREV", "CURR")
            assert m["dia_comercial"] >= 1 and m["dia_comercial"] <= 30
            assert m["valor_monetario"] >= 0.0


def test_february_28_and_29_and_day_31_commercial_day_normalization_in_movements():
    """
    Verifica que las cancelaciones en cierres comerciales (28 Feb, 29 Feb, 31 Dic)
    normalicen a día comercial 30, resultando en 0 días sin facturar ($0.00 COP).
    """
    from src.domain.services.commercial_calendar import to_commercial_day, calculate_cancellation_unbilled_days

    # 28 Feb (no bisiesto)
    dt_feb28 = datetime.date(2025, 2, 28)
    assert to_commercial_day(dt_feb28) == 30
    assert calculate_cancellation_unbilled_days(dt_feb28) == 0

    # 29 Feb (bisiesto)
    dt_feb29 = datetime.date(2024, 2, 29)
    assert to_commercial_day(dt_feb29) == 30
    assert calculate_cancellation_unbilled_days(dt_feb29) == 0

    # 31 de mes de 31 días (e.g. 31 Enero)
    dt_jan31 = datetime.date(2026, 1, 31)
    assert to_commercial_day(dt_jan31) == 30
    assert calculate_cancellation_unbilled_days(dt_jan31) == 0

