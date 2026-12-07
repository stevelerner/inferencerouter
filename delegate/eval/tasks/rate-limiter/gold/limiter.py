from collections import deque


class SlidingLimiter:
    def __init__(self, limit, window):
        if not isinstance(limit, int) or limit <= 0 or window <= 0:
            raise ValueError("bad limit or window")
        self.limit, self.window = limit, window
        self._log, self._latest = {}, {}

    def _live(self, key, now, cost):
        if not isinstance(cost, int) or not 1 <= cost <= self.limit:
            raise ValueError("bad cost")
        if key in self._latest and now < self._latest[key]:
            raise ValueError("time went backwards")
        return [(t, c) for t, c in self._log.get(key, ()) if t + self.window > now]

    def allow(self, key, now, cost=1):
        live = self._live(key, now, cost)
        self._latest[key] = now
        ok = sum(c for _, c in live) + cost <= self.limit
        if ok:
            live.append((now, cost))
        self._log[key] = deque(live)
        return ok

    def retry_after(self, key, now, cost=1):
        live = self._live(key, now, cost)
        excess = sum(c for _, c in live) + cost - self.limit
        if excess <= 0:
            return 0.0
        for t, c in live:
            excess -= c
            if excess <= 0:
                return float(t + self.window - now)
