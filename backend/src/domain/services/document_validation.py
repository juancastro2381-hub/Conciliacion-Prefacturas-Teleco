"""
DocumentValidationService — Validación estructural, identidad de proveedor y periodo de libros XLSX.
"""
from __future__ import annotations

import datetime
import os
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from typing import Any, Optional

from src.domain.services.excel_parser import (
    DEFAULT_MAX_XLSX_UNCOMPRESSED_BYTES,
    excel_date_to_date,
    get_shared_strings,
    get_sheet_names,
    get_sheet_rows,
    map_columns_by_headers,
    normalize_header,
    normalize_name,
    validate_xlsx_zip_safety,
)

ZIP_LOCAL_FILE_MAGIC = b"PK\x03\x04"

_PROVIDER_LABELS = {
    "CLARO_FIJO": "Claro Fijo",
    "CW": "C&W",
    "MOVISTAR_FIJO": "Movistar Fijo",
    "UFINET": "Ufinet",
}


class DocumentValidationError(ValueError):
    """Error estructurado de validación documental para archivos XLSX cargados."""

    def __init__(
        self,
        error_code: str,
        message: str,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        self.error_code = error_code
        self.message = message
        self.details = details or {}
        super().__init__(message)


def _normalize_month_start(value: datetime.date | datetime.datetime | str) -> datetime.date:
    if isinstance(value, datetime.datetime):
        return datetime.date(value.year, value.month, 1)
    if isinstance(value, datetime.date):
        return datetime.date(value.year, value.month, 1)
    parsed = datetime.date.fromisoformat(str(value).strip()[:10])
    return datetime.date(parsed.year, parsed.month, 1)


def _format_ym(dt: datetime.date) -> str:
    return f"{dt.year:04d}-{dt.month:02d}"


def _detect_provider_from_texts(*texts: str) -> Optional[str]:
    """
    Identifica el proveedor canónico a partir de hoja resumen, celda PRST y Nombre Operador.
    Evalúa Claro Fijo, Movistar Fijo y Ufinet ANTES de C&W porque sus contratos cedidos
    incluyen 'contrato cedido a Columbus' en la celda PRST.
    """
    combined = " | ".join(normalize_name(t) for t in texts if t)
    if not combined:
        return None

    if any(
        kw in combined
        for kw in ("COMUNICACION CELULAR", "COMCEL", "CLARO FIJO", "SERVICIO DE DATOS_CL")
    ):
        return "CLARO_FIJO"
    if any(
        kw in combined
        for kw in ("COLOMBIA TELECOMUNICACIONES", "TELEFONICA FIJO", "TELEFONICA", "MOVISTAR")
    ):
        return "MOVISTAR_FIJO"
    if "UFINET" in combined:
        return "UFINET"
    if any(kw in combined for kw in ("C&W", "COLUMBUS NETWORKS", "LIBERTY NETWORKS")):
        return "CW"
    return None


def _is_backup_sheet_header(header_row: dict[str, str]) -> bool:
    normalized_vals = {normalize_header(v) for v in header_row.values() if v}
    has_marquilla = any("MARQUILLA" in val for val in normalized_vals)
    has_backup_marker = any(
        any(marker in val for marker in ("OMITIR FACTURACION", "FECHA FINAL FACTURACION", "FECHA INICIO FACTURACION"))
        for val in normalized_vals
    )
    return has_marquilla and has_backup_marker


def _extract_fecha_corte(rows: dict[int, dict[str, str]]) -> tuple[bool, Optional[datetime.date]]:
    """Busca la etiqueta 'Fecha Corte:' en las primeras filas del resumen y extrae su fecha."""
    for r_num in sorted(rows.keys()):
        if r_num > 20:
            break
        row_data = rows[r_num]
        sorted_cols = sorted(row_data.keys())
        for idx, col in enumerate(sorted_cols):
            val_norm = normalize_header(row_data.get(col, ""))
            if "FECHA CORTE" in val_norm:
                for next_col in sorted_cols[idx + 1:]:
                    candidate = (row_data.get(next_col) or "").strip()
                    if candidate:
                        return True, excel_date_to_date(candidate)
                return True, None
    return False, None


def _extract_prst_value(rows: dict[int, dict[str, str]]) -> str:
    """Extrae el valor de PRST en la hoja resumen (filas 1..20)."""
    for r_num in sorted(rows.keys()):
        if r_num > 20:
            break
        row_data = rows[r_num]
        sorted_cols = sorted(row_data.keys())
        for idx, col in enumerate(sorted_cols):
            val_norm = normalize_header(row_data.get(col, ""))
            if val_norm == "PRST":
                for next_col in sorted_cols[idx + 1:]:
                    candidate = (row_data.get(next_col) or "").strip()
                    if candidate:
                        return candidate
    return ""


class DocumentValidationService:
    """Valida estructura OOXML, seguridad ZIP/XML, rol, proveedor y periodo de archivos XLSX."""

    @staticmethod
    def validate_xlsx_container(
        file_path: str,
        max_upload_bytes: Optional[int] = None,
        max_uncompressed_bytes: Optional[int] = None,
    ) -> None:
        """Verifica existencia, tamaño, firma ZIP, partes OOXML mínimas y seguridad ZIP/XML."""
        if not file_path or not os.path.exists(file_path):
            raise DocumentValidationError(
                "FILE_NOT_FOUND",
                "El archivo cargado no se encontró en almacenamiento temporal.",
            )

        actual_size = os.path.getsize(file_path)
        if actual_size <= 0:
            raise DocumentValidationError(
                "EMPTY_FILE",
                "El archivo XLSX está vacío (0 bytes).",
            )

        if max_upload_bytes is not None and actual_size > max_upload_bytes:
            raise DocumentValidationError(
                "FILE_TOO_LARGE",
                f"El archivo excede el tamaño máximo permitido ({max_upload_bytes // (1024 * 1024)} MB).",
                details={"file_size": actual_size, "max_bytes": max_upload_bytes},
            )

        with open(file_path, "rb") as fh:
            magic = fh.read(4)
        if magic != ZIP_LOCAL_FILE_MAGIC:
            raise DocumentValidationError(
                "INVALID_XLSX_MAGIC",
                "El contenido del archivo no corresponde a un paquete Excel (.xlsx) válido.",
            )

        try:
            with zipfile.ZipFile(file_path, "r") as xlsx:
                try:
                    validate_xlsx_zip_safety(
                        xlsx,
                        max_uncompressed_bytes=max_uncompressed_bytes or DEFAULT_MAX_XLSX_UNCOMPRESSED_BYTES,
                    )
                except ValueError as sec_exc:
                    raise DocumentValidationError(
                        "UNSAFE_XLSX_CONTAINER",
                        f"El archivo XLSX incumple las políticas de seguridad estructural: {sec_exc}",
                    ) from sec_exc

                names = set(xlsx.namelist())
                if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                    raise DocumentValidationError(
                        "INVALID_XLSX_STRUCTURE",
                        "El archivo no contiene la estructura mínima OOXML de un libro Excel (.xlsx).",
                    )
        except zipfile.BadZipFile as exc:
            raise DocumentValidationError(
                "INVALID_XLSX_STRUCTURE",
                "El archivo está corrupto o no es un libro Excel (.xlsx) válido.",
            ) from exc

    @classmethod
    def validate_upload(
        cls,
        file_path: str,
        file_type: str,
        expected_provider: str,
        month_previous: datetime.date | datetime.datetime | str,
        month_current: datetime.date | datetime.datetime | str,
        max_upload_bytes: Optional[int] = None,
        max_uncompressed_bytes: Optional[int] = None,
    ) -> dict[str, Any]:
        """
        Ejecuta validación completa para PREFACTURA_PREV, PREFACTURA_CURR o BACKUP_JD.
        Retorna metadatos diagnosticados del documento cuando es válido.
        """
        cls.validate_xlsx_container(
            file_path=file_path,
            max_upload_bytes=max_upload_bytes,
            max_uncompressed_bytes=max_uncompressed_bytes,
        )

        prev_month = _normalize_month_start(month_previous)
        curr_month = _normalize_month_start(month_current)

        try:
            with zipfile.ZipFile(file_path, "r") as xlsx:
                try:
                    ss = get_shared_strings(xlsx)
                    sheets = get_sheet_names(xlsx)
                except ValueError as sec_exc:
                    raise DocumentValidationError(
                        "UNSAFE_XLSX_CONTAINER",
                        f"El XML del archivo XLSX fue rechazado por seguridad: {sec_exc}",
                    ) from sec_exc
                except ET.ParseError as parse_exc:
                    raise DocumentValidationError(
                        "INVALID_XLSX_STRUCTURE",
                        "El XML interno del libro Excel está malformado.",
                    ) from parse_exc

                if not sheets:
                    raise DocumentValidationError(
                        "INVALID_XLSX_STRUCTURE",
                        "El libro Excel no contiene hojas de cálculo.",
                    )

                if file_type in ("PREFACTURA_PREV", "PREFACTURA_CURR"):
                    expected_month = prev_month if file_type == "PREFACTURA_PREV" else curr_month
                    return cls._validate_prefactura(
                        xlsx=xlsx,
                        ss=ss,
                        sheets=sheets,
                        file_type=file_type,
                        expected_provider=expected_provider,
                        expected_month=expected_month,
                    )

                if file_type == "BACKUP_JD":
                    return cls._validate_backup_jd(
                        xlsx=xlsx,
                        ss=ss,
                        sheets=sheets,
                        expected_month=curr_month,
                    )

                raise DocumentValidationError(
                    "UNSUPPORTED_FILE_TYPE",
                    f"Tipo de archivo no soportado: {file_type}",
                )
        except zipfile.BadZipFile as exc:
            raise DocumentValidationError(
                "INVALID_XLSX_STRUCTURE",
                "El archivo está corrupto o no es un libro Excel (.xlsx) válido.",
            ) from exc

    @staticmethod
    def _find_backup_sheet(
        xlsx: zipfile.ZipFile,
        ss: list[str],
        sheets: list[dict[str, Any]],
    ) -> Optional[tuple[int, dict[str, Any], dict[int, dict[str, str]]]]:
        ordered_candidates = []
        for idx, s in enumerate(sheets, start=1):
            upper_name = s["name"].upper()
            priority = 0 if "SHEET1" in upper_name else (1 if "HOJA1" in upper_name else 2)
            ordered_candidates.append((priority, idx, s))
        ordered_candidates.sort(key=lambda item: (item[0], item[1]))

        for _, idx, s in ordered_candidates:
            rows = get_sheet_rows(xlsx, idx, ss, max_row=2, sheet_target=s.get("target"))
            if _is_backup_sheet_header(rows.get(1, {})):
                return idx, s, rows
        return None

    @classmethod
    def _validate_prefactura(
        cls,
        xlsx: zipfile.ZipFile,
        ss: list[str],
        sheets: list[dict[str, Any]],
        file_type: str,
        expected_provider: str,
        expected_month: datetime.date,
    ) -> dict[str, Any]:
        # Rechazar si realmente se subió un BackUp JD al espacio de prefactura
        backup_match = cls._find_backup_sheet(xlsx, ss, sheets)
        if backup_match is not None:
            raise DocumentValidationError(
                "WRONG_FILE_ROLE",
                f"El archivo corresponde a un BackUp JD y no a {file_type}. Cárguelo en el espacio de Backup JD Novedades.",
                details={"file_type": file_type, "detected_role": "BACKUP_JD"},
            )

        summary_entry: Optional[tuple[int, dict[str, Any]]] = None
        detail_entry: Optional[tuple[int, dict[str, Any]]] = None
        for idx, s in enumerate(sheets, start=1):
            if "DETALLE" in s["name"].upper():
                if detail_entry is None:
                    detail_entry = (idx, s)
            elif summary_entry is None:
                summary_entry = (idx, s)

        if summary_entry is None or detail_entry is None:
            raise DocumentValidationError(
                "INVALID_PREFACTURA_STRUCTURE",
                "La prefactura debe contener una hoja resumen del operador y una hoja 'Detalle'.",
                details={"sheets": [s["name"] for s in sheets]},
            )

        summary_idx, summary_sheet = summary_entry
        detail_idx, detail_sheet = detail_entry

        try:
            summary_rows = get_sheet_rows(
                xlsx,
                summary_idx,
                ss,
                max_row=25,
                sheet_target=summary_sheet.get("target"),
            )
            detail_rows = get_sheet_rows(
                xlsx,
                detail_idx,
                ss,
                max_row=5,
                sheet_target=detail_sheet.get("target"),
            )
        except ValueError as sec_exc:
            raise DocumentValidationError(
                "UNSAFE_XLSX_CONTAINER",
                f"El XML del archivo XLSX fue rechazado por seguridad: {sec_exc}",
            ) from sec_exc
        except ET.ParseError as parse_exc:
            raise DocumentValidationError(
                "INVALID_XLSX_STRUCTURE",
                "El XML interno de las hojas del libro está malformado.",
            ) from parse_exc

        has_corte_label, fecha_corte = _extract_fecha_corte(summary_rows)
        prst_text = _extract_prst_value(summary_rows)
        detail_header = detail_rows.get(1, {})
        has_detail_marker = any(
            any(tok in normalize_header(val) for tok in ("MARQUILLA", "DESCRIPCION SERVICIO", "NOMBRE OPERADOR"))
            for val in detail_header.values()
        )
        if not has_corte_label and not prst_text and not has_detail_marker:
            raise DocumentValidationError(
                "INVALID_PREFACTURA_STRUCTURE",
                "El libro cargado no coincide con el formato estándar de prefactura de infraestructura.",
            )

        detail_operator = ""
        detail_rules = {"nombre_operador": ["nombre operador", "operador"]}
        detail_map = map_columns_by_headers(detail_header, detail_rules)
        op_col = detail_map.get("nombre_operador", "A")
        for r_num in sorted(detail_rows.keys()):
            if r_num == 1:
                continue
            cand = (detail_rows[r_num].get(op_col) or "").strip()
            if cand:
                detail_operator = cand
                break

        detected_provider = _detect_provider_from_texts(
            summary_sheet["name"],
            prst_text,
            detail_operator,
        )
        if detected_provider and detected_provider != expected_provider:
            expected_label = _PROVIDER_LABELS.get(expected_provider, expected_provider)
            detected_label = _PROVIDER_LABELS.get(detected_provider, detected_provider)
            raise DocumentValidationError(
                "PROVIDER_MISMATCH",
                f"El archivo corresponde al proveedor '{detected_label}', pero la comparación es de '{expected_label}'.",
                details={
                    "expected_provider": expected_provider,
                    "detected_provider": detected_provider,
                    "summary_sheet": summary_sheet["name"],
                    "prst": prst_text,
                },
            )

        if has_corte_label:
            if fecha_corte is None:
                raise DocumentValidationError(
                    "PERIOD_MISMATCH",
                    f"No fue posible interpretar 'Fecha Corte' en la prefactura para validar el periodo {_format_ym(expected_month)}.",
                    details={"expected_period": _format_ym(expected_month)},
                )
            if (fecha_corte.year, fecha_corte.month) != (expected_month.year, expected_month.month):
                raise DocumentValidationError(
                    "PERIOD_MISMATCH",
                    f"El corte del archivo ({_format_ym(fecha_corte)}) no coincide con el periodo esperado para {file_type} ({_format_ym(expected_month)}).",
                    details={
                        "file_type": file_type,
                        "expected_period": _format_ym(expected_month),
                        "detected_period": _format_ym(fecha_corte),
                        "fecha_corte": fecha_corte.isoformat(),
                    },
                )

        return {
            "role": "PREFACTURA",
            "detected_provider": detected_provider or expected_provider,
            "fecha_corte": fecha_corte.isoformat() if fecha_corte else None,
        }

    @classmethod
    def _validate_backup_jd(
        cls,
        xlsx: zipfile.ZipFile,
        ss: list[str],
        sheets: list[dict[str, Any]],
        expected_month: datetime.date,
    ) -> dict[str, Any]:
        # Detectar si el usuario intentó subir una prefactura en el slot de BackUp JD
        sheet_names_upper = [s["name"].upper() for s in sheets]
        has_detalle = any("DETALLE" in n for n in sheet_names_upper)
        backup_match = cls._find_backup_sheet(xlsx, ss, sheets)
        if backup_match is None and has_detalle:
            raise DocumentValidationError(
                "WRONG_FILE_ROLE",
                "El archivo cargado corresponde a una prefactura de operador, no a un BackUp JD de novedades.",
                details={"file_type": "BACKUP_JD", "detected_role": "PREFACTURA"},
            )

        if backup_match is None:
            raise DocumentValidationError(
                "INVALID_BACKUP_STRUCTURE",
                "El BackUp JD no contiene una hoja tabular válida con las columnas requeridas ('Marquilla', 'Omitir Facturación', 'Fecha Final Facturación').",
            )

        sheet_idx, sheet_meta, _ = backup_match
        try:
            rows = get_sheet_rows(
                xlsx,
                sheet_idx,
                ss,
                max_row=400,
                sheet_target=sheet_meta.get("target"),
            )
        except ValueError as sec_exc:
            raise DocumentValidationError(
                "UNSAFE_XLSX_CONTAINER",
                f"El XML del archivo XLSX fue rechazado por seguridad: {sec_exc}",
            ) from sec_exc
        except ET.ParseError as parse_exc:
            raise DocumentValidationError(
                "INVALID_XLSX_STRUCTURE",
                "El XML interno del BackUp JD está malformado.",
            ) from parse_exc

        header_row = rows.get(1, {})
        col_map = map_columns_by_headers(
            header_row,
            {"fecha_final_facturacion": ["fecha final facturacion", "final facturacion", "fin facturacion"]},
        )
        end_col = col_map.get("fecha_final_facturacion")
        observed_months: Counter[tuple[int, int]] = Counter()
        if end_col:
            for r_num in sorted(rows.keys()):
                if r_num == 1:
                    continue
                end_dt = excel_date_to_date((rows[r_num].get(end_col) or "").strip())
                if end_dt is not None:
                    observed_months[(end_dt.year, end_dt.month)] += 1

        target_ym = (expected_month.year, expected_month.month)
        if observed_months and target_ym not in observed_months:
            modal_ym, _ = observed_months.most_common(1)[0]
            raise DocumentValidationError(
                "PERIOD_MISMATCH",
                f"El BackUp JD corresponde al cierre {modal_ym[0]:04d}-{modal_ym[1]:02d}, pero la comparación requiere cierre {_format_ym(expected_month)}.",
                details={
                    "file_type": "BACKUP_JD",
                    "expected_period": _format_ym(expected_month),
                    "detected_period": f"{modal_ym[0]:04d}-{modal_ym[1]:02d}",
                },
            )

        return {
            "role": "BACKUP_JD",
            "sheet": sheet_meta["name"],
            "observed_end_months": [f"{y:04d}-{m:02d}" for (y, m) in observed_months.keys()],
        }
