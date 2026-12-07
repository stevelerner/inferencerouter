"""All library data in one JSON file, written atomically (temp file then rename).

Layout: {"version": 1, "next_ids": {"member": n, "loan": n, "fee": n, "payment": n, "hold": n},
         "books": [...], "members": [...], "loans": [...], "fees": [...], "payments": [...], "holds": [...]}
Rows are written sorted by their key so the file diffs cleanly.
"""
import json
import os
from pathlib import Path

from . import dates
from .errors import LibraryError
from .models import Book, Fee, Hold, Loan, Member, Payment

VERSION = 1
KINDS = ("member", "loan", "fee", "payment", "hold")


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.books, self.members, self.loans, self.fees, self.payments, self.holds = {}, {}, {}, {}, {}, {}
        self.next_ids = {k: 1 for k in KINDS}
        if self.path.exists():
            self._load(json.loads(self.path.read_text()))

    def new_id(self, kind):
        n = self.next_ids[kind]
        self.next_ids[kind] = n + 1
        return n

    def _load(self, data):
        if data.get("version") != VERSION:
            raise LibraryError(f"{self.path}: unsupported data version {data.get('version')!r}")
        self.next_ids.update(data.get("next_ids", {}))
        for r in data.get("books", []):
            self.books[r["isbn"]] = Book(r["isbn"], r["title"], r["author"], r["year"], r["copies"], list(r.get("tags", [])))
        for r in data.get("members", []):
            self.members[r["id"]] = Member(r["id"], r["name"], r["email"], r["tier"], dates.from_json(r.get("joined")),
                                           r.get("active", True))
        for r in data.get("loans", []):
            self.loans[r["id"]] = Loan(r["id"], r["isbn"], r["member_id"], dates.from_json(r["start"]),
                                       dates.from_json(r["due"]), dates.from_json(r.get("returned")), r.get("renewals", 0))
        for r in data.get("fees", []):
            self.fees[r["id"]] = Fee(r["id"], r["member_id"], r.get("loan_id"), r["amount"], r["reason"],
                                     dates.from_json(r["day"]), r.get("waived", False))
        for r in data.get("payments", []):
            self.payments[r["id"]] = Payment(r["id"], r["member_id"], r["amount"], dates.from_json(r["day"]), r.get("note", ""))
        for r in data.get("holds", []):
            self.holds[r["id"]] = Hold(r["id"], r["isbn"], r["member_id"], dates.from_json(r["placed"]), r["state"],
                                       dates.from_json(r.get("ready_on")), dates.from_json(r.get("expires")))

    def to_dict(self):
        return {
            "version": VERSION,
            "next_ids": dict(self.next_ids),
            "books": [{"isbn": b.isbn, "title": b.title, "author": b.author, "year": b.year, "copies": b.copies,
                       "tags": sorted(b.tags)} for b in sorted(self.books.values(), key=lambda b: b.isbn)],
            "members": [{"id": m.id, "name": m.name, "email": m.email, "tier": m.tier, "joined": dates.to_json(m.joined),
                         "active": m.active} for m in sorted(self.members.values(), key=lambda m: m.id)],
            "loans": [{"id": l.id, "isbn": l.isbn, "member_id": l.member_id, "start": dates.to_json(l.start),
                       "due": dates.to_json(l.due), "returned": dates.to_json(l.returned), "renewals": l.renewals}
                      for l in sorted(self.loans.values(), key=lambda l: l.id)],
            "fees": [{"id": f.id, "member_id": f.member_id, "loan_id": f.loan_id, "amount": f.amount, "reason": f.reason,
                      "day": dates.to_json(f.day), "waived": f.waived} for f in sorted(self.fees.values(), key=lambda f: f.id)],
            "payments": [{"id": p.id, "member_id": p.member_id, "amount": p.amount, "day": dates.to_json(p.day),
                          "note": p.note} for p in sorted(self.payments.values(), key=lambda p: p.id)],
            "holds": [{"id": h.id, "isbn": h.isbn, "member_id": h.member_id, "placed": dates.to_json(h.placed),
                       "state": h.state, "ready_on": dates.to_json(h.ready_on), "expires": dates.to_json(h.expires)}
                      for h in sorted(self.holds.values(), key=lambda h: h.id)],
        }

    def save(self):
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2) + "\n")
        os.replace(tmp, self.path)

    # lookups used by every service module

    def book(self, isbn):
        try:
            return self.books[isbn]
        except KeyError:
            raise LibraryError(f"no book {isbn}") from None

    def member(self, member_id):
        try:
            return self.members[member_id]
        except KeyError:
            raise LibraryError(f"no member {member_id}") from None

    def loan(self, loan_id):
        try:
            return self.loans[loan_id]
        except KeyError:
            raise LibraryError(f"no loan {loan_id}") from None

    def open_loans(self, isbn=None, member_id=None):
        """Open loans, optionally for one book and/or one member, oldest id first."""
        return sorted((l for l in self.loans.values() if l.open and (isbn is None or l.isbn == isbn)
                       and (member_id is None or l.member_id == member_id)), key=lambda l: l.id)
