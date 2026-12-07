import re

_UNITS = (("g", 1024 ** 3), ("m", 1024 ** 2), ("k", 1024))
_SIZE = re.compile(r"([0-9]+)([gmk])")


def parse_size(text: str) -> int:
    match = _SIZE.fullmatch(text)
    if not match:
        raise ValueError(f"bad size: {text!r}")
    return int(match[1]) * dict(_UNITS)[match[2]]
