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
        
        # Scannear filas buscando registros de infraestructura
        # La cabecera suele estar en fila 14 (o similar) y tener columnas:
        # C: Infraestructura, F: Cantidad, H: Contraprestación, M: Total al 55%
        for r_num, col_data in rows.items():
            infra = col_data.get('C', '').strip()
            if not infra:
                continue
            
            # Limpiar el nombre para buscar coincidencias
            infra_upper = infra.upper()
            
            # Criterio para detectar si la celda C es un tipo de infraestructura válido
            # Evitamos títulos como "Formato Uso...", "PRST", "No. Contrato", "Coubicación", "Fibras Ópticas", "Infraestructura", "Total"
            is_valid_infra = any(kw in infra_upper for kw in (
                "DATOS", "VOZ", "MIXTO", "VIDEO", "INTERWAN", "PUERTO",
                "UNIDADES DE RACK", "FIBRA OPTICA", "FIBRA ÓPTICA"
            )) and not any(skip in infra_upper for skip in ("TOTAL", "INFRAESTRUCTURA", "CONTRATO", "FORMATO", "PRST", "COUBICACIÓN", "COUBICACION", "FIBRAS ÓPTICAS", "FIBRAS OPTICAS", "ÁREAS", "AREAS"))
            
            if is_valid_infra:
                try:
                    qty = int(float(col_data.get('F', '0')))
                except ValueError:
                    qty = 0
                try:
                    contra = float(col_data.get('H', '0'))
                except ValueError:
                    contra = 0.0
                try:
                    total_55 = float(col_data.get('M', '0'))
                except ValueError:
                    total_55 = 0.0
                
                # Normalizar nombre del tipo de infraestructura
                infra_norm = re.sub(r'\s+', ' ', infra).strip()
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
        col_to_name = {col: name.strip() for col, name in header_row.items() if name}
        
        # Mapear nombres de columnas a letras
        name_to_col = {name: col for col, name in col_to_name.items()}
        
        # Columnas críticas necesarias
        desc_col = name_to_col.get('Descripción Servicio') or 'M'
        init_serv_col = name_to_col.get('Fecha Inicio Servicio') or 'N'
        init_col = name_to_col.get('Fecha Inicio Facturación') or 'O'
        end_col = name_to_col.get('Fecha Final Facturación') or 'P'
        nov_col = name_to_col.get('Descripción Novedades Tecn.') or 'S'
        days_col = name_to_col.get('Días facturación') or 'T'
        val_col = name_to_col.get('Valor Total Servicio') or 'Y'
        op_col = name_to_col.get('Nombre Operador') or 'D'

        for r_num, row_data in rows.items():
            if r_num == 1:
                continue  # cabecera
            
            desc_val = row_data.get(desc_col, "").strip()
            if not desc_val:
                continue
                
            # Extraer y normalizar
            init_serv = excel_date_to_date(row_data.get(init_serv_col, ""))
            init_date = excel_date_to_date(row_data.get(init_col, ""))
            end_date = excel_date_to_date(row_data.get(end_col, ""))
            novedad = row_data.get(nov_col, "").strip()
            
            try:
                days = int(float(row_data.get(days_col, '0')))
            except ValueError:
                days = 0
                
            try:
                val = float(row_data.get(val_col, '0'))
            except ValueError:
                val = 0.0
                
            records.append({
                "row_num": r_num,
                "nombre_operador": row_data.get(op_col, "").strip(),
                "descripcion_servicio": desc_val,
                "fecha_inicio_servicio": init_serv,
                "fecha_inicio_facturacion": init_date,
                "fecha_final_facturacion": end_date,
                "novedad": novedad,
                "dias_facturacion": days,
                "valor_total_servicio": val,
                "marquilla": row_data.get('AP', '').strip() # col AP según el mapa verificado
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

        # Cabecera en fila 1:
        # A: Nombre Operador, B: Tenedor, C: Descripción Servicio, D: Marquilla, F: Valor al 55%
        for r_num, col_data in rows.items():
            if r_num == 1:
                continue  # cabecera
            
            marquilla = col_data.get('D', '').strip()
            if not marquilla:
                continue

            try:
                val_55 = float(col_data.get('F', '0'))
            except ValueError:
                val_55 = 0.0

            details.append({
                "nombre_operador": col_data.get('A', '').strip(),
                "tenedor": col_data.get('B', '').strip(),
                "descripcion_servicio": col_data.get('C', '').strip(),
                "marquilla": marquilla,
                "total_55": val_55
            })

    return details

