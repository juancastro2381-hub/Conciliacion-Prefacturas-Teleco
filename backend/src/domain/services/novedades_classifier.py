"""
Clasificador de Proveedores y Novedades sobre los registros de Backup JD.
Aplica las reglas funcionales de negocio RN-01 a RN-07.
"""
import datetime
from src.domain.enums.provider_enum import ProviderEnum


def classify_provider(description: str, operator_name: str) -> ProviderEnum | None:
    """
    Clasifica un registro de backup a uno de los 4 proveedores válidos (RN-01 a RN-04).
    """
    desc_upper = description.upper()
    op_upper = operator_name.upper()

    # UFINET
    if "UFINET" in desc_upper or "UFINET" in op_upper:
        return ProviderEnum.UFINET

    # Movistar Fijo
    if "MOVISTAR" in desc_upper or "TELEFONICA" in op_upper or "MOVISTAR" in op_upper:
        return ProviderEnum.MOVISTAR_FIJO

    # C&W / Lazus
    if "LAZUS" in desc_upper or "C&W" in desc_upper or "COLUMBUS" in op_upper or "LAZUS" in op_upper:
        return ProviderEnum.CW
    
    # Claro Fijo
    if "CL" in desc_upper or "CLARO" in desc_upper or "COMCEL" in op_upper:
        return ProviderEnum.CLARO_FIJO

    return None


def classify_novedad(record: dict) -> str:
    """
    Clasifica la novedad de un registro (RN-05 a RN-07).
    Retorna: 'MES_COMPLETO', 'ACTIVACION', 'CANCELACION' o 'OTRO'.
    """
    init_date: datetime.date = record.get("fecha_inicio_facturacion")
    end_date: datetime.date = record.get("fecha_final_facturacion")
    novedad_tecn = record.get("novedad", "")
    days = record.get("dias_facturacion", 0)

    if not init_date or not end_date:
        return "OTRO"

    # Determinar si es mes completo
    # Regla: inicia el 1, termina el 30 (o último día del mes), y tiene 30 días
    # Algunos meses tienen 31 días, pero para facturación se consideran 30.
    is_start_first = init_date.day == 1
    is_end_full = end_date.day >= 30 or (end_date.month == 2 and end_date.day >= 28)
    
    if is_start_first and is_end_full and days == 30:
        return "MES_COMPLETO"

    # Activación (RN-06)
    # Regla: inicia del día 2 en adelante, finaliza en el día 30 (o fin de mes),
    # y la novedad es "Vigente"
    is_activation_novedad = any(n in novedad_tecn for n in ("Vigente", "VIGENTE"))
    if init_date.day >= 2 and is_end_full and is_activation_novedad:
        return "ACTIVACION"

    # Cancelación (RN-07)
    # Regla: finaliza a más tardar el día 29, e inicio puede ser cualquiera,
    # y la novedad es "Cancelación"
    is_cancelation_novedad = any(n in novedad_tecn for n in ("Cancelación", "Cancelacion", "CANCELACION"))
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
