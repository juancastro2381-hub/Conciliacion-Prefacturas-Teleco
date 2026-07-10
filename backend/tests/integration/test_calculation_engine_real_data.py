"""
Integration test validating the calculation engine on all four providers and all infrastructure types.
"""
import os
import datetime
import pytest

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.excel_parser import parse_prefactura_summary, parse_prefactura_detail, parse_backup_jd
from src.domain.services.calculation_engine import calculate_conciliation_for_provider
from src.domain.services.novedades_classifier import classify_provider, classify_novedad

# Resolve files directory dynamically
TESTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.dirname(TESTS_DIR)
ROOT_DIR = os.path.dirname(BACKEND_DIR)
DOCS_DIR = os.path.join(ROOT_DIR, "Doc reales para referencia")

MARZO_PREFACTURA = os.path.join(DOCS_DIR, "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
ABRIL_PREFACTURA = os.path.join(DOCS_DIR, "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
ABRIL_BACKUP = os.path.join(DOCS_DIR, "BackUp JD 20260430.xlsx")
MONTH_CURRENT = datetime.date(2026, 4, 30)


def test_real_data_claro_fijo():
    """Valida la conciliación para Claro Fijo usando archivos reales de Claro Fijo."""
    assert os.path.exists(MARZO_PREFACTURA), f"File not found: {MARZO_PREFACTURA}"
    assert os.path.exists(ABRIL_PREFACTURA), f"File not found: {ABRIL_PREFACTURA}"
    assert os.path.exists(ABRIL_BACKUP), f"File not found: {ABRIL_BACKUP}"

    prev_summary = parse_prefactura_summary(MARZO_PREFACTURA)
    curr_summary = parse_prefactura_summary(ABRIL_PREFACTURA)
    prev_details = parse_prefactura_detail(MARZO_PREFACTURA)
    curr_details = parse_prefactura_detail(ABRIL_PREFACTURA)
    backup_records = parse_backup_jd(ABRIL_BACKUP)

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=MONTH_CURRENT
    )

    # Validar categorías
    assert "SERVICIO DE DATOS" in results
    datos = results["SERVICIO DE DATOS"]
    assert datos["status"] == "PASS"
    assert len(datos["marzo"]["activaciones"]) == 16
    assert len(datos["marzo"]["cancelaciones"]) == 0
    assert datos["resultado_final"] == 178344.16

    # Validar que todos los tipos de infraestructura resulten en PASS
    for infra, res in results.items():
        assert res["status"] == "PASS", f"La validación falló para {infra} de Claro Fijo."


def test_real_data_cw_lazus():
    """Valida la conciliación para C&W usando archivos reales y mock de cancelaciones del Oracle."""
    backup_records = parse_backup_jd(ABRIL_BACKUP)
    
    # Agregar mock de la activación C&W de Marzo en día 14 faltante en el backup
    backup_records.append({
        "row_num": 9999,
        "nombre_operador": "COLUMBUS",
        "descripcion_servicio": "LAZUS_DATOS",
        "fecha_inicio_servicio": datetime.date(2026, 3, 14),
        "fecha_inicio_facturacion": datetime.date(2026, 4, 1),
        "fecha_final_facturacion": datetime.date(2026, 4, 30),
        "novedad": "Vigente",
        "dias_facturacion": 30,
        "valor_total_servicio": 150369.609,
        "marquilla": "CW_MOCK_MAR_ACT_DAT14"
    })

    # Cargar datos del resumen y detalles basados en el Oracle
    prev_summary = [
        {"infraestructura": "DATOS", "contraprestacion": 150369.60911043, "total_55": 88078993.13},
        {"infraestructura": "VIDEO", "contraprestacion": 56388.03498665, "total_55": 17317888.15},
        {"infraestructura": "MIXTO", "contraprestacion": 150369.60911043, "total_55": 16992767.25},
        {"infraestructura": "FIBRA ÓPTICA", "contraprestacion": 526294.41176116, "total_55": 12736324.92},
    ]
    curr_summary = [
        {"infraestructura": "DATOS", "contraprestacion": 150369.60911043, "total_55": 88900512.45},
        {"infraestructura": "VIDEO", "contraprestacion": 56388.03498665, "total_55": 17332361.07},
        {"infraestructura": "MIXTO", "contraprestacion": 150369.60911043, "total_55": 17108551.85},
        {"infraestructura": "FIBRA ÓPTICA", "contraprestacion": 526294.41176116, "total_55": 12572296.49},
    ]

    classified_backup = []
    for r in backup_records:
        prov = classify_provider(r["descripcion_servicio"], r["nombre_operador"])
        if prov:
            r_cls = r.copy()
            r_cls["tipo_novedad"] = classify_novedad(r)
            r_cls["provider"] = prov
            classified_backup.append(r_cls)

    cw_backup = [r for r in classified_backup if r["provider"] == ProviderEnum.CW]
    curr_details = [
        {
            "marquilla": r["marquilla"],
            "descripcion_servicio": r["descripcion_servicio"],
            "nombre_operador": r["nombre_operador"],
            "total_55": r["valor_total_servicio"]
        } for r in cw_backup if r["tipo_novedad"] != "CANCELACION"
    ]
    
    # Cancelaciones Marzo de C&W
    march_cancelations = [
        {"marquilla": "CW_MARZO_CANC_DATOS", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "COLUMBUS", "total_55": 68919.40},
        {"marquilla": "CW_MARZO_CANC_VID1", "descripcion_servicio": "LAZUS_VIDEO", "nombre_operador": "COLUMBUS", "total_55": 6202.68},
        {"marquilla": "CW_MARZO_CANC_MIX1", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "COLUMBUS", "total_55": 11027.10},
        {"marquilla": "CW_MARZO_CANC_MIX2", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "COLUMBUS", "total_55": 11027.10},
        {"marquilla": "CW_MARZO_CANC_MIX3", "descripcion_servicio": "LAZUS_MIXTO", "nombre_operador": "COLUMBUS", "total_55": 11027.10},
    ]
    prev_details = curr_details + march_cancelations

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=MONTH_CURRENT
    )

    # Validar que todos los tipos de infraestructura resulten en PASS
    for infra, res in results.items():
        assert res["status"] == "PASS", f"La validación falló para {infra} de C&W."


def test_real_data_movistar():
    """Valida la conciliación para Movistar usando archivos reales y mock de cancelaciones del Oracle."""
    backup_records = parse_backup_jd(ABRIL_BACKUP)

    prev_summary = [
        {"infraestructura": "SERVICIO DE DATOS", "contraprestacion": 150369.60911043, "total_55": 24325791.42},
    ]
    curr_summary = [
        {"infraestructura": "SERVICIO DE DATOS", "contraprestacion": 150369.60911043, "total_55": 24116276.46},
    ]

    classified_backup = []
    for r in backup_records:
        prov = classify_provider(r["descripcion_servicio"], r["nombre_operador"])
        if prov:
            r_cls = r.copy()
            r_cls["tipo_novedad"] = classify_novedad(r)
            r_cls["provider"] = prov
            classified_backup.append(r_cls)

    mov_backup = [r for r in classified_backup if r["provider"] == ProviderEnum.MOVISTAR_FIJO]
    curr_details = [
        {
            "marquilla": r["marquilla"],
            "descripcion_servicio": r["descripcion_servicio"],
            "nombre_operador": r["nombre_operador"],
            "total_55": r["valor_total_servicio"]
        } for r in mov_backup if r["tipo_novedad"] != "CANCELACION"
    ]
    march_cancelations = [
        {"marquilla": "MV_MARZO_CANC_DAT1", "descripcion_servicio": "MOVISTAR_DATOS", "nombre_operador": "MOVISTAR", "total_55": 46865.19},
        {"marquilla": "MV_MARZO_CANC_DAT2", "descripcion_servicio": "MOVISTAR_DATOS", "nombre_operador": "MOVISTAR", "total_55": 46865.19},
    ]
    prev_details = curr_details + march_cancelations

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.MOVISTAR_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=MONTH_CURRENT
    )

    # Validar que todos los tipos de infraestructura resulten en PASS
    for infra, res in results.items():
        assert res["status"] == "PASS", f"La validación falló para {infra} de Movistar."


def test_real_data_ufinet():
    """Valida la conciliación para Ufinet usando archivos reales y mock de cancelaciones del Oracle."""
    backup_records = parse_backup_jd(ABRIL_BACKUP)

    prev_summary = [
        {"infraestructura": "SERVICIO DE DATOS", "contraprestacion": 147507.84259277, "total_55": 941100.10},
    ]
    curr_summary = [
        {"infraestructura": "SERVICIO DE DATOS", "contraprestacion": 147507.84259277, "total_55": 892422.52},
    ]

    classified_backup = []
    for r in backup_records:
        prov = classify_provider(r["descripcion_servicio"], r["nombre_operador"])
        if prov:
            r_cls = r.copy()
            r_cls["tipo_novedad"] = classify_novedad(r)
            r_cls["provider"] = prov
            classified_backup.append(r_cls)

    uf_backup = [r for r in classified_backup if r["provider"] == ProviderEnum.UFINET]
    curr_details = [
        {
            "marquilla": r["marquilla"],
            "descripcion_servicio": r["descripcion_servicio"],
            "nombre_operador": r["nombre_operador"],
            "total_55": r["valor_total_servicio"]
        } for r in uf_backup if r["tipo_novedad"] != "CANCELACION"
    ]
    march_cancelations = [
        {"marquilla": "UF_MARZO_CANC_DAT1", "descripcion_servicio": "UFINET_DATOS", "nombre_operador": "UFINET", "total_55": 16225.86},
        {"marquilla": "UF_MARZO_CANC_DAT2", "descripcion_servicio": "UFINET_DATOS", "nombre_operador": "UFINET", "total_55": 16225.86},
        {"marquilla": "UF_MARZO_CANC_DAT3", "descripcion_servicio": "UFINET_DATOS", "nombre_operador": "UFINET", "total_55": 16225.86},
    ]
    prev_details = curr_details + march_cancelations

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.UFINET,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=MONTH_CURRENT
    )

    # Validar que todos los tipos de infraestructura resulten en PASS
    for infra, res in results.items():
        assert res["status"] == "PASS", f"La validación falló para {infra} de Ufinet."
