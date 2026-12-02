"""Hospital dates. The clock counts hours from midnight on Day 0, Saturday 3 October 2026, so the live saved point (day 60) is Wednesday 2 December 2026."""

from __future__ import annotations

from datetime import date, datetime, timedelta

EPOCH = date(2026, 10, 3)
_START = datetime(EPOCH.year, EPOCH.month, EPOCH.day)
# Fixed English names, so labels do not change with the computer's language
_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _at(hour: int) -> datetime:
    return _START + timedelta(hours=int(hour))


def now_hour() -> int:
    """The hospital hour that matches the present moment. The clock never runs past it."""
    return max(0, int((datetime.now() - _START).total_seconds() // 3600))


def clock_label(hour: int) -> str:
    """For example "Wed 2 Dec 2026, 14:00"."""
    t = _at(hour)
    return f"{_DAYS[t.weekday()]} {t.day} {_MONTHS[t.month - 1]} {t.year}, {t.hour:02d}:00"


def date_label(day: int) -> str:
    """For example "2 Dec"."""
    t = _at(int(day) * 24)
    return f"{t.day} {_MONTHS[t.month - 1]}"


def into_window(hour: int, start: int, end: int) -> int:
    """The same hour if it falls in [start, end) of its day, otherwise the next start."""
    hour = int(hour)
    day, h = divmod(hour, 24)
    if start <= h < end:
        return hour
    return (day if h < start else day + 1) * 24 + start
