"""
Parser nativo de archivos Excel (.xlsx) usando zipfile y xml.etree.ElementTree.
No requiere dependencias externas como openpyxl o pandas.
"""
import zipfile
import xml.etree.ElementTree as ET
import datetime
import os
import re

NS = {'ns': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def normalize_name(name: str) -> str:
    """Normaliza un nombre/texto: mayúsculas, espacios simples y sin tildes."""
    if not name:
        return ""
    n = str(name).upper()
    n = re.sub(r'\s+', ' ', n).strip()
    n = n.replace('Á', 'A').replace('É', 'E').replace('Í', 'I').replace('Ó', 'O').replace('Ú', 'U')
    n = n.replace('Ñ', 'N')
    return n


def map_columns_by_headers(header_row: dict[str, str], mapping_rules: dict[str, list[str]]) -> dict[str, str]:
    """Asocia las claves de las reglas a las letras de columna de Excel según los encabezados."""
    result = {}
    # 1. Intentar coincidencia exacta prioritizando el orden de las keywords en la regla
    for prop, keywords in mapping_rules.items():
        found = False
        for kw in keywords:
            kw_clean = normalize_name(kw)
            for col_letter, cell_value in header_row.items():
                cell_clean = normalize_name(cell_value)
                if cell_clean == kw_clean:
                    result[prop] = col_letter
                    found = True
                    break
            if found:
                break
                
    # 2. Si alguna propiedad no se mapeó, intentar coincidencia parcial prioritizando las keywords
    for prop, keywords in mapping_rules.items():
        if prop in result:
            continue
        found = False
        for kw in keywords:
            kw_clean = normalize_name(kw)
            for col_letter, cell_value in header_row.items():
                cell_clean = normalize_name(cell_value)
                if kw_clean in cell_clean:
                    result[prop] = col_letter
                    found = True
                    break
            if found:
                break
    return result



def get_shared_strings(xlsx: zipfile.ZipFile) -> list[str]:
    """Extrae las cadenas compartidas de un archivo de Excel."""
    strings = []
    try:
        data = xlsx.read('xl/sharedStrings.xml')
        root = ET.fromstring(data)
        for si in root.findall('.//ns:si', NS):
            # Concatenar todos los elementos de texto <t> dentro de <si>
            val = "".join(t.text or "" for t in si.findall('.//ns:t', NS))
            strings.append(val)
    except KeyError:
        pass
    return strings


def get_sheet_names(xlsx: zipfile.ZipFile) -> list[dict]:
    """Extrae los nombres y IDs de las hojas del libro."""
    data = xlsx.read('xl/workbook.xml')
    root = ET.fromstring(data)
    sheets = []
    for s in root.findall('.//ns:sheet', NS):
        sheets.append({
            "name": s.attrib.get('name', '').strip(),
            "id": s.attrib.get('sheetId'),
            "r_id": s.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        })
    return sheets


def get_sheet_rows(xlsx: zipfile.ZipFile, sheet_idx: int, shared_strings: list[str], max_row: int = None) -> dict[int, dict[str, str]]:
    """
    Retorna un diccionario de filas:
    row_num -> {col_letter: value_or_formula}
    """
    rows = {}
    try:
        # Intentamos leer por sheet_idx
        data = xlsx.read(f'xl/worksheets/sheet{sheet_idx}.xml')
    except KeyError:
        # Si falla, intentamos buscar en las relaciones de xl/workbook.xml.rels
        try:
            # Intentar fallback alternativo buscando sheet_idx directamente en la lista física
            zip_files = xlsx.namelist()
            sheet_files = [f for f in zip_files if f.startswith('xl/worksheets/sheet')]
            # Ordenar por el número en el nombre del archivo
            sheet_files.sort(key=lambda x: int(re.findall(r'\d+', x)[0]))
            data = xlsx.read(sheet_files[sheet_idx - 1])
        except Exception:
            return {}

    root = ET.fromstring(data)
    for r in root.findall('.//ns:row', NS):
        r_num = int(r.attrib.get('r'))
        if max_row and r_num > max_row:
            continue
        cells = {}
        for c in r.findall('.//ns:c', NS):
            ref = c.attrib.get('r')
            col = "".join(ch for ch in ref if ch.isalpha())
            t = c.attrib.get('t')
            v_el = c.find('ns:v', NS)
            f_el = c.find('ns:f', NS)
            val = v_el.text if v_el is not None else ""
            if t == 's' and val:
                try:
                    val = shared_strings[int(val)]
                except (IndexError, ValueError):
                    pass
            # Si hay una fórmula, guardamos su expresión (o su valor si se prefiere)
            if f_el is not None and f_el.text:
                # Opcional: podemos concatenar formula con valor o priorizar valor
                # Para nuestro motor, el valor calculado es lo que nos importa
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
    """
    services = []
    if not os.path.exists(file_path):
        return services

    # Reglas para identificar las columnas por nombre
    summary_rules = {
        "infraestructura": ["infraestructura"],
        "cantidad": ["cantidad"],
        "contraprestacion": ["contraprestación", "contraprestacion", "contraprestacin"],
        "total_55": ["55%"]
    }

    with zipfile.ZipFile(file_path) as xlsx:
        ss = get_shared_strings(xlsx)
        sheets = get_sheet_names(xlsx)
        
        # Buscar la primera hoja que no sea 'DETALLE'
        summary_sheet_idx = 1
        for i, s in enumerate(sheets, 1):
            if 'DETALLE' not in s['name'].upper():
                summary_sheet_idx = i
                break
        
        rows = get_sheet_rows(xlsx, summary_sheet_idx, ss)
        current_mapping = {}

        for r_num in sorted(rows.keys()):
            col_data = rows[r_num]
            
            # Detectar fila de cabecera si contiene infraestructura y cantidad
            has_infra = any("INFRAESTRUCTURA" in normalize_name(val) for val in col_data.values())
            has_cant = any("CANTIDAD" in normalize_name(val) for val in col_data.values())
            if has_infra and has_cant:
                current_mapping = map_columns_by_headers(col_data, summary_rules)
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
                    qty = int(float(col_data.get(qty_col, '0'))) if qty_col else 0
                except ValueError:
                    qty = 0
                try:
                    contra = float(col_data.get(contra_col, '0')) if contra_col else 0.0
                except ValueError:
                    contra = 0.0
                try:
                    total_55 = float(col_data.get(total_55_col, '0')) if total_55_col else 0.0
                except ValueError:
                    total_55 = 0.0
                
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
        "descripcion_servicio": ["descripción servicio", "descripcion servicio", "servicio"],
        "fecha_inicio_servicio": ["fecha inicio servicio", "inicio servicio"],
        "fecha_inicio_facturacion": ["fecha inicio facturación", "fecha inicio facturacion", "inicio facturación", "inicio facturacion"],
        "fecha_final_facturacion": ["fecha final facturación", "fecha final facturacion", "final facturación", "final facturacion", "fin facturación", "fin facturacion"],
        "novedad": ["descripción novedades tecn.", "novedades tecn", "novedades", "novedad"],
        "dias_facturacion": ["días facturación", "dias facturacion", "dias facturados", "días facturados"],
        "valor_total_servicio": ["valor total servicio", "valor total", "valor servicio"],
        "marquilla": ["marquilla"]
    }

    with zipfile.ZipFile(file_path) as xlsx:
        ss = get_shared_strings(xlsx)
        sheets = get_sheet_names(xlsx)
        
        # Buscamos la hoja de datos (suele llamarse 'Sheet1' o ser la segunda hoja)
        # Priorizar 'SHEET1' sobre 'HOJA1' ya que 'Sheet1' contiene los datos reales
        sheet_idx = 1
        for name_to_find in ('SHEET1', 'HOJA1'):
            found = False
            for i, s in enumerate(sheets, 1):
                if name_to_find in s['name'].upper():
                    sheet_idx = i
                    found = True
                    break
            if found:
                break
        
        rows = get_sheet_rows(xlsx, sheet_idx, ss)
        if not rows:
            return records
            
        header_row = rows.get(1, {})
        current_mapping = map_columns_by_headers(header_row, backup_rules)
        
        # Fallback to default positions if critical headers are missing
        if "marquilla" not in current_mapping:
            current_mapping = {
                "nombre_operador": "D",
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
            
            try:
                days = int(float(row_data.get(days_col, '0'))) if days_col else 0
            except ValueError:
                days = 0
                
            try:
                val = float(row_data.get(val_col, '0')) if val_col else 0.0
            except ValueError:
                val = 0.0
                
            records.append({
                "row_num": r_num,
                "nombre_operador": normalize_name(row_data.get(op_col, '')) if op_col else "",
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
        "descripcion_servicio": ["descripción servicio", "descripcion servicio", "servicio"],
        "marquilla": ["marquilla"],
        "total_55": ["55%"]
    }

    with zipfile.ZipFile(file_path) as xlsx:
        ss = get_shared_strings(xlsx)
        sheets = get_sheet_names(xlsx)
        
        # Buscar la hoja 'DETALLE'
        detail_sheet_idx = None
        for i, s in enumerate(sheets, 1):
            if 'DETALLE' in s['name'].upper():
                detail_sheet_idx = i
                break
        
        if detail_sheet_idx is None:
            return details
            
        rows = get_sheet_rows(xlsx, detail_sheet_idx, ss)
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

