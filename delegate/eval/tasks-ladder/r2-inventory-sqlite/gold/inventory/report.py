def stock_report(store):
    lines = [f"{'SKU':<8}{'NAME':<20}{'ON HAND':>8}{'RESERVED':>9}{'AVAILABLE':>10}"]
    for item in sorted(store.items.values(), key=lambda i: i.sku):
        lines.append(f"{item.sku:<8}{item.name:<20}{item.on_hand:>8}{sum(item.reserved.values()):>9}{item.available:>10}")
    return "\n".join(lines)


def history(store, sku):
    """One line per movement of sku, oldest first: kind left-aligned in 8, qty right-aligned in 6, then two spaces and
    the order id when there is one."""
    from .service import StockError
    if sku not in store.items:
        raise StockError(f"unknown sku {sku}")
    return "\n".join(f"{kind:<8}{qty:>6}" + (f"  {order}" if order else "") for kind, _, qty, order in store.movements(sku))
