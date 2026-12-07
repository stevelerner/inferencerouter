from .money import Money

CURRENCY = "USD"
PRICES = {sku: Money(c, CURRENCY) for sku, c in {"apple": 120, "pear": 95, "melon": 450, "grapes": 399}.items()}
