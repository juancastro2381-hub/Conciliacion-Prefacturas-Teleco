"""Unit tests for Phase B document validation and XLSX parser security hardening."""
from __future__ import annotations

import datetime
import io
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook

from src.domain.services.document_validation import (
    DocumentValidationError,
    DocumentValidationService,
)
from src.domain.services.excel_parser import (
    get_shared_strings,
    get_sheet_names,
    get_sheet_rows,
    validate_xlsx_zip_safety,
)

DOCS_DIR = Path(__file__).resolve().parents[4] / "Doc reales para referencia"


def _write_minimal_xlsx(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return path


def test_real_provider_workbooks_and_backups_pass_validation():
    samples = [
        ("CLARO_FIJO", "PREFACTURA_PREV", "Claro Fijo - C&W Uso de Infraestructura marzo 2026.xlsx"),
        ("CLARO_FIJO", "PREFACTURA_CURR", "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx"),
        ("CW", "PREFACTURA_PREV", "C&W Uso de Infraestructura marzo 2026.xlsx"),
        ("CW", "PREFACTURA_CURR", "C&W Uso de Infraestructura abril 2026.xlsx"),
        ("MOVISTAR_FIJO", "PREFACTURA_PREV", "Movistar Fijo - C&W Uso de Infraestructura marzo 2026.xlsx"),
        ("MOVISTAR_FIJO", "PREFACTURA_CURR", "Movistar Fijo - C&W Uso de Infraestructura abril 2026.xlsx"),
        ("UFINET", "PREFACTURA_PREV", "UFINET - C&W Uso de Infraestructura marzo 2026.xlsx"),
        ("UFINET", "PREFACTURA_CURR", "UFINET - C&W Uso de Infraestructura abril 2026.xlsx"),
        ("CLARO_FIJO", "BACKUP_JD", "BackUp JD 20260430.xlsx"),
    ]
    for provider, file_type, fname in samples:
        fpath = DOCS_DIR / fname
        if not fpath.exists():
            pytest.skip(f"Reference file missing: {fpath}")
        res = DocumentValidationService.validate_upload(
            file_path=str(fpath),
            file_type=file_type,
            expected_provider=provider,
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
        assert res["role"] == ("BACKUP_JD" if file_type == "BACKUP_JD" else "PREFACTURA")


def test_rejects_provider_mismatch_including_ceded_contract_claro_vs_cw():
    claro_abril = DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx"
    cw_abril = DOCS_DIR / "C&W Uso de Infraestructura abril 2026.xlsx"
    if not claro_abril.exists() or not cw_abril.exists():
        pytest.skip("Reference workbooks not found")

    # Claro PRST says "... cedido a Columbus", must NOT pass as CW
    with pytest.raises(DocumentValidationError) as exc_cw:
        DocumentValidationService.validate_upload(
            file_path=str(claro_abril),
            file_type="PREFACTURA_CURR",
            expected_provider="CW",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc_cw.value.error_code == "PROVIDER_MISMATCH"
    assert exc_cw.value.details["detected_provider"] == "CLARO_FIJO"

    with pytest.raises(DocumentValidationError) as exc_claro:
        DocumentValidationService.validate_upload(
            file_path=str(cw_abril),
            file_type="PREFACTURA_CURR",
            expected_provider="CLARO_FIJO",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc_claro.value.error_code == "PROVIDER_MISMATCH"
    assert exc_claro.value.details["detected_provider"] == "CW"


def test_rejects_period_mismatch_on_prefactura_and_backup():
    claro_abril = DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx"
    backup_marzo = DOCS_DIR / "BackUp JD 20260331.xlsx"
    if not claro_abril.exists() or not backup_marzo.exists():
        pytest.skip("Reference workbooks not found")

    with pytest.raises(DocumentValidationError) as exc_prev:
        DocumentValidationService.validate_upload(
            file_path=str(claro_abril),
            file_type="PREFACTURA_PREV",
            expected_provider="CLARO_FIJO",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc_prev.value.error_code == "PERIOD_MISMATCH"

    with pytest.raises(DocumentValidationError) as exc_bak:
        DocumentValidationService.validate_upload(
            file_path=str(backup_marzo),
            file_type="BACKUP_JD",
            expected_provider="CLARO_FIJO",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc_bak.value.error_code == "PERIOD_MISMATCH"


def test_rejects_wrong_role_and_unrelated_workbooks():
    claro_abril = DOCS_DIR / "Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx"
    backup_abril = DOCS_DIR / "BackUp JD 20260430.xlsx"
    result_wb = DOCS_DIR / "Resultado Cpmparacion Prefacturas Abril.xlsx"
    if not (claro_abril.exists() and backup_abril.exists() and result_wb.exists()):
        pytest.skip("Reference workbooks not found")

    with pytest.raises(DocumentValidationError) as exc1:
        DocumentValidationService.validate_upload(
            file_path=str(backup_abril),
            file_type="PREFACTURA_CURR",
            expected_provider="CLARO_FIJO",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc1.value.error_code == "WRONG_FILE_ROLE"

    with pytest.raises(DocumentValidationError) as exc2:
        DocumentValidationService.validate_upload(
            file_path=str(claro_abril),
            file_type="BACKUP_JD",
            expected_provider="CLARO_FIJO",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc2.value.error_code == "WRONG_FILE_ROLE"

    with pytest.raises(DocumentValidationError) as exc3:
        DocumentValidationService.validate_upload(
            file_path=str(result_wb),
            file_type="PREFACTURA_CURR",
            expected_provider="CLARO_FIJO",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc3.value.error_code == "INVALID_PREFACTURA_STRUCTURE"


def test_parser_resolves_rels_targets_and_inlinestr_and_blocks_xxe_zipbomb(tmp_path: Path):
    # 1. Non-sequential r:id target + inlineStr parsing
    xlsx_rels = _write_minimal_xlsx(
        tmp_path / "rels_inlinestr.xlsx",
        {
            "[Content_Types].xml": b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
            "xl/workbook.xml": (
                b'<?xml version="1.0"?>'
                b'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                b'<sheets><sheet name="RESUMEN" sheetId="1" r:id="rId9"/></sheets></workbook>'
            ),
            "xl/_rels/workbook.xml.rels": (
                b'<?xml version="1.0"?>'
                b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                b'<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                b'Target="worksheets/custom_sheet_99.xml"/>'
                b'</Relationships>'
            ),
            "xl/worksheets/custom_sheet_99.xml": (
                b'<?xml version="1.0"?>'
                b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                b'<sheetData><row r="1">'
                b'<c r="A1" t="inlineStr"><is><t>Fecha Corte:</t></is></c>'
                b'<c r="B1" t="inlineStr"><is><r><t>2026-</t></r><r><t>04-30</t></r></is></c>'
                b'</row></sheetData></worksheet>'
            ),
        },
    )
    with zipfile.ZipFile(xlsx_rels, "r") as zf:
        validate_xlsx_zip_safety(zf)
        sheets = get_sheet_names(zf)
        assert sheets[0]["target"] == "xl/worksheets/custom_sheet_99.xml"
        rows = get_sheet_rows(zf, 1, get_shared_strings(zf))
        assert rows[1]["A"] == "Fecha Corte:"
        assert rows[1]["B"] == "2026-04-30"

    # 2. Reject DOCTYPE/ENTITY in workbook XML
    xxe_xlsx = _write_minimal_xlsx(
        tmp_path / "xxe.xlsx",
        {
            "[Content_Types].xml": b'<?xml version="1.0"?><Types/>',
            "xl/workbook.xml": b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe "boom">]><workbook/>',
        },
    )
    with pytest.raises(DocumentValidationError) as exc_xxe:
        DocumentValidationService.validate_upload(
            file_path=str(xxe_xlsx),
            file_type="BACKUP_JD",
            expected_provider="CLARO_FIJO",
            month_previous=datetime.date(2026, 3, 1),
            month_current=datetime.date(2026, 4, 1),
        )
    assert exc_xxe.value.error_code == "UNSAFE_XLSX_CONTAINER"

    # 3. Reject uncompressed ZIP size exceeding threshold (ZIP bomb simulation)
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    for r in range(1, 300):
        ws.cell(row=r, column=1, value="A" * 200)
    bomb_path = tmp_path / "bomb.xlsx"
    wb.save(bomb_path)

    with pytest.raises(DocumentValidationError) as exc_bomb:
        DocumentValidationService.validate_xlsx_container(
            file_path=str(bomb_path),
            max_uncompressed_bytes=1024,
        )
    assert exc_bomb.value.error_code == "UNSAFE_XLSX_CONTAINER"

    # 4. Reject path traversal member inside ZIP
    trav_xlsx = _write_minimal_xlsx(
        tmp_path / "trav.xlsx",
        {
            "[Content_Types].xml": b"<Types/>",
            "xl/workbook.xml": b"<workbook/>",
            "../../evil.txt": b"pwn",
        },
    )
    with pytest.raises(DocumentValidationError) as exc_trav:
        DocumentValidationService.validate_xlsx_container(file_path=str(trav_xlsx))
    assert exc_trav.value.error_code == "UNSAFE_XLSX_CONTAINER"
