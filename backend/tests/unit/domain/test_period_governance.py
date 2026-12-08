"""
Tests unitarios para period_governance.py (Fase A — Gobernanza de fechas y períodos).
"""
from datetime import date
import pytest

from src.domain.services.period_governance import (
    MIN_SUPPORTED_PERIOD_YEAR,
    current_billing_month_start,
    derive_previous_month,
    is_annual_crossover,
    validate_comparison_period,
    PeriodValidationError,
)


def test_derive_previous_month_consecutive_and_crossover():
    # Cruce de año Enero -> Diciembre anterior
    assert derive_previous_month(date(2026, 1, 1)) == date(2025, 12, 1)
    assert derive_previous_month(date(2025, 1, 1)) == date(2024, 12, 1)

    # Año bisiesto (2024) y no bisiesto (2026) Febrero <-> Marzo
    assert derive_previous_month(date(2024, 3, 1)) == date(2024, 2, 1)
    assert derive_previous_month(date(2026, 3, 1)) == date(2026, 2, 1)

    # Meses regulares
    assert derive_previous_month(date(2026, 8, 1)) == date(2026, 7, 1)
    assert derive_previous_month(date(2026, 12, 1)) == date(2026, 11, 1)


def test_derive_previous_month_rejects_non_first_day():
    with pytest.raises(PeriodValidationError):
        derive_previous_month(date(2026, 4, 15))


def test_is_annual_crossover_requires_consecutive_year_rollover():
    assert is_annual_crossover(date(2025, 12, 1), date(2026, 1, 1)) is True
    # Dec 2024 -> Jan 2026 NO es cruce consecutivo
    assert is_annual_crossover(date(2024, 12, 1), date(2026, 1, 1)) is False
    assert is_annual_crossover(date(2026, 1, 1), date(2026, 2, 1)) is False


def test_validate_comparison_period_accepts_valid_periods():
    ref_today = date(2026, 12, 7)
    validate_comparison_period(date(2024, 2, 1), date(2024, 3, 1), reference_today=ref_today)
    validate_comparison_period(date(2025, 12, 1), date(2026, 1, 1), reference_today=ref_today)
    validate_comparison_period(date(2026, 11, 1), date(2026, 12, 1), reference_today=ref_today)


@pytest.mark.parametrize(
    "prev_dt,curr_dt,expected_substr",
    [
        (date(2026, 3, 2), date(2026, 4, 1), "día 1"),
        (date(2026, 3, 1), date(2026, 4, 30), "día 1"),
        (date(2019, 12, 1), date(2020, 1, 1), str(MIN_SUPPORTED_PERIOD_YEAR)),
        (date(2026, 12, 1), date(2027, 1, 1), "futuros"),
        (date(2027, 4, 1), date(2027, 5, 1), "futuros"),
        (date(2026, 4, 1), date(2026, 3, 1), "anterior"),
        (date(2026, 4, 1), date(2026, 4, 1), "anterior"),
        (date(2025, 4, 1), date(2026, 3, 1), "consecutivos"),
        (date(2024, 12, 1), date(2026, 1, 1), "consecutivos"),
    ],
)
def test_validate_comparison_period_rejects_invalid_ranges(prev_dt, curr_dt, expected_substr):
    ref_today = date(2026, 12, 7)
    with pytest.raises(PeriodValidationError) as exc_info:
        validate_comparison_period(prev_dt, curr_dt, reference_today=ref_today)
    assert expected_substr.lower() in str(exc_info.value).lower()


def test_current_billing_month_start():
    assert current_billing_month_start(date(2026, 2, 28)) == date(2026, 2, 1)
    assert current_billing_month_start(date(2024, 2, 29)) == date(2024, 2, 1)
