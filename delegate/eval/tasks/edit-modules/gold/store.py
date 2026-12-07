class Store:
    def __init__(self):
        self._rows = []

    def add(self, user, amount, currency="USD"):
        self._rows.append({"user": user, "amount": amount, "currency": currency})

    def rows(self):
        return list(self._rows)
