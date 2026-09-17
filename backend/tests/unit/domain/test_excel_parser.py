"""
Unit tests for the Excel Ingestion & Parser layer (excel_parser.py).
Validates robust header normalization, physical column priority, official table boundary
enforcement, and parsing across real files.
"""
import os
import pytest
from pathlib import Path

from src.domain.services.excel_parser import (
    col_letter_to_index,
    normalize_name,
    normalize_header,
    map_columns_by_headers,
    parse_prefactura_summary,
    parse_prefactura_detail,
    parse_backup_jd
)

# Base directories
BASE_DIR = Path(__file__).resolve().parents[4]
DOCS_DIR = BASE_DIR / "Doc reales para referencia"
UPLOADED_FILES_DIR = BASE_DIR / "backend" / "uploaded_files"


def test_col_letter_to_index():
    assert col_letter_to_index("A") == 1
    assert col_letter_to_index("B") == 2
    assert col_letter_to_index("C") == 3
    assert col_letter_to_index("F") == 6
    assert col_letter_to_index("H") == 8
    assert col_letter_to_index("M") == 13
    assert col_letter_to_index("P") == 16
    assert col_letter_to_index("S") == 19
    assert col_letter_to_index("Z") == 26
    assert col_letter_to_index("AA") == 27
    assert col_letter_to_index("AP") == 42
    assert col_letter_to_index("") == 0


def test_normalize_header_superscripts_and_symbols():
    # Superscripts
    assert normalize_header("Cantidad¹") == "CANTIDAD"
    assert normalize_header("Cantidad²") == "CANTIDAD"
    assert normalize_header("Cantidad³") == "CANTIDAD"
    assert normalize_header("Cantidad*") == "CANTIDAD"
    assert normalize_header("Cantidad†") == "CANTIDAD"
    assert normalize_header("Cantidad#") == "CANTIDAD"
    
    # Accents and punctuation
    assert normalize_header("Contraprestación") == "CONTRAPRESTACION"
    assert normalize_header("Contraprestación COP$") == "CONTRAPRESTACION COP"
    assert normalize_header("Total COP al 55% $") == "TOTAL COP AL 55"
    assert normalize_header("Descripción Novedades Tecn.") == "DESCRIPCION NOVEDADES TECN"
    assert normalize_header("Días facturación") == "DIAS FACTURACION"
    assert normalize_header("  Infraestructura\n ") == "INFRAESTRUCTURA"
    assert normalize_header("Valor Total Servicio") == "VALOR TOTAL SERVICIO"


def test_map_columns_by_headers_physical_priority_with_ambiguity():
    """
    Test the critical scenario where Column F contains 'Cantidad¹' (official table)
    and Column S contains 'CANTIDAD' (analyst notes column).
    The parser MUST deterministically map 'cantidad' to column 'F'.
    """
    header_row = {
        "B": "",
        "C": "Infraestructura",
        "D": "",
        "E": "",
        "F": "Cantidad¹",
        "G": "",
        "H": "Contraprestación",
        "I": "Total COP$",
        "M": "Total COP al 55% $",
        "P": "Total COP al 45% $",
        "S": "CANTIDAD",
        "T": "DIAS",
        "AB": "3325918.20"
    }
    
    summary_rules = {
        "infraestructura": ["infraestructura", "concepto", "descripcion"],
        "cantidad": ["cantidad", "cant", "unidades", "servicios"],
        "contraprestacion": ["contraprestacion", "contraprestación", "tarifa"],
        "total_55": ["total cop al 55", "total 55", "55"]
    }
    
    mapping = map_columns_by_headers(header_row, summary_rules, max_col_letter="P")
    
    assert mapping["infraestructura"] == "C"
    assert mapping["cantidad"] == "F", f"Expected column F for cantidad, but got {mapping.get('cantidad')}"
    assert mapping["contraprestacion"] == "H"
    assert mapping["total_55"] == "M"


def test_parse_claro_fijo_diciembre_2024_real_file():
    """
    Validates parsing of the exact file from comparison c75d8197:
    'Claro Fijo - C&W Uso de Infraestructura diciembre 2024.xlsx'.
    Must correctly parse all 9 service categories and their true quantities (e.g. 1297, 50, 129, 98, 4, 7).
    """
    target_file = UPLOADED_FILES_DIR / "c75d8197-9532-4473-a2f0-5cabf66ccfa4" / "PREFACTURA_PREV_Claro Fijo - C&W Uso de Infraestructura diciembre 2024.xlsx"
    if not target_file.exists():
        pytest.skip(f"File not found: {target_file}")
        
    services = parse_prefactura_summary(str(target_file))
    services_map = {s["infraestructura"]: s for s in services}
    
    assert len(services) == 9
    
    # 1. SERVICIO DE DATOS
    assert "SERVICIO DE DATOS" in services_map
    datos = services_map["SERVICIO DE DATOS"]
    assert datos["cantidad"] == 1297, f"Expected 1297, got {datos['cantidad']}"
    assert round(datos["contraprestacion"], 2) == 117310.73
    assert round(datos["total_55"], 2) == 83728771.89
    
    # 2. SERVICIO DE VOZ
    assert "SERVICIO DE VOZ" in services_map
    voz = services_map["SERVICIO DE VOZ"]
    assert voz["cantidad"] == 50, f"Expected 50, got {voz['cantidad']}"
    assert round(voz["contraprestacion"], 2) == 43991.02
    assert round(voz["total_55"], 2) == 1209753.00
    
    # 3. SERVICIO MIXTO (VOZ - DATOS)
    assert "SERVICIO MIXTO (VOZ - DATOS)" in services_map
    mixto = services_map["SERVICIO MIXTO (VOZ - DATOS)"]
    assert mixto["cantidad"] == 129, f"Expected 129, got {mixto['cantidad']}"
    assert round(mixto["contraprestacion"], 2) == 117310.73
    assert round(mixto["total_55"], 2) == 8323196.10
    
    # 4. SERVICIO DE VIDEO
    assert "SERVICIO DE VIDEO" in services_map
    video = services_map["SERVICIO DE VIDEO"]
    assert video["cantidad"] == 98, f"Expected 98, got {video['cantidad']}"
    assert round(video["contraprestacion"], 2) == 43991.02
    assert round(video["total_55"], 2) == 2371115.88
    
    # 5. SERVICIO DE INTERWAN
    assert "SERVICIO DE INTERWAN" in services_map
    interwan = services_map["SERVICIO DE INTERWAN"]
    assert interwan["cantidad"] == 4, f"Expected 4, got {interwan['cantidad']}"
    assert round(interwan["contraprestacion"], 2) == 43991.02
    assert round(interwan["total_55"], 2) == 96780.24
    
    # 6. SERVICIO DE PUERTO OPTICO
    assert "SERVICIO DE PUERTO OPTICO" in services_map
    puerto = services_map["SERVICIO DE PUERTO OPTICO"]
    assert puerto["cantidad"] == 7, f"Expected 7, got {puerto['cantidad']}"
    assert round(puerto["contraprestacion"], 2) == 410586.92
    assert round(puerto["total_55"], 2) == 1580759.60
    
    # 7. 42 UNIDADES DE RACK
    assert "42 UNIDADES DE RACK" in services_map
    rack = services_map["42 UNIDADES DE RACK"]
    assert rack["cantidad"] == 3
    assert round(rack["total_55"], 2) == 9678122.73
    
    # 8. FIBRA OPTICA
    assert "FIBRA OPTICA" in services_map
    fibra = services_map["FIBRA OPTICA"]
    assert fibra["cantidad"] == 14
    assert round(fibra["total_55"], 2) == 3033552.95
    
    # 9. FIBRA OPTICA TV
    assert "FIBRA OPTICA TV" in services_map
    fibra_tv = services_map["FIBRA OPTICA TV"]
    assert fibra_tv["cantidad"] == 5
    assert round(fibra_tv["total_55"], 2) == 1129114.00


def test_parse_claro_fijo_enero_2025_real_file():
    """Validates parsing of Claro Fijo Enero 2025."""
    target_file = UPLOADED_FILES_DIR / "c75d8197-9532-4473-a2f0-5cabf66ccfa4" / "PREFACTURA_CURR_Claro Fijo - C&W Uso de Infraestructura enero 2025.xlsx"
    if not target_file.exists():
        pytest.skip(f"File not found: {target_file}")
        
    services = parse_prefactura_summary(str(target_file))
    services_map = {s["infraestructura"]: s for s in services}
    
    assert len(services) == 9
    assert services_map["SERVICIO DE DATOS"]["cantidad"] == 1297
    assert services_map["SERVICIO DE VOZ"]["cantidad"] == 50
    assert services_map["SERVICIO MIXTO (VOZ - DATOS)"]["cantidad"] == 129
    assert services_map["SERVICIO DE VIDEO"]["cantidad"] == 98
    assert services_map["SERVICIO DE INTERWAN"]["cantidad"] == 4
    assert services_map["SERVICIO DE PUERTO OPTICO"]["cantidad"] == 7
    assert services_map["42 UNIDADES DE RACK"]["cantidad"] == 3
    assert services_map["FIBRA OPTICA"]["cantidad"] == 14
    assert services_map["FIBRA OPTICA TV"]["cantidad"] == 5


def test_parse_cw_diciembre_2025_and_enero_2026():
    """Validates parsing of C&W Diciembre 2025 and Enero 2026."""
    target_dir = UPLOADED_FILES_DIR / "f952af5e-1f35-49e5-aaba-79945e1dfc29"
    prev_file = target_dir / "PREFACTURA_PREV_C&W Uso de Infraestructura diciembre 2025.xlsx"
    curr_file = target_dir / "PREFACTURA_CURR_C&W Uso de Infraestructura enero 2026.xlsx"
    
    if not prev_file.exists() or not curr_file.exists():
        pytest.skip(f"Files not found in {target_dir}")
        
    prev_services = parse_prefactura_summary(str(prev_file))
    curr_services = parse_prefactura_summary(str(curr_file))
    
    assert len(prev_services) == 8
    assert len(curr_services) == 8
    
    prev_map = {s["infraestructura"]: s for s in prev_services}
    curr_map = {s["infraestructura"]: s for s in curr_services}
    
    assert prev_map["DATOS"]["cantidad"] == 1002
    assert curr_map["DATOS"]["cantidad"] == 1020
    assert prev_map["VIDEO"]["cantidad"] == 476
    assert curr_map["VIDEO"]["cantidad"] == 508
    assert prev_map["VOZ"]["cantidad"] == 14
    assert curr_map["VOZ"]["cantidad"] == 14
    assert prev_map["MIXTO"]["cantidad"] == 204
    assert curr_map["MIXTO"]["cantidad"] == 208


def test_parse_movistar_diciembre_2025_and_enero_2026():
    """Validates parsing of Movistar Diciembre 2025 and Enero 2026."""
    target_dir = UPLOADED_FILES_DIR / "0099f7d9-1bf5-43ee-90bb-1d581357c9e6"
    prev_file = target_dir / "PREFACTURA_PREV_Movistar Fijo - C&W Uso de Infraestructura diciembre 2025.xlsx"
    curr_file = target_dir / "PREFACTURA_CURR_Movistar Fijo - C&W Uso de Infraestructura enero 2026.xlsx"
    
    if not prev_file.exists() or not curr_file.exists():
        pytest.skip(f"Files not found in {target_dir}")
        
    prev_services = parse_prefactura_summary(str(prev_file))
    curr_services = parse_prefactura_summary(str(curr_file))
    
    assert len(prev_services) == 8
    assert len(curr_services) == 8
    
    prev_map = {s["infraestructura"]: s for s in prev_services}
    curr_map = {s["infraestructura"]: s for s in curr_services}
    
    assert prev_map["SERVICIO DE DATOS"]["cantidad"] == 294
    assert curr_map["SERVICIO DE DATOS"]["cantidad"] == 295
    assert prev_map["SERVICIO DE VIDEO"]["cantidad"] == 163
    assert curr_map["SERVICIO DE VIDEO"]["cantidad"] == 169
    assert prev_map["SERVICIO MIXTO (VOZ - DATOS)"]["cantidad"] == 59
    assert curr_map["SERVICIO MIXTO (VOZ - DATOS)"]["cantidad"] == 59
