import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .errors import ShopError


@dataclass(frozen=True)
class Money:
    cents: int
    currency: str = "USD"

    def __post_init__(self):
        if not isinstance(self.cents, int) or isinstance(self.cents, bool):
            raise ShopError(f"cents must be an int, not {self.cents!r}")
        if not isinstance(self.currency, str) or not re.fullmatch(r"[A-Z]{3}", self.currency):
            raise ShopError(f"bad currency {self.currency!r}")

    @classmethod
    def zero(cls, currency="USD"):
        return cls(0, currency)

    def _same(self, other):
        if other.currency != self.currency:
            raise ShopError(f"cannot mix {self.currency} and {other.currency}")

    def __add__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._same(other)
        return Money(self.cents + other.cents, self.currency)

    def __sub__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._same(other)
        return Money(self.cents - other.cents, self.currency)

    def __mul__(self, n):
        if not isinstance(n, int) or isinstance(n, bool):
            return NotImplemented
        return Money(self.cents * n, self.currency)

    __rmul__ = __mul__

    def __lt__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._same(other)
        return self.cents < other.cents

    def __le__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._same(other)
        return self.cents <= other.cents

    def __gt__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._same(other)
        return self.cents > other.cents

    def __ge__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._same(other)
        return self.cents >= other.cents

    def percent(self, rate):
        cents = (Decimal(self.cents) * Decimal(str(rate)) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return Money(int(cents), self.currency)

    def __str__(self):
        sign, c = ("-", -self.cents) if self.cents < 0 else ("", self.cents)
        return f"{sign}{c // 100}.{c % 100:02d}"
