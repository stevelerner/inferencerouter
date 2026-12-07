import re


def record(store, user, amount, currency="USD"):
    if amount <= 0:
        raise ValueError("amount must be positive")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError(f"bad currency: {currency!r}")
    store.add(user, amount, currency)
