"""Members: registering, changing details and tier, deactivating."""
from . import policy, validation
from .errors import LibraryError
from .models import Member


def register(store, name, email, today, tier="standard"):
    email = validation.check_email(email)
    if any(m.email == email for m in store.members.values()):
        raise LibraryError(f"email {email} is already registered")
    policy.tier(tier)
    member = Member(f"M{store.new_id('member'):04d}", validation.clean_text(name, "name"), email, tier, today)
    store.members[member.id] = member
    store.save()
    return member


def change_email(store, member_id, email):
    member = store.member(member_id)
    email = validation.check_email(email)
    if any(m.email == email and m.id != member_id for m in store.members.values()):
        raise LibraryError(f"email {email} is already registered")
    member.email = email
    store.save()
    return member


def change_tier(store, member_id, tier):
    """New loans and renewals use the new tier; loans already out keep their due dates."""
    member = store.member(member_id)
    policy.tier(tier)
    member.tier = tier
    store.save()
    return member


def deactivate(store, member_id):
    """A member with open loans or money owed cannot be deactivated."""
    from .payments import balance
    member = store.member(member_id)
    if store.open_loans(member_id=member_id):
        raise LibraryError(f"member {member_id} has books on loan")
    if balance(store, member_id) > 0:
        raise LibraryError(f"member {member_id} owes money")
    from .holds import open_holds
    if open_holds(store, member_id=member_id):
        raise LibraryError(f"member {member_id} has holds")
    member.active = False
    store.save()
    return member


def find(store, text):
    """Members whose name or email contains text, ignoring case, sorted by id."""
    needle = text.strip().lower()
    return [m for m in sorted(store.members.values(), key=lambda m: m.id)
            if needle in m.name.lower() or needle in m.email]


def active_member(store, member_id):
    member = store.member(member_id)
    if not member.active:
        raise LibraryError(f"member {member_id} is not active")
    return member
