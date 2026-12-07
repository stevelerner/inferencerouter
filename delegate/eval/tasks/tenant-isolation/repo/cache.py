class Cache:
    def __init__(self):
        self._data = {}

    def get_or(self, key, load):
        if key not in self._data:
            self._data[key] = load()
        return self._data[key]

    def drop(self, *keys):
        for key in keys:
            self._data.pop(key, None)
