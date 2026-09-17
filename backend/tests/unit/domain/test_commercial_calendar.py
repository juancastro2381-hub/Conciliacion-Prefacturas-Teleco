import datetime
import pytest
from src.domain.services.commercial_calendar import (
    COMMERCIAL_DAYS_PER_MONTH,
    get_month_last_calendar_day,
    is_last_calendar_day,
    to_commercial_day,
    normalize_dias_facturacion,
    calculate_activation_billed_days,
    calculate_cancellation_unbilled_days
)


def test_last_calendar_days():
    # February 2026 (non-leap year, 28 days)
    assert get_month_last_calendar_day(2026, 2) == 28
    assert is_last_calendar_day(datetime.date(2026, 2, 28)) is True
    assert is_last_calendar_day(datetime.date(2026, 2, 27)) is False

    # February 2028 (leap year, 29 days)
    assert get_month_last_calendar_day(2028, 2) == 29
    assert is_last_calendar_day(datetime.date(2028, 2, 29)) is True
    assert is_last_calendar_day(datetime.date(2028, 2, 28)) is False

    # January (31 days)
    assert get_month_last_calendar_day(2026, 1) == 31
    assert is_last_calendar_day(datetime.date(2026, 1, 31)) is True
    assert is_last_calendar_day(datetime.date(2026, 1, 30)) is True  # Day >= 30 is mapped to last commercial day

    # April (30 days)
    assert get_month_last_calendar_day(2026, 4) == 30
    assert is_last_calendar_day(datetime.date(2026, 4, 30)) is True


def test_to_commercial_day():
    # Last calendar days map to commercial day 30
    assert to_commercial_day(datetime.date(2026, 2, 28)) == 30
    assert to_commercial_day(datetime.date(2028, 2, 29)) == 30
    assert to_commercial_day(datetime.date(2026, 1, 31)) == 30
    assert to_commercial_day(datetime.date(2026, 4, 30)) == 30

    # Intermediate days
    assert to_commercial_day(datetime.date(2026, 2, 1)) == 1
    assert to_commercial_day(datetime.date(2026, 2, 14)) == 14
    assert to_commercial_day(datetime.date(2026, 2, 27)) == 27


def test_activation_billed_days():
    # Activation on last commercial day (Feb 28, Jan 31, Apr 30) -> 0 active billing days
    assert calculate_activation_billed_days(datetime.date(2026, 2, 28)) == 0
    assert calculate_activation_billed_days(datetime.date(2028, 2, 29)) == 0
    assert calculate_activation_billed_days(datetime.date(2026, 1, 31)) == 0

    # Activation on Day 1 -> 30 active billing days (Full month)
    assert calculate_activation_billed_days(datetime.date(2026, 2, 1)) == 30

    # Activation on Day 10 -> 20 active billing days (30 - 10)
    assert calculate_activation_billed_days(datetime.date(2026, 2, 10)) == 20


def test_cancellation_unbilled_days():
    # Cancellation on last commercial day (Feb 28, Jan 31, Apr 30) -> 0 unbilled days (full 30 days active)
    assert calculate_cancellation_unbilled_days(datetime.date(2026, 2, 28)) == 0
    assert calculate_cancellation_unbilled_days(datetime.date(2028, 2, 29)) == 0
    assert calculate_cancellation_unbilled_days(datetime.date(2026, 1, 31)) == 0

    # Cancellation on Day 16 -> 14 unbilled inactive days (30 - 16)
    assert calculate_cancellation_unbilled_days(datetime.date(2026, 2, 16)) == 14


def test_normalize_dias_facturacion():
    assert normalize_dias_facturacion(28) == 30
    assert normalize_dias_facturacion(29) == 30
    assert normalize_dias_facturacion(31) == 30
    assert normalize_dias_facturacion(30) == 30
    assert normalize_dias_facturacion(15) == 15
