class Audit:
    def __init__(self):
        self._open = {}
        self._closed = {}

    def close(self, key):
        self._closed[key] = self._open.pop(key)
