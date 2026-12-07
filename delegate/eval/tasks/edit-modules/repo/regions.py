import re

_CODE = re.compile(r"[A-Z]{2}")


def check_region(code):
    if not _CODE.fullmatch(code):
        raise ValueError(f"bad region: {code!r}")
    return code
