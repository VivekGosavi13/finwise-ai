"""Shared date and money helpers. All money is Decimal; never float."""
import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")


def q(value):
    """Quantize to 2dp using banker-safe half-up rounding."""
    return Decimal(value or 0).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def pct(part, whole):
    """Percentage rounded to 1dp, or None when whole is zero."""
    whole = Decimal(whole or 0)
    if whole == 0:
        return None
    return float((Decimal(part or 0) / whole * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def add_months(d, n):
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def month_start(d):
    return d.replace(day=1)


def month_end(d):
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def parse_month(value, default=None):
    """Parse 'YYYY-MM' (or 'YYYY-MM-DD') into the first day of that month."""
    if not value:
        return default
    try:
        parts = str(value).split("-")
        return date(int(parts[0]), int(parts[1]), 1)
    except (ValueError, IndexError):
        raise ValueError("Month must be in YYYY-MM format.")


def resolve_range(period, today, anchor=None, start=None, end=None):
    """Return inclusive (start, end) for month|quarter|year|last_30|all|custom."""
    ref = anchor or today
    if period == "quarter":
        qs = date(ref.year, 3 * ((ref.month - 1) // 3) + 1, 1)
        return qs, month_end(add_months(qs, 2))
    if period == "year":
        return date(ref.year, 1, 1), date(ref.year, 12, 31)
    if period == "last_30":
        return today - timedelta(days=29), today
    if period == "all":
        return date(1990, 1, 1), date(2100, 12, 31)
    if period == "custom":
        if not start or not end:
            raise ValueError("Custom range needs start and end dates.")
        if start > end:
            raise ValueError("Start date must be on or before end date.")
        return start, end
    return month_start(ref), month_end(ref)
