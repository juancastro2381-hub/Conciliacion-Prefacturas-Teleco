"""
PeriodGovernance — Reglas autoritativas de dominio para fechas, períodos consecutivos y unicidad activa.
Sin dependencias de ORM, FastAPI ni Pydantic.
"""
from datetime import date

MIN_SUPPORTED_PERIOD_YEAR = 2020


class PeriodValidationError(ValueError):
    """Error de dominio cuando el período solicitado viola reglas de gobernanza temporal."""


class DuplicateActiveComparisonError(Exception):
    """Error de dominio cuando ya existe una comparación activa para el mismo proveedor y período."""

    def __init__(
        self,
        *,
        existing_comparison_id: str,
        provider: str,
        month_previous: date,
        month_current: date,
        existing_status: str,
        existing_name: str,
    ) -> None:
        self.existing_comparison_id = existing_comparison_id
        self.provider = provider
        self.month_previous = month_previous
        self.month_current = month_current
        self.existing_status = existing_status
        self.existing_name = existing_name
        super().__init__(
            f"Ya existe una comparación activa para {provider} en el período "
            f"{month_previous.strftime('%Y-%m')} → {month_current.strftime('%Y-%m')} "
            f"(ID: {existing_comparison_id}, estado: {existing_status})."
        )


def current_billing_month_start(reference_today: date | None = None) -> date:
    """Retorna el primer día del mes calendario actual."""
    today = reference_today or date.today()
    return date(today.year, today.month, 1)


def derive_previous_month(month_current: date) -> date:
    """
    Deriva el primer día del mes calendario inmediatamente anterior a month_current.
    Maneja cruces de año (Enero YYYY → Diciembre YYYY-1) y años bisiestos sin ambigüedad.
    """
    if not isinstance(month_current, date):
        raise PeriodValidationError("month_current debe ser una fecha válida.")
    if month_current.day != 1:
        raise PeriodValidationError(
            "month_current debe corresponder al día 1 del mes (formato YYYY-MM-01)."
        )
    if month_current.month == 1:
        return date(month_current.year - 1, 12, 1)
    return date(month_current.year, month_current.month - 1, 1)


def is_annual_crossover(month_previous: date, month_current: date) -> bool:
    """Retorna True únicamente si es cruce consecutivo Diciembre YYYY → Enero YYYY+1."""
    return (
        month_previous.month == 12
        and month_current.month == 1
        and month_current.year == month_previous.year + 1
    )


def validate_comparison_period(
    month_previous: date,
    month_current: date,
    *,
    reference_today: date | None = None,
) -> None:
    """
    Valida todas las invariantes de período para crear una comparación:
    1. Ambas fechas deben ser día 1 del mes.
    2. Año mínimo soportado (>= MIN_SUPPORTED_PERIOD_YEAR).
    3. Prohibido crear períodos futuros (month_current > mes actual en curso).
    4. Prohibido período invertido o igual (month_previous >= month_current).
    5. Meses estrictamente consecutivos (month_previous == mes inmediatamente anterior a month_current).
    """
    if not isinstance(month_previous, date) or not isinstance(month_current, date):
        raise PeriodValidationError("Las fechas del período deben ser válidas.")

    if month_previous.day != 1 or month_current.day != 1:
        raise PeriodValidationError(
            "Las fechas month_previous y month_current deben corresponder exactamente al día 1 del mes (YYYY-MM-01)."
        )

    if (
        month_previous.year < MIN_SUPPORTED_PERIOD_YEAR
        or month_current.year < MIN_SUPPORTED_PERIOD_YEAR
    ):
        raise PeriodValidationError(
            f"El año del período debe ser igual o posterior a {MIN_SUPPORTED_PERIOD_YEAR}."
        )

    max_month_start = current_billing_month_start(reference_today)
    if month_current > max_month_start:
        raise PeriodValidationError(
            f"No se permiten períodos futuros ({month_current.strftime('%Y-%m')} > {max_month_start.strftime('%Y-%m')})."
        )

    if month_previous >= month_current:
        raise PeriodValidationError(
            "month_previous debe ser cronológicamente anterior a month_current."
        )

    expected_previous = derive_previous_month(month_current)
    if month_previous != expected_previous:
        raise PeriodValidationError(
            f"El período debe corresponder a meses calendario consecutivos: "
            f"para {month_current.strftime('%Y-%m')}, month_previous debe ser {expected_previous.strftime('%Y-%m-01')}."
        )
