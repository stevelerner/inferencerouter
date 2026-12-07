from .catalog import PRICES
from .errors import ShopError

__all__ = ["Cart", "ShopError"]


class Cart:
    def __init__(self):
        self.lines = {}                       # sku -> qty
        self.code = None

    def add(self, sku, qty):
        if sku not in PRICES:
            raise ShopError(f"unknown item {sku}")
        if qty <= 0:
            raise ShopError("qty must be positive")
        self.lines[sku] = self.lines.get(sku, 0) + qty

    def apply_code(self, text, codes, today):
        if self.code is not None:
            raise ShopError("a code is already applied")
        code = codes.get(text.strip().upper())
        if code is None:
            raise ShopError(f"unknown code {text.strip()}")
        if code.expires is not None and code.expires < today:
            raise ShopError(f"code {code.code} expired")
        self.code = code
