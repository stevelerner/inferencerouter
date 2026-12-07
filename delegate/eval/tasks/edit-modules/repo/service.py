def record(store, user, amount):
    if amount <= 0:
        raise ValueError("amount must be positive")
    store.add(user, amount)
