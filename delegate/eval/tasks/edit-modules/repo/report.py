def totals(store):
    """Total amount per user."""
    out = {}
    for row in store.rows():
        out[row["user"]] = out.get(row["user"], 0) + row["amount"]
    return out
