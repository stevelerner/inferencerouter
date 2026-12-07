"""Book purchase requests and the yearly budget. Stored in <db>.acq.json.

A request goes requested -> ordered -> received (or requested -> rejected). Ordering commits its price against the
budget of the order's year; receiving adds the copies to the catalog."""
import json
from dataclasses import dataclass
from pathlib import Path

from . import dates, money, validation
from .errors import LibraryError

STATES = ("requested", "ordered", "received", "rejected")


@dataclass
class Request:
    id: int
    isbn: str
    title: str
    author: str
    year: int
    copies: int
    price: int                 # cents per copy
    member_id: str | None      # who asked, if a member
    state: str = "requested"
    ordered_on: object = None


class Acquisitions:
    def __init__(self, db_path):
        self.path = Path(str(db_path) + ".acq.json")
        self.requests, self.budgets, self.next_id = {}, {}, 1
        if self.path.exists():
            data = json.loads(self.path.read_text())
            self.next_id = data["next_id"]
            self.budgets = {int(k): v for k, v in data["budgets"].items()}
            for r in data["requests"]:
                self.requests[r["id"]] = Request(r["id"], r["isbn"], r["title"], r["author"], r["year"], r["copies"],
                                                 r["price"], r["member_id"], r["state"], dates.from_json(r["ordered_on"]))

    def save(self):
        rows = [{**r.__dict__, "ordered_on": dates.to_json(r.ordered_on)} for r in sorted(self.requests.values(), key=lambda r: r.id)]
        self.path.write_text(json.dumps({"next_id": self.next_id, "budgets": {str(k): v for k, v in sorted(self.budgets.items())},
                                         "requests": rows}, indent=2) + "\n")

    def set_budget(self, year, amount_text):
        self.budgets[year] = money.parse_money(amount_text)
        self.save()

    def committed(self, year):
        return sum(r.price * r.copies for r in self.requests.values()
                   if r.state in ("ordered", "received") and r.ordered_on and r.ordered_on.year == year)

    def remaining(self, year):
        return self.budgets.get(year, 0) - self.committed(year)

    def request(self, isbn, title, author, year, copies, price_text, member_id, today):
        r = Request(self.next_id, validation.normalize_isbn(isbn), validation.clean_text(title, "title"),
                    validation.clean_text(author, "author"), validation.check_year(year, today),
                    validation.check_count(copies, "copies", 1), money.parse_money(price_text), member_id)
        self.requests[r.id] = r
        self.next_id += 1
        self.save()
        return r

    def _get(self, request_id, state):
        r = self.requests.get(request_id)
        if r is None:
            raise LibraryError(f"no request {request_id}")
        if r.state != state:
            raise LibraryError(f"request {request_id} is {r.state}, not {state}")
        return r

    def order(self, request_id, today):
        r = self._get(request_id, "requested")
        cost = r.price * r.copies
        if cost > self.remaining(today.year):
            raise LibraryError(f"over budget: {money.fmt_money(self.remaining(today.year))} left for {today.year}")
        r.state, r.ordered_on = "ordered", today
        self.save()
        return r

    def reject(self, request_id):
        r = self._get(request_id, "requested")
        r.state = "rejected"
        self.save()
        return r

    def receive(self, store, request_id, today):
        """Mark received and add the copies: a new book, or more copies of one already in the catalog."""
        from . import catalog
        r = self._get(request_id, "ordered")
        if r.isbn in store.books:
            catalog.set_copies(store, r.isbn, store.books[r.isbn].copies + r.copies)
        else:
            catalog.add_book(store, r.isbn, r.title, r.author, r.year, r.copies, today)
        r.state = "received"
        self.save()
        return r
