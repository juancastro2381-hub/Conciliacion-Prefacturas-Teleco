"""
Servicio Central de Días Comerciales para el Motor de Conciliación.
Establece y estandariza la lógica de meses comerciales (30 días/mes)
para todos los módulos del sistema (clasificación, motor de cálculo, parsers y reportes).
"""
import calendar
import datetime

COMMERCIAL_DAYS_PER_MONTH = 30


def get_month_last_calendar_day(year: int, month: int) -> int:
    """Retorna el último día calendario de un mes (28/29 para Feb, 31 para Enero, 30 para Abril, etc.)."""
    return calendar.monthrange(year, month)[1]


def is_last_calendar_day(dt: datetime.date | None) -> bool:
    """Indica si una fecha corresponde al último día calendario del mes o a un día >= 30."""
    if not dt:
        return False
    last_day = get_month_last_calendar_day(dt.year, dt.month)
    return dt.day == last_day or dt.day >= 30


def to_commercial_day(dt: datetime.date | None) -> int:
    """
    Mapea cualquier fecha calendario a su día comercial equivalente (1..30).
    - Si es el último día del mes (ej. 28/02, 29/02, 31/01, 30/04) o día >= 30: retorna 30.
    - Para cualquier otro día: retorna dt.day.
    """
    if not dt:
        return 1
    if is_last_calendar_day(dt):
        return COMMERCIAL_DAYS_PER_MONTH
    return dt.day


def normalize_dias_facturacion(
    dias_raw: int | float | None,
    dt_start: datetime.date | None = None,
    dt_end: datetime.date | None = None
) -> int:
    """
    Normaliza los días facturados a días comerciales.
    Si se facturó un mes completo (ej. 28 días en Feb, 31 días en Enero, o dias_raw en (28, 29, 31)):
    lo convierte automáticamente a 30 días comerciales.
    """
    if dias_raw is None:
        return COMMERCIAL_DAYS_PER_MONTH

    dias_int = int(round(float(dias_raw)))

    # Si la fecha abarca del día 1 al último día calendario del mes
    if dt_start and dt_end:
        if dt_start.day == 1 and is_last_calendar_day(dt_end):
            return COMMERCIAL_DAYS_PER_MONTH

    # Días calendario de mes completo (28, 29, 30, 31) -> 30 días comerciales
    if dias_int in (28, 29, 30, 31):
        return COMMERCIAL_DAYS_PER_MONTH

    return dias_int


def calculate_activation_billed_days(
    init_date: datetime.date | None,
    dias_backup: int | None = None
) -> int:
    """
    Calcula los días activos facturables comerciales para una ACTIVACIÓN en el mes actual.
    - Si la activación ocurrió en el último día comercial (ej. 28/02, 29/02, 31/01, 30/04):
      el día comercial es 30, por lo que le corresponden 0 días facturables en ese mes ($0.00).
    - Si la activación ocurrió en el día comercial d (1..29): le corresponden 30 - d días facturables.
      (ej. d=1 -> 30 días facturables).
    """
    if not init_date:
        if dias_backup is not None:
            return normalize_dias_facturacion(dias_backup)
        return COMMERCIAL_DAYS_PER_MONTH

    comm_day = to_commercial_day(init_date)
    if comm_day == 30:
        return 0
    if comm_day == 1:
        return COMMERCIAL_DAYS_PER_MONTH
    return COMMERCIAL_DAYS_PER_MONTH - comm_day


def calculate_cancellation_unbilled_days(
    end_date: datetime.date | None,
    dias_backup: int | None = None
) -> int:
    """
    Calcula los días inactivos sin facturar para una CANCELACIÓN en el mes actual.
    - Si la cancelación ocurrió en el último día comercial del mes (ej. 28/02, 29/02, 31/01, 30/04):
      el servicio estuvo activo los 30 días comerciales completos, por lo que días sin facturar = 0.
    - Si la cancelación ocurrió en el día comercial d (1..29): días sin facturar = 30 - d.
    """
    if not end_date:
        if dias_backup is not None:
            dias_norm = normalize_dias_facturacion(dias_backup)
            return COMMERCIAL_DAYS_PER_MONTH - dias_norm
        return 0

    comm_day = to_commercial_day(end_date)
    if comm_day == 30:
        return 0
    return COMMERCIAL_DAYS_PER_MONTH - comm_day


from dataclasses import dataclass, field

@dataclass(frozen=True)
class CommercialCalendarNormalizationRecord:
    """Registro semántico inmutable de normalización de días comerciales por novedad."""
    marquilla: str
    tipo_novedad: str                # "ACTIVACION" | "CANCELACION" | "PARTIAL_PERIOD"
    fecha_original: datetime.date | None
    dia_original: int | None         # Ej: 28, 29, 31, 14
    dia_comercial_resultante: int    # 1..30
    dias_impactados: int             # Días activos asignados o días sin facturar
    motivo_normalizacion: str        # Explicación semántica generada por el Servicio Central
    es_transformacion_efectiva: bool = False  # True si dia_original != dia_comercial_resultante
    es_normalizacion_comercial: bool = True   # True únicamente cuando aplicó regla comercial especial (Feb 28/29, día 31, etc.)


@dataclass(frozen=True)
class CommercialCalendarEvidence:
    """Contenedor semántico inmutable de evidencia de calendario comercial para una infraestructura."""
    normalizaciones: list[CommercialCalendarNormalizationRecord] = field(default_factory=list)


def format_commercial_calendar_motive(
    tipo_novedad: str,
    dt: datetime.date | None,
    dia_orig: int | None,
    comm_day: int,
    dias_impactados: int
) -> tuple[str, bool]:
    """
    Genera el motivo semántico de negocio para auditoría de R-001 y determina si
    realmente aplicó una regla comercial especial (Normalizados).
    
    Reglas especiales de Calendario Comercial:
    - Último día de Febrero (28 o 29) -> Día Comercial 30.
    - Día 31 de cualquier mes -> Día Comercial 30.
    - Cualquier otra excepción de calendario donde dia_orig != comm_day.
    """
    if not dt or dia_orig is None:
        return f"Sin fecha explícita (Día {comm_day})", False

    # 1. Cierre / inicio en el último día de Febrero (día 28 o 29)
    if dt.month == 2 and is_last_calendar_day(dt):
        if tipo_novedad == "CANCELACION":
            motivo = f"Cierre comercial del mes ({dia_orig} Feb → Día Comercial {comm_day})"
        else:
            motivo = f"Inicio comercial del mes ({dia_orig} Feb → Día Comercial {comm_day})"
        return motivo, True

    # 2. Día 31 de cualquier mes de 31 días
    if dia_orig == 31:
        if tipo_novedad == "CANCELACION":
            motivo = f"Cierre comercial del mes (Día 31 → Día Comercial 30)"
        else:
            motivo = f"Inicio comercial del mes (Día 31 → Día Comercial 30)"
        return motivo, True

    # 3. Cualquier otra transformación especial donde dia_orig != comm_day
    if dia_orig != comm_day:
        motivo = f"Normalización comercial (Día {dia_orig} → Día Comercial {comm_day})"
        return motivo, True

    # 4. Caso coincidencia natural donde dia_orig == comm_day
    motivo = f"Coincidencia natural (Día {dia_orig} = Día Comercial {comm_day})"
    return motivo, False
