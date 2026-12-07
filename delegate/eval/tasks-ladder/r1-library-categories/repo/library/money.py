"""Amounts are integer cents everywhere; these helpers turn them into text and back."""
import re

from .errors import LibraryError


def fmt_money(cents):
    """1234 -> "12.34", -5 -> "-0.05"."""
    sign, c = ("-", -cents) if cents < 0 else ("", cents)
    return f"{sign}{c // 100}.{c % 100:02d}"


def parse_money(text):
    """"12.34" or "12" -> cents. No signs, at most two decimals, ASCII digits only."""
    m = re.fullmatch(r"([0-9]+)(?:\.([0-9]{1,2}))?", text.strip()) if isinstance(text, str) else None
    if not m:
        raise LibraryError(f"bad amount {text!r}")
    return int(m.group(1)) * 100 + int((m.group(2) or "0").ljust(2, "0"))
