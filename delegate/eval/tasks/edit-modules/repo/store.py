class Store:
    def __init__(self):
        self._rows = []

    def add(self, user, amount):
        self._rows.append({"user": user, "amount": amount})

    def rows(self):
        return list(self._rows)
