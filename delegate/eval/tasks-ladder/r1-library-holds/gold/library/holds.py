"""Holds: a member queues for a book with no copy free; a returned copy is kept on the hold shelf for the first in
the queue until it is collected or the hold expires."""
from . import catalog, dates, members, policy
from .errors import LibraryError
from .models import Hold

OPEN = ("waiting", "ready")


def get(store, hold_id):
    try:
        return store.holds[hold_id]
    except KeyError:
        raise LibraryError(f"no hold {hold_id}") from None


def open_holds(store, isbn=None, member_id=None):
    return sorted((h for h in store.holds.values() if h.state in OPEN and (isbn is None or h.isbn == isbn)
                   and (member_id is None or h.member_id == member_id)), key=lambda h: h.id)


def queue(store, isbn):
    """Waiting holds for isbn, first placed first (then lowest id)."""
    return sorted((h for h in store.holds.values() if h.isbn == isbn and h.state == "waiting"), key=lambda h: (h.placed, h.id))


def on_shelf(store, isbn):
    """Copies of isbn kept for ready holds."""
    return sum(1 for h in store.holds.values() if h.isbn == isbn and h.state == "ready")


def ready_for(store, isbn, member_id):
    for h in store.holds.values():
        if h.isbn == isbn and h.member_id == member_id and h.state == "ready":
            return h
    return None


def place(store, isbn, member_id, today):
    member = members.active_member(store, member_id)
    store.book(isbn)
    rules = policy.tier(member.tier)
    if catalog.available(store, isbn) > 0:
        raise LibraryError(f"a copy of {isbn} is available; borrow it instead")
    if open_holds(store, isbn=isbn, member_id=member_id):
        raise LibraryError(f"member {member_id} already has a hold on {isbn}")
    if store.open_loans(isbn=isbn, member_id=member_id):
        raise LibraryError(f"member {member_id} already has {isbn}")
    if len(open_holds(store, member_id=member_id)) >= rules.max_holds:
        raise LibraryError(f"member {member_id} already has {rules.max_holds} holds")
    hold = Hold(store.new_id("hold"), isbn, member_id, today)
    store.holds[hold.id] = hold
    store.save()
    return hold


def promote(store, isbn, today):
    """Move free copies of isbn to the hold shelf for the queue, in order. Returns the holds made ready. Does not save."""
    made = []
    for h in queue(store, isbn):
        if catalog.available(store, isbn) < 1:
            break
        rules = policy.tier(store.member(h.member_id).tier)
        h.state, h.ready_on, h.expires = "ready", today, dates.add_days(today, rules.hold_days)
        made.append(h)
    return made


def cancel(store, hold_id, member_id, today):
    """Cancel an open hold of member_id. A ready hold's copy goes to the next in the queue; those holds are returned."""
    h = get(store, hold_id)
    if h.member_id != member_id or h.state not in OPEN:
        raise LibraryError(f"no open hold {hold_id} for {member_id}")
    h.state = "cancelled"
    made = promote(store, h.isbn, today)
    store.save()
    return made


def expire(store, today):
    """Ready holds whose expiry day is before today expire; their copies go to the next in each queue.
    Returns (expired holds, newly ready holds). Saves."""
    gone = sorted((h for h in store.holds.values() if h.state == "ready" and h.expires < today), key=lambda h: h.id)
    for h in gone:
        h.state = "expired"
    made = []
    for isbn in sorted({h.isbn for h in gone}):
        made += promote(store, isbn, today)
    store.save()
    return gone, made
