import re

_UNITS = (("d", 86400), ("h", 3600), ("m", 60), ("s", 1))
_RE = re.compile("".join(rf"(?:([0-9]+){u})?" for u, _ in _UNITS))


def parse_duration(text):
    m = _RE.fullmatch(text)
    if not m or not any(m.groups()):
        raise ValueError(f"bad duration: {text!r}")
    return sum(int(v) * n for v, (_, n) in zip(m.groups(), _UNITS) if v)


def format_duration(seconds):
    if seconds < 0:
        raise ValueError("negative duration")
    out = ""
    for unit, size in _UNITS:
        value, seconds = divmod(seconds, size)
        if value:
            out += f"{value}{unit}"
    return out or "0s"
