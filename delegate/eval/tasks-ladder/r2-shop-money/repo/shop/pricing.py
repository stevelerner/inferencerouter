from decimal import ROUND_HALF_UP, Decimal

from .catalog import PRICES


def subtotal(cart):
    return sum(PRICES[sku] * qty for sku, qty in cart.lines.items())


def tax(amount, rate):
    """Tax in cents on amount (cents) at rate percent (e.g. "8.25"), rounded half up to a whole cent."""
    return int((Decimal(amount) * Decimal(str(rate)) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def discount(cart):
    code, sub = getattr(cart, "code", None), subtotal(cart)
    if code is None or sub < code.min_subtotal:
        return 0
    if code.kind == "percent":
        return int((Decimal(sub) * code.value / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return min(code.value, sub)


def total(cart, rate):
    net = subtotal(cart) - discount(cart)
    return net + tax(net, rate)
