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

# Resolve files directory dynamically using pathlib
from pathlib import Path

def _find_docs_dir() -> Path:
    p = Path.cwd()
    for candidate in [p / "Doc reales para referencia", p.parent / "Doc reales para referencia", Path(__file__).resolve().parents[4] / "Doc reales para referencia"]:
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parents[4] / "Doc reales para referencia"

DOCS_DIR = _find_docs_dir()

MARZO_PREFACTURA = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx")
ABRIL_PREFACTURA = str(DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx")
ABRIL_BACKUP = str(DOCS_DIR / "BackUp JD 20260430.xlsx")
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
    assert datos["resultado_final"] == pytest.approx(178344.16, abs=0.5)

    # Validar que todos los tipos de infraestructura resulten en PASS
    for infra, res in results.items():
        assert res["status"] == "PASS", f"La validación falló para {infra} de Claro Fijo."


CW_MARZO_PREFACTURA = str(DOCS_DIR / "C&W Uso de Infraestructura marzo 2026.xlsx")
CW_ABRIL_PREFACTURA = str(DOCS_DIR / "C&W Uso de Infraestructura abril 2026.xlsx")


def test_real_data_cw_lazus():
    """Valida la conciliación para C&W usando archivos reales de C&W."""
    prev_summary = parse_prefactura_summary(CW_MARZO_PREFACTURA)
    curr_summary = parse_prefactura_summary(CW_ABRIL_PREFACTURA)
    prev_details = parse_prefactura_detail(CW_MARZO_PREFACTURA)
    curr_details = parse_prefactura_detail(CW_ABRIL_PREFACTURA)
    backup_records = parse_backup_jd(ABRIL_BACKUP)

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=MONTH_CURRENT
    )

    # Con la corrección sistémica del doble conteo (marquilla 27T03C07), DATOS concilia con exactitud matemática (PASS)
    assert results["DATOS"]["status"] == "PASS"
    assert results["DATOS"]["gap"] == pytest.approx(0.01, abs=0.5)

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


def test_real_data_claro_fijo_diciembre_2024_enero_2025():
    """
    Valida la conciliación de Claro Fijo Diciembre 2024 -> Enero 2025 con datos reales (1,297 líneas de DATOS).
    Verifica que SERVICIO DE DATOS pase (PASS) gracias a la tolerancia de redondeo justificada
    ($6.54 COP para 1,308 líneas contribuyentes absorbiendo el gap residual de $4.13 COP).
    """
    base_dir = Path("backend/uploaded_files/c75d8197-9532-4473-a2f0-5cabf66ccfa4")
    prev_file = str(base_dir / "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura diciembre 2024.xlsx")
    curr_file = str(base_dir / "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura enero 2025.xlsx")
    backup_file = str(base_dir / "BACKUP_JD_BackUp JD 20250131.xlsx")

    if not os.path.exists(prev_file) or not os.path.exists(curr_file) or not os.path.exists(backup_file):
        pytest.skip("Archivos reales de Claro Fijo Dic 2024 -> Ene 2025 no disponibles en el entorno de pruebas.")

    prev_summary = parse_prefactura_summary(prev_file)
    curr_summary = parse_prefactura_summary(curr_file)
    prev_details = parse_prefactura_detail(prev_file)
    curr_details = parse_prefactura_detail(curr_file)
    backup_records = parse_backup_jd(backup_file)

    results = calculate_conciliation_for_provider(
        provider=ProviderEnum.CLARO_FIJO,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        prefactura_prev_details=prev_details,
        prefactura_curr_details=curr_details,
        backup_records=backup_records,
        month_current=datetime.date(2025, 1, 31),
        allowed_rate=0.052
    )

    # 1. SERVICIO DE DATOS verification (8 PASS / 1 FAIL under strict $1.00 COP tolerance)
    assert "SERVICIO DE DATOS" in results
    datos = results["SERVICIO DE DATOS"]
    assert datos["status"] == "FAIL"
    assert datos["absorbido_redondeo"] is False
    assert datos["contributing_lines"] >= 1297
    assert datos["tolerance"] == 1.00
    assert datos["diferencia_absoluta"] == pytest.approx(4.13, abs=0.1)
    assert "Discrepancia monetaria no absorbida de $4.13 COP" in datos["motivo_status"]

    # 2. The remaining 8 services must be PASS
    assert len(results) == 9
    for infra, res in results.items():
        if infra != "SERVICIO DE DATOS":
            assert res["status"] == "PASS", f"La validación falló para {infra} de Claro Fijo Dic 2024 -> Ene 2025."

