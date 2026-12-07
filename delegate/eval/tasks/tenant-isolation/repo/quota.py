class Quota:
    def __init__(self):
        self._used = {}

    def use(self, tenant, kind):
        self._used[(tenant, kind)] = self._used.get((tenant, kind), 0) + 1
