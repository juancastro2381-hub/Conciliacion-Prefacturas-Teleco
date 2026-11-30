import datetime
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.excel_parser import normalize_name
from src.domain.services.commercial_calendar import is_last_calendar_day, to_commercial_day


def classify_provider(description: str, operator_name: str) -> ProviderEnum | None:
    """
    Clasifica un registro de backup a uno de los 4 proveedores válidos (RN-01 a RN-04).
    Usa normalize_name para eliminar tildes, espacios y diferencias de casing.
    """
    desc_upper = normalize_name(description)
    op_upper = normalize_name(operator_name)

    # Exclusión genérica y determinística de infraestructura móvil:
    # Las prefacturas auditadas corresponden exclusivamente a infraestructura fija
    # (CLARO_FIJO, MOVISTAR_FIJO, CW, UFINET). Los registros móviles (ej. CLARO MOVIL, MOVISTAR MOVIL)
    # no deben ingresar a ningún proveedor fijo.
    if "MOVIL" in desc_upper or "MOVIL" in op_upper:
        return None

    # Si el nombre del operador contiene COLUMBUS o LIBERTY (las empresas dueñas de la infraestructura que factura),
    # ignoramos esa casilla para evitar falsas clasificaciones, confiando en la descripción del servicio.
    if "COLUMBUS" in op_upper or "LIBERTY" in op_upper:
        op_upper = ""

    # 1. Chequeo por Descripción Servicio (es lo más específico e identifica directamente al inquilino real)
    if "UFINET" in desc_upper:
        return ProviderEnum.UFINET
    if "MOVISTAR" in desc_upper or "TELEFONICA" in desc_upper:
        return ProviderEnum.MOVISTAR_FIJO
    if "CLARO" in desc_upper or "COMCEL" in desc_upper or desc_upper.endswith("_CL") or "_CL_" in desc_upper or desc_upper.endswith(" CL") or " CL " in desc_upper or " _CL" in desc_upper:
        return ProviderEnum.CLARO_FIJO
    if "LAZUS" in desc_upper or "C&W" in desc_upper:
        return ProviderEnum.CW

    # 2. Chequeo por Nombre Operador
    if "UFINET" in op_upper:
        return ProviderEnum.UFINET
    if "MOVISTAR" in op_upper or "TELEFONICA" in op_upper:
        return ProviderEnum.MOVISTAR_FIJO
    if "CLARO" in op_upper or "COMCEL" in op_upper:
        return ProviderEnum.CLARO_FIJO
    if "LAZUS" in op_upper or "C&W" in op_upper:
        return ProviderEnum.CW

    return None


def classify_novedades(record: dict) -> list[str]:
    """
    Clasifica las novedades de un registro (RN-05 a RN-07).
    Puede retornar una lista con ['MES_COMPLETO'], ['ACTIVACION'], ['CANCELACION'],
    o ['ACTIVACION', 'CANCELACION'] si la activación y cancelación ocurrieron en el mismo mes.
    Consume el Servicio Central de Días Comerciales (commercial_calendar.py).
    """
    init_raw = record.get("fecha_inicio_facturacion") or record.get("fecha_inicio_servicio")
    end_raw = record.get("fecha_final_facturacion") or record.get("fecha_final_servicio")
    novedad_tecn_raw = record.get("novedad", "")

    if not init_raw:
        return ["OTRO"]

    # Coerción segura de datetime a date
    init_date: datetime.date = init_raw.date() if isinstance(init_raw, datetime.datetime) else init_raw
    end_date: datetime.date | None = end_raw.date() if isinstance(end_raw, datetime.datetime) else end_raw

    if not isinstance(init_date, datetime.date):
        return ["OTRO"]

    novedad_norm = normalize_name(str(novedad_tecn_raw or ""))

    is_start_first = init_date.day == 1
    is_end_full = end_date is None or is_last_calendar_day(end_date)

    if is_start_first and is_end_full:
        return ["MES_COMPLETO"]

    is_start_mid = init_date.day >= 2 and not is_last_calendar_day(init_date)
    is_end_early = end_date is not None and not is_last_calendar_day(end_date)
    is_canc_nov = "CANCELACION" in novedad_norm or "CANCELACI" in novedad_norm
    is_vigente = "VIGENTE" in novedad_norm

    novedades = []

    # Activación (RN-06): inicia del día 2 en adelante sin ser el último día del mes
    if is_start_mid and (is_end_full or is_vigente or (is_end_early and is_canc_nov)):
        novedades.append("ACTIVACION")

    # Cancelación (RN-07): finaliza antes del último día del mes y la novedad corresponde a Cancelación
    if is_end_early and is_canc_nov:
        novedades.append("CANCELACION")

    return novedades if novedades else ["OTRO"]



def classify_novedad(record: dict) -> str:
    """
    Clasifica la novedad principal de un registro.
    Retorna la primera novedad clasificada por classify_novedades.
    """
    novedades = classify_novedades(record)
    return novedades[0] if novedades else "OTRO"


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


from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class MovementRecord:
    """
    Contrato estandarizado institucional de movimiento derivado del BackUp JD Actual (Fase 4).
    Representa de manera inmutable y determinística cada evento de activación o cancelación
    evaluado para la conciliación.
    """
    marquilla: str
    nombre_tenedor: str
    tipo_novedad: str                # "ACTIVACION" | "CANCELACION" | "PARTIAL_PERIOD"
    fecha_original: datetime.date | None
    mes_periodo: str                 # "PREV" | "CURR"
    dia_original: int | None         # 1..31
    dia_comercial: int               # 1..30
    infraestructura: str
    proveedor: str                   # Nombre de proveedor normalizado o ProviderEnum.value
    valor_monetario: float           # Impacto monetario liquidado en COP
    dias_impactados: int             # Días activos facturados o días inactivos sin facturar
    source: str = "BACKUP_JD_CURRENT"
    contributes_to_calculation: bool = True
    motivo_calculo: str = ""
    extra_info: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "marquilla": self.marquilla,
            "nombre_tenedor": self.nombre_tenedor,
            "tipo_novedad": self.tipo_novedad,
            "fecha_original": str(self.fecha_original) if self.fecha_original else None,
            "mes_periodo": self.mes_periodo,
            "dia_original": self.dia_original,
            "dia_comercial": self.dia_comercial,
            "infraestructura": self.infraestructura,
            "proveedor": self.proveedor,
            "valor_monetario": self.valor_monetario,
            "dias_impactados": self.dias_impactados,
            "source": self.source,
            "contributes_to_calculation": self.contributes_to_calculation,
            "motivo_calculo": self.motivo_calculo,
            "extra_info": self.extra_info
        }

