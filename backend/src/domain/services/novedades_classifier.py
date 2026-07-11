"""
Clasificador de Proveedores y Novedades sobre los registros de Backup JD.
Aplica las reglas funcionales de negocio RN-01 a RN-07.
"""
import calendar
import datetime
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.excel_parser import normalize_name


def classify_provider(description: str, operator_name: str) -> ProviderEnum | None:
    """
    Clasifica un registro de backup a uno de los 4 proveedores válidos (RN-01 a RN-04).
    Usa normalize_name para eliminar tildes, espacios y diferencias de casing.
    """
    desc_upper = normalize_name(description)
    op_upper = normalize_name(operator_name)

    # UFINET
    if "UFINET" in desc_upper or "UFINET" in op_upper:
        return ProviderEnum.UFINET

    # Movistar Fijo
    if "MOVISTAR" in desc_upper or "TELEFONICA" in op_upper or "MOVISTAR" in op_upper:
        return ProviderEnum.MOVISTAR_FIJO

    # C&W / Lazus
    if "LAZUS" in desc_upper or "C&W" in desc_upper or "COLUMBUS" in op_upper or "LAZUS" in op_upper:
        return ProviderEnum.CW
    
    # Claro Fijo — verificar primero palabras más específicas antes del genérico "CL"
    if "CLARO" in desc_upper or "COMCEL" in op_upper:
        return ProviderEnum.CLARO_FIJO

    return None


def classify_novedad(record: dict) -> str:
    """
    Clasifica la novedad de un registro (RN-05 a RN-07).
    Retorna: 'MES_COMPLETO', 'ACTIVACION', 'CANCELACION' o 'OTRO'.
    Normaliza el texto de novedad para tolerar variaciones de case, tildes y espacios.
    """
    init_date: datetime.date = record.get("fecha_inicio_facturacion")
    end_date: datetime.date = record.get("fecha_final_facturacion")
    novedad_tecn_raw = record.get("novedad", "")
    days = record.get("dias_facturacion", 0)

    if not init_date or not end_date:
        return "OTRO"

    # Normalizar la cadena de novedad para comparar de forma robusta
    novedad_norm = normalize_name(novedad_tecn_raw)

    # Determinar dinámicamente el último día del mes actual
    last_day_of_month = calendar.monthrange(end_date.year, end_date.month)[1]

    is_start_first = init_date.day == 1
    # Se considera fin de mes cuando: el día >= 30, o es el último día del mes real
    is_end_full = end_date.day >= 30 or end_date.day == last_day_of_month

    if is_start_first and is_end_full and days == 30:
        return "MES_COMPLETO"

    # Activación (RN-06): inicia del día 2 en adelante, finaliza en el día 30 (o fin de mes)
    # y la novedad corresponde a "Vigente"
    is_activation_novedad = "VIGENTE" in novedad_norm
    if init_date.day >= 2 and is_end_full and is_activation_novedad:
        return "ACTIVACION"

    # Cancelación (RN-07): finaliza a más tardar el día 29
    # y la novedad corresponde a "Cancelación"
    is_cancelation_novedad = "CANCELACION" in novedad_norm or "CANCELACI" in novedad_norm
    if end_date.day <= 29 and is_cancelation_novedad:
        return "CANCELACION"

    return "OTRO"


def filter_and_group_backup(records: list[dict]) -> dict[ProviderEnum, list[dict]]:
    """
    Filtra y agrupa los registros del backup por proveedor y novedad clasificada.
    """
    grouped = {
        ProviderEnum.CLARO_FIJO: [],
        ProviderEnum.CW: [],
        ProviderEnum.MOVISTAR_FIJO: [],
        ProviderEnum.UFINET: []
    }

    for rec in records:
        prov = classify_provider(rec["descripcion_servicio"], rec["nombre_operador"])
        if prov:
            rec_classified = rec.copy()
            rec_classified["tipo_novedad"] = classify_novedad(rec)
            grouped[prov].append(rec_classified)

    return grouped
