"""Lending rules per member tier."""
from dataclasses import dataclass

from .errors import LibraryError


@dataclass(frozen=True)
class Tier:
    max_loans: int          # open loans at once
    loan_days: int          # length of a loan and of each renewal
    max_renewals: int
    fee_per_day: int        # cents per late day after the grace days
    fee_cap: int            # most one loan can cost in late fees, cents
    grace_days: int         # late days that cost nothing


TIERS = {
    "standard": Tier(max_loans=5, loan_days=21, max_renewals=2, fee_per_day=25, fee_cap=1000, grace_days=2),
    "premium": Tier(max_loans=10, loan_days=28, max_renewals=3, fee_per_day=10, fee_cap=500, grace_days=5),
    "staff": Tier(max_loans=20, loan_days=42, max_renewals=5, fee_per_day=0, fee_cap=0, grace_days=0),
}

BLOCKING_BALANCE = 1000      # members owing this many cents or more cannot borrow or renew


def tier(name):
    try:
        return TIERS[name]
    except KeyError:
        raise LibraryError(f"unknown tier {name!r}; use one of {', '.join(sorted(TIERS))}") from None
