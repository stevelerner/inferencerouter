import re

AMOUNT = re.compile(r"(-?)(0|[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*)(?:\.([0-9]{1,2}))?")


def parse_amount(text):
    match = AMOUNT.fullmatch(text) if isinstance(text, str) else None
    if not match:
        raise ValueError(f"bad amount: {text!r}")
    cents = int(match[2].replace(",", "")) * 100 + int((match[3] or "").ljust(2, "0"))
    if match[1] and not cents:
        raise ValueError("negative zero")
    return -cents if match[1] else cents


def format_amount(cents):
    if type(cents) is not int:
        raise ValueError("cents must be an int")
    whole, part = divmod(abs(cents), 100)
    return f"{'-' if cents < 0 else ''}{whole:,}.{part:02d}"


def split(cents, parts):
    if type(parts) is not int or parts < 1:
        raise ValueError("parts must be a positive int")
    base, extra = divmod(abs(cents), parts)
    sign = -1 if cents < 0 else 1
    return [sign * (base + (i < extra)) for i in range(parts)]
