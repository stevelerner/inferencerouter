"""Command line for the desk: python3 -m library.cli [--db PATH] [--today YYYY-MM-DD] COMMAND ...

Every command loads the store, does one thing and prints its result. LibraryError prints "error: ..." to stderr and
returns 1.
"""
import argparse
import datetime
import sys

from . import (catalog, dates, export, fees, holds, importer, loans, members, money, notices, payments, reports, stats)
from .acquisitions import Acquisitions
from .events import Events
from .rooms import RoomBook, parse_time
from .errors import LibraryError
from .store import Store


def build_parser():
    ap = argparse.ArgumentParser(prog="library")
    ap.add_argument("--db", default="library.json")
    ap.add_argument("--today", help="YYYY-MM-DD; default the real date")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("add-book")
    p.add_argument("isbn")
    p.add_argument("title")
    p.add_argument("author")
    p.add_argument("year", type=int)
    p.add_argument("--copies", type=int, default=1)
    p = sub.add_parser("set-copies")
    p.add_argument("isbn")
    p.add_argument("copies", type=int)
    p = sub.add_parser("remove-book")
    p.add_argument("isbn")
    p = sub.add_parser("tag")
    p.add_argument("isbn")
    p.add_argument("tags", nargs="+")
    p = sub.add_parser("search")
    p.add_argument("text", nargs="?", default="")
    p.add_argument("--field", default="any")
    p.add_argument("--tag")
    p = sub.add_parser("import-books")
    p.add_argument("path")

    p = sub.add_parser("register")
    p.add_argument("name")
    p.add_argument("email")
    p.add_argument("--tier", default="standard")
    p = sub.add_parser("set-tier")
    p.add_argument("member")
    p.add_argument("tier")
    p = sub.add_parser("deactivate")
    p.add_argument("member")

    p = sub.add_parser("checkout")
    p.add_argument("isbn")
    p.add_argument("member")
    p = sub.add_parser("return")
    p.add_argument("loan", type=int)
    p = sub.add_parser("place-hold")
    p.add_argument("isbn")
    p.add_argument("member")
    p = sub.add_parser("cancel-hold")
    p.add_argument("hold", type=int)
    p.add_argument("member")
    sub.add_parser("holds")
    sub.add_parser("expire-holds")
    p = sub.add_parser("renew")
    p.add_argument("loan", type=int)

    p = sub.add_parser("charge")
    p.add_argument("member")
    p.add_argument("amount")
    p.add_argument("reason")
    p = sub.add_parser("waive")
    p.add_argument("fee", type=int)
    p = sub.add_parser("pay")
    p.add_argument("member")
    p.add_argument("amount")
    p.add_argument("--note", default="")

    sub.add_parser("inventory")
    sub.add_parser("overdue")
    p = sub.add_parser("statement")
    p.add_argument("member")
    p = sub.add_parser("popular")
    p.add_argument("start")
    p.add_argument("end")
    p = sub.add_parser("notices")
    p.add_argument("--due-soon", type=int, metavar="DAYS")
    sub.add_parser("stats")
    p = sub.add_parser("export")
    p.add_argument("what", choices=["books", "loans"])

    p = sub.add_parser("book-room")
    p.add_argument("room")
    p.add_argument("member")
    p.add_argument("day")
    p.add_argument("start")
    p.add_argument("end")
    p.add_argument("--people", type=int, default=1)
    p = sub.add_parser("rooms")
    p.add_argument("day")

    p = sub.add_parser("new-event")
    p.add_argument("title")
    p.add_argument("day")
    p.add_argument("capacity", type=int)
    p = sub.add_parser("sign-up")
    p.add_argument("event", type=int)
    p.add_argument("member")
    p = sub.add_parser("withdraw")
    p.add_argument("event", type=int)
    p.add_argument("member")

    p = sub.add_parser("budget")
    p.add_argument("year", type=int)
    p.add_argument("amount")
    p = sub.add_parser("request-book")
    p.add_argument("isbn")
    p.add_argument("title")
    p.add_argument("author")
    p.add_argument("year", type=int)
    p.add_argument("price")
    p.add_argument("--copies", type=int, default=1)
    p.add_argument("--member")
    p = sub.add_parser("order")
    p.add_argument("request", type=int)
    p = sub.add_parser("receive")
    p.add_argument("request", type=int)
    return ap


def run(a, store, today):
    if a.cmd == "add-book":
        b = catalog.add_book(store, a.isbn, a.title, a.author, a.year, a.copies, today)
        print(f"added {b.isbn}")
    elif a.cmd == "set-copies":
        catalog.set_copies(store, a.isbn, a.copies)
    elif a.cmd == "remove-book":
        catalog.remove_book(store, a.isbn)
    elif a.cmd == "tag":
        print(" ".join(catalog.tag(store, a.isbn, *a.tags).tags))
    elif a.cmd == "search":
        for b in catalog.search(store, a.text, a.field, a.tag):
            print(f"{b.isbn}  {b.title} / {b.author} ({b.year})")
    elif a.cmd == "import-books":
        added, problems = importer.import_books(store, a.path, today)
        for p in problems:
            print(p, file=sys.stderr)
        print(f"imported {added} books, {len(problems)} problems")
    elif a.cmd == "register":
        print(members.register(store, a.name, a.email, today, a.tier).id)
    elif a.cmd == "set-tier":
        members.change_tier(store, a.member, a.tier)
    elif a.cmd == "deactivate":
        members.deactivate(store, a.member)
    elif a.cmd == "checkout":
        l = loans.checkout(store, a.isbn, a.member, today)
        print(f"loan {l.id} due {dates.fmt(l.due)}")
    elif a.cmd == "return":
        _, fee, made = loans.return_book(store, a.loan, today)
        print(f"returned; late fee {money.fmt_money(fee.amount)}" if fee else "returned")
        for h in made:
            print(f"hold {h.id} ready for {h.member_id}")
    elif a.cmd == "place-hold":
        print(f"hold {holds.place(store, a.isbn, a.member, today).id}")
    elif a.cmd == "cancel-hold":
        for h in holds.cancel(store, a.hold, a.member, today):
            print(f"hold {h.id} ready for {h.member_id}")
    elif a.cmd == "holds":
        print(reports.holds(store))
    elif a.cmd == "expire-holds":
        gone, made = holds.expire(store, today)
        print(f"expired {len(gone)}")
        for h in made:
            print(f"hold {h.id} ready for {h.member_id}")
    elif a.cmd == "renew":
        l = loans.renew(store, a.loan, today)
        print(f"loan {l.id} due {dates.fmt(l.due)}")
    elif a.cmd == "charge":
        print(f"fee {fees.charge(store, a.member, money.parse_money(a.amount), a.reason, today).id}")
    elif a.cmd == "waive":
        fees.waive(store, a.fee)
    elif a.cmd == "pay":
        p = payments.pay(store, a.member, a.amount, today, a.note)
        print(f"payment {p.id}; balance {money.fmt_money(payments.balance(store, a.member))}")
    elif a.cmd == "inventory":
        print(reports.inventory(store))
    elif a.cmd == "overdue":
        print(reports.overdue(store, today))
    elif a.cmd == "statement":
        print(reports.statement(store, a.member))
    elif a.cmd == "popular":
        print(reports.popular(store, dates.parse_date(a.start), dates.parse_date(a.end)))
    elif a.cmd == "notices":
        found = (notices.due_soon_notices(store, today, a.due_soon) if a.due_soon is not None
                 else notices.overdue_notices(store, today))
        print(notices.letters(found) if found else "no notices")
    elif a.cmd == "stats":
        print(f"loans per month: {stats.loans_per_month(store)}")
        print(f"median loan days: {stats.median_loan_days(store)}")
        print(f"late share: {stats.late_share(store):.0%}")
        print(f"members by tier: {stats.members_by_tier(store)}")
    elif a.cmd == "export":
        sys.stdout.write(export.books_csv(store) if a.what == "books" else export.loans_csv(store))
    elif a.cmd == "book-room":
        b = RoomBook(a.db).book(store, a.room, a.member, dates.parse_date(a.day), parse_time(a.start), parse_time(a.end),
                                a.people, today)
        print(f"booking {b.id}")
    elif a.cmd == "rooms":
        print(RoomBook(a.db).day_sheet(dates.parse_date(a.day)))
    elif a.cmd == "new-event":
        print(f"event {Events(a.db).create(a.title, dates.parse_date(a.day), a.capacity, today).id}")
    elif a.cmd == "sign-up":
        print(Events(a.db).sign_up(store, a.event, a.member, today))
    elif a.cmd == "withdraw":
        promoted = Events(a.db).withdraw(a.event, a.member)
        print(f"withdrawn; {promoted} gets the seat" if promoted else "withdrawn")
    elif a.cmd == "budget":
        Acquisitions(a.db).set_budget(a.year, a.amount)
    elif a.cmd == "request-book":
        r = Acquisitions(a.db).request(a.isbn, a.title, a.author, a.year, a.copies, a.price, a.member, today)
        print(f"request {r.id}")
    elif a.cmd == "order":
        Acquisitions(a.db).order(a.request, today)
    elif a.cmd == "receive":
        Acquisitions(a.db).receive(store, a.request, today)


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        today = dates.parse_date(a.today) if a.today is not None else datetime.date.today()
        store = Store(a.db)
        run(a, store, today)
    except LibraryError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
