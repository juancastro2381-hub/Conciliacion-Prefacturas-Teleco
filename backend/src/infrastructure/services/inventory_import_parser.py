"""
InventoryImportParser — Parser nativo para la carga masiva de activos desde Excel.
Utiliza zipfile y xml.etree.ElementTree para evitar dependencias externas.
"""
import logging
import zipfile
import re
import os
from typing import List, Dict, Tuple, Any

from src.domain.services.excel_parser import get_shared_strings, get_sheet_names, get_sheet_rows

logger = logging.getLogger(__name__)

HEADER_MAPPING = {
    "service_id": ["service_id", "id servicio", "servicio", "id_servicio", "id", "identificador"],
    "provider": ["provider", "proveedor", "operador", "operator"],
    "monthly_cost": ["monthly_cost", "costo mensual", "costo", "tarifa", "valor", "monthly cost", "monthly_cost", "valor tarifado"],
    "site_code": ["site_code", "codigo sitio", "codigo_sitio", "sitio", "site code", "site_code", "código sitio"],
    "site_name": ["site_name", "nombre sitio", "nombre_sitio", "site name", "site_name", "nombre de sitio"],
    "cost_center_code": ["cost_center_code", "codigo centro costo", "centro costo", "ceco", "centro_costos", "cost center code", "cost_center_code", "código centro de costo"],
    "cost_center_name": ["cost_center_name", "nombre centro costo", "nombre_centro_costo", "cost center name", "cost_center_name", "nombre centro de costo"],
    "technology": ["technology", "tecnologia", "tecnología"]
}

PROVIDER_SYNONYMS = {
    "CLARO_FIJO": ["CLARO_FIJO", "CLARO FIJO", "CLARO", "COMCEL", "CLARO-FIJO"],
    "CW": ["CW", "C&W", "COLUMBUS", "LAZUS", "CABLE & WIRELESS", "CABLE AND WIRELESS"],
    "MOVISTAR_FIJO": ["MOVISTAR_FIJO", "MOVISTAR FIJO", "MOVISTAR", "TELEFONICA", "TELEFÓNICA", "MOVISTAR-FIJO"],
    "UFINET": ["UFINET", "UFI", "UFINET CO"]
}


class InventoryImportParser:
    """Parser de archivos Excel para la importación masiva de activos."""

    @staticmethod
    def parse(file_path: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Lee el archivo Excel y retorna una tupla (filas_validas, errores).
        - filas_validas: lista de dict con los datos parseados de la fila.
        - errores: lista de dict con error_message, row_number y column_name.
        """
        valid_rows = []
        errors = []

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Archivo no encontrado en {file_path}")

        with zipfile.ZipFile(file_path) as xlsx:
            ss = get_shared_strings(xlsx)
            sheets = get_sheet_names(xlsx)
            if not sheets:
                raise ValueError("El archivo Excel no tiene hojas.")

            # Leer la primera hoja
            rows = get_sheet_rows(xlsx, 1, ss)
            if not rows:
                return valid_rows, errors

            # 1. Buscar la fila de cabecera
            header_row_num = None
            col_mapping = {}

            for r_num in sorted(rows.keys()):
                col_data = rows[r_num]
                is_header = False
                for col_letter, val in col_data.items():
                    val_clean = str(val).strip().lower()
                    for field, keywords in HEADER_MAPPING.items():
                        if val_clean in keywords:
                            is_header = True
                            break
                if is_header:
                    header_row_num = r_num
                    header_row = col_data
                    break

            if not header_row_num:
                # Fallback: asumir fila 1
                header_row_num = 1
                header_row = rows.get(1, {})

            # Mapear columnas a campos
            for col_letter, val in header_row.items():
                val_clean = str(val).strip().lower()
                for field, keywords in HEADER_MAPPING.items():
                    if val_clean in keywords:
                        col_mapping[field] = col_letter

            logger.info(f"InventoryImportParser | Header mapped: {col_mapping}")

            # 2. Procesar las filas siguientes
            for r_num in sorted(rows.keys()):
                if r_num <= header_row_num:
                    continue

                col_data = rows[r_num]
                # Si la fila está completamente vacía, ignorarla
                if not any(str(v).strip() for v in col_data.values()):
                    continue

                # Extraer valores
                raw_service_id = col_data.get(col_mapping.get("service_id", ""), "").strip()
                raw_provider = col_data.get(col_mapping.get("provider", ""), "").strip()
                raw_monthly_cost = col_data.get(col_mapping.get("monthly_cost", ""), "").strip()
                raw_site_code = col_data.get(col_mapping.get("site_code", ""), "").strip()
                raw_site_name = col_data.get(col_mapping.get("site_name", ""), "").strip()
                raw_cost_center_code = col_data.get(col_mapping.get("cost_center_code", ""), "").strip()
                raw_cost_center_name = col_data.get(col_mapping.get("cost_center_name", ""), "").strip()
                raw_technology = col_data.get(col_mapping.get("technology", ""), "").strip()

                row_errors = []

                # VALIDACIÓN: service_id
                if not raw_service_id:
                    row_errors.append({
                        "row_number": r_num,
                        "column_name": "service_id",
                        "error_message": "El ID de servicio es requerido y no puede estar vacío."
                    })
                elif len(raw_service_id) > 150:
                    row_errors.append({
                        "row_number": r_num,
                        "column_name": "service_id",
                        "error_message": f"El ID de servicio supera el límite de 150 caracteres (longitud: {len(raw_service_id)})."
                    })

                # VALIDACIÓN: provider
                provider_norm = None
                if not raw_provider:
                    row_errors.append({
                        "row_number": r_num,
                        "column_name": "provider",
                        "error_message": "El proveedor es requerido."
                    })
                else:
                    raw_provider_upper = raw_provider.upper().strip()
                    # Mapear con sinónimos
                    for enum_val, synonyms in PROVIDER_SYNONYMS.items():
                        if raw_provider_upper in synonyms or any(s in raw_provider_upper for s in synonyms):
                            provider_norm = enum_val
                            break
                    if not provider_norm:
                        row_errors.append({
                            "row_number": r_num,
                            "column_name": "provider",
                            "error_message": f"Proveedor '{raw_provider}' no es válido. Debe ser Claro, C&W, Movistar o Ufinet."
                        })

                # VALIDACIÓN: monthly_cost
                cost_float = 0.0
                if raw_monthly_cost:
                    # Limpiar caracteres comunes de dinero como $, comas, etc.
                    cost_clean = re.sub(r'[^\d\.\-]', '', raw_monthly_cost)
                    try:
                        cost_float = float(cost_clean)
                        if cost_float < 0:
                            row_errors.append({
                                "row_number": r_num,
                                "column_name": "monthly_cost",
                                "error_message": f"El costo mensual no puede ser negativo (valor: {cost_float})."
                            })
                    except ValueError:
                        row_errors.append({
                            "row_number": r_num,
                            "column_name": "monthly_cost",
                            "error_message": f"El costo mensual '{raw_monthly_cost}' no es un número válido."
                        })
                else:
                    # Default
                    cost_float = 0.0

                # VALIDACIÓN: site_code
                if not raw_site_code:
                    row_errors.append({
                        "row_number": r_num,
                        "column_name": "site_code",
                        "error_message": "El código de sitio es requerido."
                    })

                # VALIDACIÓN: cost_center_code
                if not raw_cost_center_code:
                    row_errors.append({
                        "row_number": r_num,
                        "column_name": "cost_center_code",
                        "error_message": "El código de centro de costo es requerido."
                    })

                # Si hay errores en la fila, los agregamos a la lista de errores global
                if row_errors:
                    errors.extend(row_errors)
                else:
                    # Fila válida, lista para insertar
                    valid_rows.append({
                        "row_number": r_num,
                        "service_id": raw_service_id,
                        "provider": provider_norm,
                        "monthly_cost": cost_float,
                        "site_code": raw_site_code,
                        "site_name": raw_site_name or raw_site_code,
                        "cost_center_code": raw_cost_center_code,
                        "cost_center_name": raw_cost_center_name or raw_cost_center_code,
                        "technology": raw_technology
                    })

        return valid_rows, errors
