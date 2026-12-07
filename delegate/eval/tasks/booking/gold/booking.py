def _positive(value):
    if type(value) is not int or value < 1:
        raise ValueError("must be an int >= 1")


class Calendar:
    def __init__(self, capacity):
        _positive(capacity)
        self.capacity = capacity
        self._bookings = {}
        self._next = 1

    def free_seats(self, start, end):
        if type(start) is not int or type(end) is not int or end <= start:
            raise ValueError("bad interval")
        points = [start] + [s for s, _, _ in self._bookings.values() if start < s < end]
        peak = max(sum(n for s, e, n in self._bookings.values() if s <= t < e) for t in points)
        return self.capacity - peak

    def book(self, start, end, seats=1):
        _positive(seats)
        if seats > self.free_seats(start, end):
            raise ValueError("does not fit")
        number, self._next = self._next, self._next + 1
        self._bookings[number] = (start, end, seats)
        return number

    def cancel(self, booking_id):
        del self._bookings[booking_id]

    def first_slot(self, duration, seats=1, after=0):
        _positive(duration)
        _positive(seats)
        if seats > self.capacity:
            return None
        starts = [after] + sorted(e for _, e, _ in self._bookings.values() if e > after)
        return next(t for t in starts if self.free_seats(t, t + duration) >= seats)
