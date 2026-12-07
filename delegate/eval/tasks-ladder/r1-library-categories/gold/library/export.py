"""CSV export for the spreadsheet people."""
import csv
import io

from . import catalog, dates


def books_csv(store):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["isbn", "title", "author", "year", "category", "copies", "available", "tags"])
    for b in sorted(store.books.values(), key=lambda b: b.isbn):
        w.writerow([b.isbn, b.title, b.author, b.year, b.category, b.copies, catalog.available(store, b.isbn),
                    ";".join(b.tags)])
    return out.getvalue()


def loans_csv(store):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["id", "isbn", "member", "start", "due", "returned", "renewals"])
    for l in sorted(store.loans.values(), key=lambda l: l.id):
        w.writerow([l.id, l.isbn, l.member_id, dates.fmt(l.start), dates.fmt(l.due),
                    dates.fmt(l.returned) if l.returned else "", l.renewals])
    return out.getvalue()
