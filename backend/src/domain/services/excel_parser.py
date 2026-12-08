"""
Parser nativo de archivos Excel (.xlsx) usando zipfile y xml.etree.ElementTree.
No requiere dependencias externas como openpyxl o pandas.
"""
import zipfile
import xml.etree.ElementTree as ET
import datetime
import os
import posixpath
import re
import unicodedata
import logging
from typing import Optional
from src.domain.services.commercial_calendar import normalize_dias_facturacion

logger = logging.getLogger(__name__)

NS = {'ns': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_OFFICE_DOC_REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
DEFAULT_MAX_XLSX_UNCOMPRESSED_BYTES = 250 * 1024 * 1024
_UNSAFE_XML_PATTERN = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


def _parse_xml_safely(xml_bytes: bytes) -> ET.Element:
    """Parsea XML de un paquete XLSX rechazando declaraciones DOCTYPE/ENTITY."""
    if _UNSAFE_XML_PATTERN.search(xml_bytes):
        raise ValueError("Declaración XML insegura (DOCTYPE/ENTITY) detectada en el archivo XLSX.")
    return ET.fromstring(xml_bytes)


def validate_xlsx_zip_safety(
    xlsx: zipfile.ZipFile,
    max_uncompressed_bytes: Optional[int] = None,
) -> int:
    """
    Valida que el contenedor ZIP/XLSX no contenga traversal, entradas cifradas
    ni bombas de descompresión por encima del límite configurado.
    """
    limit = (
        int(max_uncompressed_bytes)
        if max_uncompressed_bytes is not None
        else DEFAULT_MAX_XLSX_UNCOMPRESSED_BYTES
    )
    total_uncompressed = 0
    for info in xlsx.infolist():
        if info.flag_bits & 0x1:
            raise ValueError("El archivo XLSX contiene entradas cifradas no soportadas.")
        normalized = info.filename.replace("\\", "/")
        parts = [p for p in normalized.split("/") if p]
        if normalized.startswith("/") or ".." in parts or (":" in parts[0] if parts else False):
            raise ValueError(f"Ruta de entrada insegura dentro del contenedor XLSX: {info.filename}")
        if info.file_size < 0:
            raise ValueError("Tamaño descomprimido inválido en entrada XLSX.")
        total_uncompressed += info.file_size
        if total_uncompressed > limit:
            raise ValueError(
                f"El contenido descomprimido del XLSX ({total_uncompressed} bytes) excede "
                f"el límite permitido ({limit} bytes)."
            )
    return total_uncompressed


def resolve_sheet_targets(xlsx: zipfile.ZipFile) -> dict[str, str]:
    """Resuelve relaciones rId -> ruta interna en xl/ desde xl/_rels/workbook.xml.rels."""
    targets: dict[str, str] = {}
    try:
        rels_data = xlsx.read("xl/_rels/workbook.xml.rels")
    except KeyError:
        return targets

    rels_root = _parse_xml_safely(rels_data)
    for rel in rels_root:
        tag_name = rel.tag.rsplit("}", 1)[-1]
        if tag_name != "Relationship":
            continue
        r_id = rel.attrib.get("Id")
        target = (rel.attrib.get("Target") or "").replace("\\", "/").strip()
        if not r_id or not target:
            continue
        if target.startswith("/"):
            resolved = target.lstrip("/")
        elif target.startswith("xl/"):
            resolved = posixpath.normpath(target)
        else:
            resolved = posixpath.normpath(posixpath.join("xl", target))
        targets[r_id] = resolved
    return targets


def col_letter_to_index(col: str) -> int:
    """
    Convierte una letra de columna de Excel (ej. 'A', 'F', 'AA') a su índice 1-based (ej. A=1, F=6, AA=27).
    """
    if not col:
        return 0
    idx = 0
    for char in col.upper():
        if 'A' <= char <= 'Z':
            idx = idx * 26 + (ord(char) - ord('A') + 1)
    return idx


def normalize_name(name: str) -> str:
    """
    Normaliza un nombre/texto general: mayúsculas, espacios simples y sin tildes.
    Preserva caracteres alfanuméricos esenciales.
    """
    if not name:
        return ""
    n = str(name).upper()
    n = re.sub(r'\s+', ' ', n).strip()
    n = n.replace('Á', 'A').replace('É', 'E').replace('Í', 'I').replace('Ó', 'O').replace('Ú', 'U')
    n = n.replace('Ñ', 'N')
    return n


def normalize_header(header: str) -> str:
    """
    Normaliza encabezados de columnas de Excel eliminando:
    - Superíndices (¹²³⁴⁵⁶⁷⁸⁹⁰) y subíndices (₀₁₂₃₄₅₆₇₈₉)
    - Símbolos de notas al pie (*, †, ‡, #, §, ¶, ·)
    - Puntuaciones, caracteres invisibles, saltos de línea y símbolos monetarios/porcentajes
    - Acentos y diacríticos (via unicodedata NFKD)
    Retorna una cadena limpia en mayúsculas sin espacios redundantes.
    """
    if not header:
        return ""
    s = str(header)
    # Tabla de reemplazo / eliminación de superíndices, subíndices y marcas al pie
    sub_super_map = str.maketrans({
        '¹': '', '²': '', '³': '', '⁴': '', '⁵': '', '⁶': '', '⁷': '', '⁸': '', '⁹': '', '⁰': '',
        '₀': '', '₁': '', '₂': '', '₃': '', '₄': '', '₅': '', '₆': '', '₇': '', '₈': '', '₉': '',
        '*': '', '†': '', '‡': '', '#': '', '§': '', '¶': '', '·': ''
    })
    s = s.translate(sub_super_map)
    
    # Descomposición Unicode para quitar diacríticos/acentos
    s = unicodedata.normalize('NFKD', s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    
    # Reemplazar caracteres especiales y puntuación por espacios
    s = re.sub(r'[^\w\s]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip().upper()
    s = s.replace('Ñ', 'N')
    return s


def map_columns_by_headers(
    header_row: dict[str, str],
    mapping_rules: dict[str, list[str]],
    max_col_letter: str | None = None
) -> dict[str, str]:
    """
    Asocia las claves de las reglas a las letras de columna de Excel según los encabezados,
    priorizando determinísticamente las columnas de la tabla oficial frente a columnas auxiliares.

    Niveles de prioridad determinísticos:
    1. Tier 1: Coincidencia EXACTA dentro del límite de la tabla oficial (col <= max_col_letter).
    2. Tier 2: Coincidencia por PALABRA/CONTENIDO dentro del límite de la tabla oficial.
    3. Tier 3: Coincidencia EXACTA global (cualquier columna, priorizando de izquierda a derecha).
    4. Tier 4: Coincidencia por PALABRA/CONTENIDO global (priorizando de izquierda a derecha).
    """
    result = {}
    max_col_idx = col_letter_to_index(max_col_letter) if max_col_letter else 9999

    # Ordenar columnas de izquierda a derecha físicamente
    sorted_cols = sorted(header_row.keys(), key=lambda c: col_letter_to_index(c))

    # Limpiar y normalizar encabezados disponibles
    normalized_headers = {
        col: normalize_header(header_row[col])
        for col in sorted_cols
        if header_row[col] and str(header_row[col]).strip()
    }

    for prop, keywords in mapping_rules.items():
        matched_col = None

        # --- TIER 1: Coincidencia EXACTA en tabla oficial (col <= max_col_idx) ---
        for kw in keywords:
            kw_clean = normalize_header(kw)
            for col in sorted_cols:
                if col_letter_to_index(col) <= max_col_idx and col in normalized_headers:
                    if normalized_headers[col] == kw_clean:
                        matched_col = col
                        break
            if matched_col:
                break

        # --- TIER 2: Coincidencia por CONTENIDO en tabla oficial (col <= max_col_idx) ---
        if not matched_col:
            for kw in keywords:
                kw_clean = normalize_header(kw)
                for col in sorted_cols:
                    if col_letter_to_index(col) <= max_col_idx and col in normalized_headers:
                        col_hdr = normalized_headers[col]
                        if kw_clean in col_hdr or col_hdr in kw_clean:
                            matched_col = col
                            break
                if matched_col:
                    break

        # --- TIER 3: Coincidencia EXACTA Global ---
        if not matched_col:
            for kw in keywords:
                kw_clean = normalize_header(kw)
                for col in sorted_cols:
                    if col in normalized_headers and normalized_headers[col] == kw_clean:
                        matched_col = col
                        break
                if matched_col:
                    break

        # --- TIER 4: Coincidencia por CONTENIDO Global ---
        if not matched_col:
            for kw in keywords:
                kw_clean = normalize_header(kw)
                for col in sorted_cols:
                    if col in normalized_headers:
                        col_hdr = normalized_headers[col]
                        if kw_clean in col_hdr or col_hdr in kw_clean:
                            matched_col = col
                            break
                if matched_col:
                    break

        if matched_col:
            result[prop] = matched_col

    return result


def get_shared_strings(xlsx: zipfile.ZipFile) -> list[str]:
    """Extrae las cadenas compartidas de un archivo de Excel."""
    strings = []
    try:
        data = xlsx.read('xl/sharedStrings.xml')
        root = _parse_xml_safely(data)
        for si in root.findall('.//ns:si', NS):
            # Concatenar todos los elementos de texto <t> dentro de <si>
            val = "".join(t.text or "" for t in si.findall('.//ns:t', NS))
            strings.append(val)
    except KeyError:
        pass
    return strings


def get_sheet_names(xlsx: zipfile.ZipFile) -> list[dict]:
    """Extrae los nombres, IDs y ruta de hoja resuelta por r:id del libro."""
    data = xlsx.read('xl/workbook.xml')
    root = _parse_xml_safely(data)
    rel_targets = resolve_sheet_targets(xlsx)
    sheets = []
    for idx, s in enumerate(root.findall('.//ns:sheet', NS), start=1):
        r_id = s.attrib.get(_OFFICE_DOC_REL_ID)
        target = rel_targets.get(r_id) if r_id else None
        if not target:
            target = f"xl/worksheets/sheet{idx}.xml"
        sheets.append({
            "name": s.attrib.get('name', '').strip(),
            "id": s.attrib.get('sheetId'),
            "r_id": r_id,
            "target": target,
        })
    return sheets


def _extract_inline_string(cell_el: ET.Element) -> str:
    """Extrae texto desde <is><t>...</t></is> o texto enriquecido <is><r><t>...</t></r></is>."""
    is_el = cell_el.find('ns:is', NS)
    if is_el is None:
        return ""
    return "".join(t_el.text or "" for t_el in is_el.findall('.//ns:t', NS))


def get_sheet_rows(
    xlsx: zipfile.ZipFile,
    sheet_idx: int,
    shared_strings: list[str],
    max_row: int = None,
    sheet_target: Optional[str] = None,
) -> dict[int, dict[str, str]]:
    """
    Retorna un diccionario de filas:
    row_num -> {col_letter: value_or_formula}
    """
    rows = {}
    data: Optional[bytes] = None
    candidate_targets: list[str] = []
    if sheet_target:
        candidate_targets.append(sheet_target)
    else:
        try:
            sheets = get_sheet_names(xlsx)
            if 1 <= sheet_idx <= len(sheets) and sheets[sheet_idx - 1].get("target"):
                candidate_targets.append(sheets[sheet_idx - 1]["target"])
        except KeyError:
            pass
        candidate_targets.append(f'xl/worksheets/sheet{sheet_idx}.xml')

    for target in candidate_targets:
        try:
            data = xlsx.read(target)
            break
        except KeyError:
            continue

    if data is None:
        try:
            zip_files = xlsx.namelist()
            sheet_files = [f for f in zip_files if f.startswith('xl/worksheets/sheet') and f.endswith('.xml')]
            sheet_files.sort(key=lambda x: int(re.findall(r'\d+', x)[-1]))
            data = xlsx.read(sheet_files[sheet_idx - 1])
        except Exception:
            return {}

    root = _parse_xml_safely(data)
    for r in root.findall('.//ns:row', NS):
        r_attr = r.attrib.get('r')
        if not r_attr:
            continue
        r_num = int(r_attr)
        if max_row and r_num > max_row:
            continue
        cells = {}
        for c in r.findall('.//ns:c', NS):
            ref = c.attrib.get('r', '')
            col = "".join(ch for ch in ref if ch.isalpha())
            if not col:
                continue
            t = c.attrib.get('t')
            if t == 'inlineStr':
                val = _extract_inline_string(c)
            else:
                v_el = c.find('ns:v', NS)
                val = v_el.text if v_el is not None else ""
                if t == 's' and val:
                    try:
                        val = shared_strings[int(val)]
                    except (IndexError, ValueError):
                        pass
            cells[col] = val or ""
        if cells:
            rows[r_num] = cells
    return rows


def excel_date_to_date(serial: str) -> datetime.date | None:
    """Convierte una fecha serial de Excel a un objeto datetime.date."""
    if not serial:
        return None
    try:
        # Excel tiene el bug del año bisiesto 1900, por lo que el epoch es 1899-12-30
        s = int(float(serial))
        if s < 1:
            return None
        return datetime.date(1899, 12, 30) + datetime.timedelta(days=s)
    except (ValueError, TypeError):
        # Intentar parsear como string ISO normal YYYY-MM-DD
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
            try:
                dt = datetime.datetime.strptime(str(serial).strip()[:10], fmt)
                return dt.date()
            except ValueError:
                pass
        return None


def parse_prefactura_summary(file_path: str) -> list[dict]:
    """
    Parsea la hoja resumen de una prefactura (ej. 'CLARO FIJO ', 'CLARO FIJO')
    y retorna la lista de servicios con sus contraprestaciones, cantidad y total al 55%.
    Delimita estrictamente la búsqueda de cabeceras al área oficial de facturación (columnas A a P).
    """
    services = []
    if not os.path.exists(file_path):
        return services

    # Reglas para identificar las columnas por nombre
    summary_rules = {
        "infraestructura": ["infraestructura", "concepto", "descripcion"],
        "cantidad": ["cantidad", "cant", "unidades", "servicios"],
        "contraprestacion": ["contraprestacion", "contraprestación", "contraprestacin", "tarifa"],
        "total_55": ["total cop al 55", "total 55", "55", "total al 55"]
    }

    with zipfile.ZipFile(file_path) as xlsx:
        validate_xlsx_zip_safety(xlsx)
        ss = get_shared_strings(xlsx)
        sheets = get_sheet_names(xlsx)
        
        # Buscar la primera hoja que no sea 'DETALLE'
        summary_sheet_idx = 1
        summary_target = sheets[0].get("target") if sheets else None
        for i, s in enumerate(sheets, 1):
            if 'DETALLE' not in s['name'].upper():
                summary_sheet_idx = i
                summary_target = s.get("target")
                break
        
        rows = get_sheet_rows(xlsx, summary_sheet_idx, ss, sheet_target=summary_target)
        current_mapping = {}

        for r_num in sorted(rows.keys()):
            col_data = rows[r_num]
            
            # Detectar fila de cabecera si contiene infraestructura y cantidad en columnas <= P (16)
            has_infra = any(
                "INFRAESTRUCTURA" in normalize_header(val)
                for col, val in col_data.items()
                if col_letter_to_index(col) <= 16
            )
            has_cant = any(
                "CANTIDAD" in normalize_header(val)
                for col, val in col_data.items()
                if col_letter_to_index(col) <= 16
            )
            if has_infra and has_cant:
                current_mapping = map_columns_by_headers(col_data, summary_rules, max_col_letter="P")
                continue
                
            # Si no hay mapeo aún, aplicar mapeo por defecto
            if not current_mapping or "infraestructura" not in current_mapping:
                current_mapping = {
                    "infraestructura": "C",
                    "cantidad": "F",
                    "contraprestacion": "H",
                    "total_55": "M"
                }

            infra_col = current_mapping.get("infraestructura")
            infra = col_data.get(infra_col, '').strip() if infra_col else ""
            if not infra:
                continue
            
            # Limpiar y normalizar el nombre para coincidir
            infra_upper = normalize_name(infra)
            
            # Descartar filas de totales o separadores
            is_separator = any(skip in infra_upper for skip in (
                "TOTAL", "CONTRATO", "FORMATO", "PRST", "COUBICACION",
                "FIBRAS OPTICAS", "AREAS"
            ))
            if is_separator:
                continue
            
            # Detectar si es un tipo de infraestructura válido
            is_valid_infra = any(kw in infra_upper for kw in (
                "DATOS", "VOZ", "MIXTO", "VIDEO", "INTERWAN", "PUERTO",
                "UNIDADES DE RACK", "FIBRA OPTICA"
            ))
            
            if is_valid_infra:
                qty_col = current_mapping.get("cantidad")
                contra_col = current_mapping.get("contraprestacion")
                total_55_col = current_mapping.get("total_55")
                
                try:
                    qty_raw = col_data.get(qty_col, '0')
                    qty = int(round(float(qty_raw))) if qty_col and qty_raw else 0
                except (ValueError, TypeError):
                    qty = 0
                try:
                    contra_raw = col_data.get(contra_col, '0')
                    contra = float(contra_raw) if contra_col and contra_raw else 0.0
                except (ValueError, TypeError):
                    contra = 0.0
                try:
                    val_raw = str(col_data.get(total_55_col, '0')).replace('$', '').replace(',', '').strip()
                    if not val_raw or val_raw == '-' or val_raw == '$-':
                        total_55 = 0.0
                    else:
                        total_55 = float(val_raw)
                except (ValueError, TypeError):
                    total_55 = 0.0
                
                # Validación de integridad: Diagnosticar sin alterar silenciosamente
                if qty == 0 and total_55 > 0.0:
                    logger.warning(
                        f"parse_prefactura_summary | Advertencia estructural en fila {r_num} ({infra}): "
                        f"Cantidad=0 con Total55={total_55:,.2f}. Manteniendo valor original del archivo."
                    )

                infra_norm = normalize_name(infra)
                services.append({
                    "infraestructura": infra_norm,
                    "cantidad": qty,
                    "contraprestacion": contra,
                    "total_55": total_55
                })
    return services


def parse_backup_jd(file_path: str) -> list[dict]:
    """
    Parsea la hoja del Backup JD (usualmente 'Sheet1' u 'Hoja1')
    y retorna todos los registros indexados por columnas normalizadas.
    """
    records = []
    if not os.path.exists(file_path):
        return records

    backup_rules = {
        "nombre_operador": ["nombre operador", "operador"],
        "nombre_tenedor": ["nombre tenedor", "tenedor"],
        "descripcion_servicio": ["descripcion servicio", "servicio"],
        "fecha_inicio_servicio": ["fecha inicio servicio", "inicio servicio"],
        "fecha_inicio_facturacion": ["fecha inicio facturacion", "inicio facturacion"],
        "fecha_final_facturacion": ["fecha final facturacion", "final facturacion", "fin facturacion"],
        "novedad": ["descripcion novedades tecn", "novedades tecn", "novedades", "novedad"],
        "dias_facturacion": ["dias facturacion", "dias facturados"],
        "valor_total_servicio": ["valor total servicio", "valor total", "valor servicio"],
        "marquilla": ["marquilla"]
    }

    with zipfile.ZipFile(file_path) as xlsx:
        validate_xlsx_zip_safety(xlsx)
        ss = get_shared_strings(xlsx)
        sheets = get_sheet_names(xlsx)
        
        # Buscamos la hoja de datos (suele llamarse 'Sheet1' o ser la segunda hoja)
        # Priorizar 'SHEET1' sobre 'HOJA1' ya que 'Sheet1' contiene los datos reales
        sheet_idx = 1
        sheet_target = sheets[0].get("target") if sheets else None
        for name_to_find in ('SHEET1', 'HOJA1'):
            found = False
            for i, s in enumerate(sheets, 1):
                if name_to_find in s['name'].upper():
                    sheet_idx = i
                    sheet_target = s.get("target")
                    found = True
                    break
            if found:
                break
        
        rows = get_sheet_rows(xlsx, sheet_idx, ss, sheet_target=sheet_target)
        if not rows:
            return records
            
        header_row = rows.get(1, {})
        current_mapping = map_columns_by_headers(header_row, backup_rules)
        
        # Fallback to default positions if critical headers are missing
        if "marquilla" not in current_mapping:
            current_mapping = {
                "nombre_operador": "D",
                "nombre_tenedor": "I",
                "descripcion_servicio": "M",
                "fecha_inicio_servicio": "N",
                "fecha_inicio_facturacion": "O",
                "fecha_final_facturacion": "P",
                "novedad": "S",
                "dias_facturacion": "T",
                "valor_total_servicio": "Y",
                "marquilla": "AP"
            }

        op_col = current_mapping.get("nombre_operador")
        ten_col = current_mapping.get("nombre_tenedor")
        desc_col = current_mapping.get("descripcion_servicio")
        init_serv_col = current_mapping.get("fecha_inicio_servicio")
        init_col = current_mapping.get("fecha_inicio_facturacion")
        end_col = current_mapping.get("fecha_final_facturacion")
        nov_col = current_mapping.get("novedad")
        days_col = current_mapping.get("dias_facturacion")
        val_col = current_mapping.get("valor_total_servicio")
        marq_col = current_mapping.get("marquilla")

        for r_num, row_data in rows.items():
            if r_num == 1:
                continue  # cabecera
            
            desc_val = row_data.get(desc_col, "").strip() if desc_col else ""
            if not desc_val:
                continue
                
            # Extraer y normalizar
            init_serv = excel_date_to_date(row_data.get(init_serv_col, "")) if init_serv_col else None
            init_date = excel_date_to_date(row_data.get(init_col, "")) if init_col else None
            end_date = excel_date_to_date(row_data.get(end_col, "")) if end_col else None
            novedad = row_data.get(nov_col, "").strip() if nov_col else ""
            marquilla = row_data.get(marq_col, "").strip() if marq_col else ""
            tenedor = row_data.get(ten_col, "").strip() if ten_col else ""
            
            try:
                days_raw = int(float(row_data.get(days_col, '0'))) if days_col else 0
            except ValueError:
                days_raw = 0
                
            days = normalize_dias_facturacion(days_raw, init_date, end_date)

            try:
                val = float(row_data.get(val_col, '0')) if val_col else 0.0
            except ValueError:
                val = 0.0
                
            records.append({
                "row_num": r_num,
                "nombre_operador": normalize_name(row_data.get(op_col, '')) if op_col else "",
                "nombre_tenedor": tenedor,
                "descripcion_servicio": normalize_name(desc_val),
                "fecha_inicio_servicio": init_serv,
                "fecha_inicio_facturacion": init_date,
                "fecha_final_facturacion": end_date,
                "novedad": novedad,
                "dias_facturacion": days,
                "valor_total_servicio": val,
                "marquilla": marquilla
            })
            
    return records


def parse_prefactura_detail(file_path: str) -> list[dict]:
    """
    Parsea la hoja DETALLE de una prefactura.
    Retorna lista de diccionarios con columnas: Nombre Operador, Tenedor, Descripción Servicio, Marquilla, Valor al 55%
    """
    details = []
    if not os.path.exists(file_path):
        return details

    detail_rules = {
        "nombre_operador": ["nombre operador", "operador"],
        "tenedor": ["tenedor", "nombre tenedor"],
        "descripcion_servicio": ["descripcion servicio", "servicio"],
        "marquilla": ["marquilla"],
        "total_55": ["total cop al 55", "total 55", "55", "total al 55"]
    }

    with zipfile.ZipFile(file_path) as xlsx:
        validate_xlsx_zip_safety(xlsx)
        ss = get_shared_strings(xlsx)
        sheets = get_sheet_names(xlsx)
        
        # Buscar la hoja 'DETALLE'
        detail_sheet_idx = None
        detail_target = None
        for i, s in enumerate(sheets, 1):
            if 'DETALLE' in s['name'].upper():
                detail_sheet_idx = i
                detail_target = s.get("target")
                break
        
        if detail_sheet_idx is None:
            return details
            
        rows = get_sheet_rows(xlsx, detail_sheet_idx, ss, sheet_target=detail_target)
        if not rows:
            return details

        # Find header row (usually row 1)
        header_row = rows.get(1, {})
        current_mapping = map_columns_by_headers(header_row, detail_rules)
        
        # Fallback if header row didn't match
        if "marquilla" not in current_mapping:
            current_mapping = {
                "nombre_operador": "A",
                "tenedor": "B",
                "descripcion_servicio": "C",
                "marquilla": "D",
                "total_55": "F"
            }

        op_col = current_mapping.get("nombre_operador")
        ten_col = current_mapping.get("tenedor")
        desc_col = current_mapping.get("descripcion_servicio")
        marq_col = current_mapping.get("marquilla")
        total_55_col = current_mapping.get("total_55")

        for r_num, col_data in rows.items():
            if r_num == 1:
                continue  # cabecera
            
            marquilla = col_data.get(marq_col, '').strip() if marq_col else ""
            if not marquilla:
                continue

            try:
                val_55 = float(col_data.get(total_55_col, '0')) if total_55_col else 0.0
            except ValueError:
                val_55 = 0.0

            details.append({
                "nombre_operador": normalize_name(col_data.get(op_col, '')) if op_col else "",
                "tenedor": normalize_name(col_data.get(ten_col, '')) if ten_col else "",
                "descripcion_servicio": normalize_name(col_data.get(desc_col, '')) if desc_col else "",
                "marquilla": marquilla,
                "total_55": val_55
            })

    return details
