"""Date helpers. Dates are datetime.date everywhere inside the library and text only at the edges (files, CLI)."""
import datetime
import re

from .errors import LibraryError

ONE_DAY = datetime.timedelta(days=1)


def parse_date(text):
    """Strict YYYY-MM-DD with ASCII digits and nothing around it; must be a real calendar day."""
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise LibraryError(f"bad date {text!r}: use YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise LibraryError(f"bad date {text!r}: no such day") from None


def fmt(day):
    """Date as YYYY-MM-DD, or "-" for None."""
    return day.isoformat() if day else "-"


def add_days(day, n):
    return day + n * ONE_DAY


def days_between(start, end):
    """Whole days from start to end (negative when end is earlier)."""
    return (end - start).days


def to_json(day):
    return day.isoformat() if day else None


def from_json(text):
    return datetime.date.fromisoformat(text) if text else None


def month_key(day):
    """"YYYY-MM" for grouping by month."""
    return f"{day.year:04d}-{day.month:02d}"
