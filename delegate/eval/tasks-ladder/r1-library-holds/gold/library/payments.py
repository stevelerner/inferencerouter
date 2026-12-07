"""Payments and balances."""
from . import money
from .errors import LibraryError
from .fees import fees_for
from .models import Payment


def balance(store, member_id):
    """Cents the member owes: fees not waived minus payments. Negative means credit."""
    owed = sum(f.amount for f in fees_for(store, member_id))
    paid = sum(p.amount for p in store.payments.values() if p.member_id == member_id)
    return owed - paid


def pay(store, member_id, amount_text, today, note=""):
    """Record a payment given as text like "2.50". Paying more than is owed is refused."""
    store.member(member_id)
    amount = money.parse_money(amount_text)
    if amount <= 0:
        raise LibraryError("amount must be more than 0")
    owed = balance(store, member_id)
    if amount > owed:
        raise LibraryError(f"member {member_id} owes only {money.fmt_money(max(owed, 0))}")
    p = Payment(store.new_id("payment"), member_id, amount, today, " ".join(note.split()))
    store.payments[p.id] = p
    store.save()
    return p


def payments_for(store, member_id):
    return sorted((p for p in store.payments.values() if p.member_id == member_id), key=lambda p: p.id)
