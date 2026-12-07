"""Letters to members: overdue notices and due-soon reminders. Plain text, one string per letter."""
from . import dates, fees, money


def overdue_notice(store, loan, today):
    member, book = store.member(loan.member_id), store.book(loan.isbn)
    late = dates.days_between(loan.due, today)
    lines = [f"To: {member.name} <{member.email}>",
             f"Subject: Overdue: {book.title}",
             "",
             f"\"{book.title}\" by {book.author} was due on {dates.fmt(loan.due)} and is {late} day{'s' if late != 1 else ''} late."]
    owed = fees.accrued(store, loan, today)
    if owed:
        lines.append(f"If returned today the late fee is {money.fmt_money(owed)}.")
    lines.append("Please return it as soon as you can.")
    return "\n".join(lines)


def due_soon_notice(store, loan):
    member, book = store.member(loan.member_id), store.book(loan.isbn)
    return "\n".join([f"To: {member.name} <{member.email}>",
                      f"Subject: Due soon: {book.title}",
                      "",
                      f"\"{book.title}\" is due on {dates.fmt(loan.due)}. You can renew it at the desk or online."])


def hold_ready_notice(store, hold):
    member, book = store.member(hold.member_id), store.book(hold.isbn)
    return "\n".join([f"To: {member.name} <{member.email}>",
                      f"Subject: Ready to collect: {book.title}",
                      "",
                      f"\"{book.title}\" is waiting for you at the desk until {dates.fmt(hold.expires)}."])


def overdue_notices(store, today):
    """One notice per overdue loan, in loans.overdue order."""
    from .loans import overdue
    return [overdue_notice(store, l, today) for l in overdue(store, today)]


def due_soon_notices(store, today, days=3):
    """Reminders for open loans due from tomorrow to `days` days ahead."""
    from .loans import due_between
    return [due_soon_notice(store, l) for l in due_between(store, dates.add_days(today, 1), dates.add_days(today, days))]


def letters(notices):
    """Join letters with a separator line for printing."""
    return "\n\n-----\n\n".join(notices)
