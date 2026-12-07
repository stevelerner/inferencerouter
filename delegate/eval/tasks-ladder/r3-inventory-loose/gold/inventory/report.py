def stock_report(store):
    lines = [f"{'SKU':<8}{'NAME':<20}{'ON HAND':>8}{'RESERVED':>9}{'AVAILABLE':>10}"]
    for item in sorted(store.items.values(), key=lambda i: i.sku):
        lines.append(f"{item.sku:<8}{item.name:<20}{item.on_hand:>8}{sum(item.reserved.values()):>9}{item.available:>10}")
    return "\n".join(lines)
