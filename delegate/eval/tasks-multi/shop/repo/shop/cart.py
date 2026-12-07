from .catalog import PRICES


class ShopError(ValueError):
    pass


class Cart:
    def __init__(self):
        self.lines = {}                       # sku -> qty

    def add(self, sku, qty):
        if sku not in PRICES:
            raise ShopError(f"unknown item {sku}")
        if qty <= 0:
            raise ShopError("qty must be positive")
        self.lines[sku] = self.lines.get(sku, 0) + qty
