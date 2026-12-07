import datetime
import json
from dataclasses import dataclass
from pathlib import Path

from .catalog import CURRENCY
from .errors import ShopError
from .money import Money


@dataclass
class Code:
    code: str
    kind: str                                   # "percent" or "fixed"
    value: object                               # percent: int 1-100; fixed: Money > 0
    min_subtotal: Money = Money(0, CURRENCY)
    expires: datetime.date | None = None


def load_codes(path):
    codes = {}
    for row in json.loads(Path(path).read_text()):
        kind, value = row.get("kind"), row.get("value")
        if kind not in ("percent", "fixed") or not isinstance(value, int) or isinstance(value, bool):
            raise ShopError(f"bad code {row.get('code')}")
        if (kind == "percent" and not 1 <= value <= 100) or (kind == "fixed" and value <= 0):
            raise ShopError(f"bad code {row.get('code')}")
        code = Code(row["code"].upper(), kind, value if kind == "percent" else Money(value, CURRENCY),
                    Money(row.get("min_subtotal", 0), CURRENCY),
                    datetime.date.fromisoformat(row["expires"]) if row.get("expires") else None)
        if code.code in codes:
            raise ShopError(f"duplicate code {code.code}")
        codes[code.code] = code
    return codes
