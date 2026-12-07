from . import pricing
from .catalog import PRICES


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def row(label, text):
    return label.ljust(20) + text.rjust(10)


def render(cart, rate):
    lines = [row(f"{sku} x{qty}", money(PRICES[sku] * qty)) for sku, qty in sorted(cart.lines.items())]
    sub, off = pricing.subtotal(cart), pricing.discount(cart)
    lines.append(row("Subtotal", money(sub)))
    if off:
        lines.append(row(f"Discount {cart.code.code}", "-" + money(off)))
    lines += [row("Tax", money(pricing.tax(sub - off, rate))), row("Total", money(pricing.total(cart, rate)))]
    return "\n".join(lines)
