"""Lending: checkout, return, renew, and the queries the reports and notices need."""
from . import catalog, dates, fees, members, policy
from .errors import LibraryError
from .models import Loan


def checkout(store, isbn, member_id, today):
    """Lend one copy of isbn to an active member. Refused when no copy is available, the member is at their tier's
    loan limit, already has this book, or owes BLOCKING_BALANCE or more."""
    from .payments import balance
    member = members.active_member(store, member_id)
    store.book(isbn)
    rules = policy.tier(member.tier)
    from .holds import ready_for
    hold = ready_for(store, isbn, member_id)
    if hold is None and catalog.available(store, isbn) < 1:
        raise LibraryError(f"no copy of {isbn} is available")
    if len(store.open_loans(member_id=member_id)) >= rules.max_loans:
        raise LibraryError(f"member {member_id} already has {rules.max_loans} books")
    if store.open_loans(isbn=isbn, member_id=member_id):
        raise LibraryError(f"member {member_id} already has {isbn}")
    if balance(store, member_id) >= policy.BLOCKING_BALANCE:
        raise LibraryError(f"member {member_id} owes too much to borrow")
    if hold is not None:
        hold.state = "collected"
    loan = Loan(store.new_id("loan"), isbn, member_id, today, dates.add_days(today, rules.loan_days))
    store.loans[loan.id] = loan
    store.save()
    return loan


def return_book(store, loan_id, today):
    """Close the loan; a late return adds a late fee (see fees.late_fee); the copy goes to the hold queue if there is
    one. Returns (loan, fee or None, holds made ready)."""
    loan = store.loan(loan_id)
    if not loan.open:
        raise LibraryError(f"loan {loan_id} is already returned")
    if today < loan.start:
        raise LibraryError("return date is before the loan started")
    loan.returned = today
    fee = fees.charge_late(store, loan)
    from .holds import promote
    made = promote(store, loan.isbn, today)
    store.save()
    return loan, fee, made


def renew(store, loan_id, today):
    """Extend an open loan by the member's loan_days from its current due date. Refused when overdue, out of
    renewals, or the member owes BLOCKING_BALANCE or more."""
    from .payments import balance
    loan = store.loan(loan_id)
    if not loan.open:
        raise LibraryError(f"loan {loan_id} is already returned")
    member = store.member(loan.member_id)
    rules = policy.tier(member.tier)
    if today > loan.due:
        raise LibraryError(f"loan {loan_id} is overdue")
    if loan.renewals >= rules.max_renewals:
        raise LibraryError(f"loan {loan_id} cannot be renewed again")
    if balance(store, member.id) >= policy.BLOCKING_BALANCE:
        raise LibraryError(f"member {member.id} owes too much to renew")
    loan.due = dates.add_days(loan.due, rules.loan_days)
    loan.renewals += 1
    store.save()
    return loan


def overdue(store, today):
    """Open loans due before today, oldest due date first, then loan id."""
    return sorted((l for l in store.loans.values() if l.open and l.due < today), key=lambda l: (l.due, l.id))


def due_between(store, start, end):
    """Open loans due on a day from start to end inclusive, by due date then id."""
    return sorted((l for l in store.loans.values() if l.open and start <= l.due <= end), key=lambda l: (l.due, l.id))


def history(store, member_id=None, isbn=None):
    """All loans (open and returned) for a member and/or book, oldest first."""
    return sorted((l for l in store.loans.values() if (member_id is None or l.member_id == member_id)
                   and (isbn is None or l.isbn == isbn)), key=lambda l: (l.start, l.id))
