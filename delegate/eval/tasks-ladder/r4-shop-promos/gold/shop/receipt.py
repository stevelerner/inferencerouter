from . import pricing
from .catalog import PRICES


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def row(label, text):
    return label.ljust(20) + text.rjust(10)


def render(cart, rate, promos=None):
    lines = [row(f"{sku} x{qty}", money(PRICES[sku] * qty)) for sku, qty in sorted(cart.lines.items())]
    _, applied = pricing.promotions(cart, promos)
    by_name = {p.name: p for p in promos or []}
    for name in sorted(applied):
        lines.append(row(f"{name} x{applied[name]}", "-" + money(by_name[name].saving * applied[name])))
    sub, off = pricing.net_subtotal(cart, promos), pricing.discount(cart, promos)
    lines.append(row("Subtotal", money(sub)))
    if off:
        lines.append(row(f"Discount {cart.code.code}", "-" + money(off)))
    lines += [row("Tax", money(pricing.tax(sub - off, rate))), row("Total", money(pricing.total(cart, rate, promos)))]
    return "\n".join(lines)
