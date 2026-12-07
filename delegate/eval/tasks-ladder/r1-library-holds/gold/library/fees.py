"""Late fees and other charges."""
from . import dates, policy
from .errors import LibraryError
from .models import Fee


def late_fee(loan, returned_on, rules):
    """Cents owed for returning loan on returned_on: fee_per_day for each day late beyond grace_days, at most fee_cap.
    Returning on the due date or within the grace days costs nothing."""
    late = dates.days_between(loan.due, returned_on)
    if late <= rules.grace_days:
        return 0
    return min(late * rules.fee_per_day, rules.fee_cap)


def charge_late(store, loan):
    """Add the late fee for a just-returned loan (nothing when it is 0). Does not save."""
    member = store.member(loan.member_id)
    amount = late_fee(loan, loan.returned, policy.tier(member.tier))
    if not amount:
        return None
    fee = Fee(store.new_id("fee"), member.id, loan.id, amount, f"late return of {loan.isbn}", loan.returned)
    store.fees[fee.id] = fee
    return fee


def charge(store, member_id, amount, reason, today):
    """A manual charge, e.g. a lost or damaged book."""
    store.member(member_id)
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        raise LibraryError("amount must be a positive number of cents")
    fee = Fee(store.new_id("fee"), member_id, None, amount, " ".join(reason.split()) or "charge", today)
    store.fees[fee.id] = fee
    store.save()
    return fee


def waive(store, fee_id):
    try:
        fee = store.fees[fee_id]
    except KeyError:
        raise LibraryError(f"no fee {fee_id}") from None
    if fee.waived:
        raise LibraryError(f"fee {fee_id} is already waived")
    fee.waived = True
    store.save()
    return fee


def fees_for(store, member_id, include_waived=False):
    return sorted((f for f in store.fees.values() if f.member_id == member_id and (include_waived or not f.waived)),
                  key=lambda f: f.id)


def accrued(store, loan, today):
    """What an open loan would cost if returned today (for notices)."""
    member = store.member(loan.member_id)
    return late_fee(loan, today, policy.tier(member.tier))
