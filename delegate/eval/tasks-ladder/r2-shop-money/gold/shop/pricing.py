from .catalog import CURRENCY, PRICES
from .money import Money


def subtotal(cart):
    return sum((PRICES[sku] * qty for sku, qty in cart.lines.items()), Money.zero(CURRENCY))


def tax(amount, rate):
    """Tax on amount (Money) at rate percent (e.g. "8.25"), rounded half up to a whole cent."""
    return amount.percent(rate)


def discount(cart):
    code, sub = getattr(cart, "code", None), subtotal(cart)
    if code is None or sub < code.min_subtotal:
        return Money.zero(CURRENCY)
    if code.kind == "percent":
        return sub.percent(code.value)
    return min(code.value, sub)


def total(cart, rate):
    net = subtotal(cart) - discount(cart)
    return net + tax(net, rate)
