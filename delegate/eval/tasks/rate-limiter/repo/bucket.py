class Bucket:
    def __init__(self, size):
        if not isinstance(size, int) or size <= 0:
            raise ValueError("size must be a positive int")
        self.size = size
        self._used = {}

    def take(self, key, n=1):
        if self._used.get(key, 0) + n > self.size:
            return False
        self._used[key] = self._used.get(key, 0) + n
        return True
