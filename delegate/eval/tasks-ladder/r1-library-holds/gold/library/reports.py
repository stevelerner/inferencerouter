"""Reports for the desk. Each returns text built with textfmt.table."""
from . import catalog, dates, fees, loans, money, payments, textfmt


def inventory(store):
    """One row per book: ISBN, TITLE (shortened to 30), COPIES, OUT, HELD, AVAILABLE; sorted by title then isbn."""
    from .holds import on_shelf
    rows = [[b.isbn, textfmt.shorten(b.title, 30), b.copies, catalog.on_loan(store, b.isbn), on_shelf(store, b.isbn),
             catalog.available(store, b.isbn)]
            for b in sorted(store.books.values(), key=lambda b: (b.title.lower(), b.isbn))]
    return textfmt.table(["ISBN", "TITLE", "COPIES", "OUT", "HELD", "AVAILABLE"], rows, "llrrrr")


def overdue(store, today):
    rows = []
    for l in loans.overdue(store, today):
        m = store.member(l.member_id)
        rows.append([l.id, l.isbn, m.id, textfmt.shorten(m.name, 20), dates.fmt(l.due),
                     dates.days_between(l.due, today), money.fmt_money(fees.accrued(store, l, today))])
    return textfmt.table(["LOAN", "ISBN", "MEMBER", "NAME", "DUE", "DAYS", "FEE"], rows, "rlllrrr")


def holds(store):
    """Open holds: HOLD, ISBN, MEMBER, STATE, PLACED, EXPIRES ("-" while waiting); by isbn, then placed, then id."""
    from .holds import open_holds
    rows = [[h.id, h.isbn, h.member_id, h.state, dates.fmt(h.placed), dates.fmt(h.expires)]
            for h in sorted(open_holds(store), key=lambda h: (h.isbn, h.placed, h.id))]
    return textfmt.table(["HOLD", "ISBN", "MEMBER", "STATE", "PLACED", "EXPIRES"], rows, "rlllll")


def statement(store, member_id):
    """A member's account: open loans, then fees and payments, then the balance."""
    m = store.member(member_id)
    parts = [textfmt.heading(f"{m.name} ({m.id}, {m.tier})")]
    open_rows = [[l.id, l.isbn, textfmt.shorten(store.book(l.isbn).title if l.isbn in store.books else "?", 30),
                  dates.fmt(l.due), l.renewals] for l in store.open_loans(member_id=member_id)]
    parts.append("Loans\n" + (textfmt.table(["LOAN", "ISBN", "TITLE", "DUE", "RENEWED"], open_rows, "rlllr")
                              if open_rows else "none"))
    money_rows = [[dates.fmt(f.day), f"fee {f.id}" + (" (waived)" if f.waived else ""), f.reason, money.fmt_money(f.amount)]
                  for f in fees.fees_for(store, member_id, include_waived=True)]
    money_rows += [[dates.fmt(p.day), f"payment {p.id}", p.note, "-" + money.fmt_money(p.amount)]
                   for p in payments.payments_for(store, member_id)]
    money_rows.sort(key=lambda r: r[0])
    parts.append("Account\n" + (textfmt.table(["DAY", "ITEM", "NOTE", "AMOUNT"], money_rows, "lllr") if money_rows else "none"))
    parts.append(f"Balance: {money.fmt_money(payments.balance(store, member_id))}")
    return "\n\n".join(parts)


def popular(store, start, end, limit=10):
    """Books by number of loans started from start to end inclusive; ties by title. Only books with loans."""
    counts = {}
    for l in store.loans.values():
        if start <= l.start <= end:
            counts[l.isbn] = counts.get(l.isbn, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], store.books[kv[0]].title.lower() if kv[0] in store.books else kv[0]))
    rows = [[n, isbn, textfmt.shorten(store.books[isbn].title if isbn in store.books else "?", 30)]
            for isbn, n in ranked[:limit]]
    return textfmt.table(["LOANS", "ISBN", "TITLE"], rows, "rll")
