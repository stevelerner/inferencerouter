import datetime
import json
from dataclasses import dataclass
from pathlib import Path

from .cart import ShopError


@dataclass
class Code:
    code: str
    kind: str                 # "percent" or "fixed"
    value: int                # percent 1-100, or cents > 0
    min_subtotal: int = 0     # cents
    expires: datetime.date | None = None


def load_codes(path):
    codes = {}
    for row in json.loads(Path(path).read_text()):
        kind, value = row.get("kind"), row.get("value")
        if kind not in ("percent", "fixed") or not isinstance(value, int) or isinstance(value, bool):
            raise ShopError(f"bad code {row.get('code')}")
        if (kind == "percent" and not 1 <= value <= 100) or (kind == "fixed" and value <= 0):
            raise ShopError(f"bad code {row.get('code')}")
        code = Code(row["code"].upper(), kind, value, row.get("min_subtotal", 0),
                    datetime.date.fromisoformat(row["expires"]) if row.get("expires") else None)
        if code.code in codes:
            raise ShopError(f"duplicate code {code.code}")
        codes[code.code] = code
    return codes
