from decimal import ROUND_HALF_UP, Decimal

from .catalog import PRICES


def subtotal(cart):
    return sum(PRICES[sku] * qty for sku, qty in cart.lines.items())


def tax(amount, rate):
    """Tax in cents on amount (cents) at rate percent (e.g. "8.25"), rounded half up to a whole cent."""
    return int((Decimal(amount) * Decimal(str(rate)) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def promotions(cart, promos=None):
    """(saving in cents, {promo name: times}) for the best use of promos on the cart; (0, {}) without promos."""
    from .promos import best
    return best(dict(cart.lines), promos) if promos else (0, {})


def net_subtotal(cart, promos=None):
    return subtotal(cart) - promotions(cart, promos)[0]


def discount(cart, promos=None):
    code, sub = getattr(cart, "code", None), net_subtotal(cart, promos)
    if code is None or sub < code.min_subtotal:
        return 0
    if code.kind == "percent":
        return int((Decimal(sub) * code.value / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return min(code.value, sub)


def total(cart, rate, promos=None):
    net = net_subtotal(cart, promos) - discount(cart, promos)
    return net + tax(net, rate)
