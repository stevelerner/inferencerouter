def totals(store, currency=None):
    """Total amount per user and currency."""
    out = {}
    for row in store.rows():
        per = out.setdefault(row["user"], {})
        per[row["currency"]] = per.get(row["currency"], 0) + row["amount"]
    if currency is None:
        return out
    return {user: per[currency] for user, per in out.items() if currency in per}
