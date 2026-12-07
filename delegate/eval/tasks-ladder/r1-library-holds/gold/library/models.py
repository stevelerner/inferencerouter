"""Plain data records. The rules live in the service modules (catalog, members, loans, fees, payments)."""
import datetime
from dataclasses import dataclass, field


@dataclass
class Book:
    isbn: str
    title: str
    author: str
    year: int
    copies: int = 1
    tags: list = field(default_factory=list)


@dataclass
class Member:
    id: str                          # "M0001"
    name: str
    email: str
    tier: str = "standard"           # a key of policy.TIERS
    joined: datetime.date | None = None
    active: bool = True


@dataclass
class Loan:
    id: int
    isbn: str
    member_id: str
    start: datetime.date
    due: datetime.date
    returned: datetime.date | None = None
    renewals: int = 0

    @property
    def open(self):
        return self.returned is None


@dataclass
class Hold:
    id: int
    isbn: str
    member_id: str
    placed: datetime.date
    state: str = "waiting"           # waiting, ready, collected, cancelled, expired
    ready_on: datetime.date | None = None
    expires: datetime.date | None = None   # last day a ready hold can be collected


@dataclass
class Fee:
    id: int
    member_id: str
    loan_id: int | None
    amount: int                      # cents
    reason: str
    day: datetime.date
    waived: bool = False


@dataclass
class Payment:
    id: int
    member_id: str
    amount: int                      # cents
    day: datetime.date
    note: str = ""
