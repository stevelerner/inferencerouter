"""A small lending library. Days are plain integers supplied by the caller."""

LOAN_DAYS = 14
FINE_PER_DAY = 5
MAX_LOANS = 3
MAX_FINE = 50


class Library:
    def __init__(self):
        self._books = {}
        self._members = {}
        self._loans = {}
        self._holds = {}

    # catalogue

    def add_book(self, isbn, title, author, copies=1):
        if isbn in self._books:
            raise ValueError("book exists")
        if copies < 1:
            raise ValueError("copies must be positive")
        self._books[isbn] = {"title": title, "author": author, "copies": copies}
        self._holds[isbn] = []

    def add_copies(self, isbn, count):
        if count < 1:
            raise ValueError("count must be positive")
        self._books[isbn]["copies"] += count

    def book(self, isbn):
        return {"isbn": isbn, **self._books[isbn]}

    def search(self, text):
        text = text.lower()
        return sorted(i for i, b in self._books.items()
                      if text in b["title"].lower() or text in b["author"].lower())

    def by_author(self):
        result = {}
        for isbn in sorted(self._books):
            result.setdefault(self._books[isbn]["author"], []).append(isbn)
        return result

    def available(self, isbn):
        """Copies on the shelf, whether or not someone is waiting for them."""
        on_loan = sum(1 for loan_isbn, _ in self._loans if loan_isbn == isbn)
        return self._books[isbn]["copies"] - on_loan

    # members

    def add_member(self, member_id, name):
        if member_id in self._members:
            raise ValueError("member exists")
        self._members[member_id] = {"name": name, "fine": 0, "suspended": False}

    def rename_member(self, member_id, name):
        self._members[member_id]["name"] = name

    def fine(self, member_id):
        return self._members[member_id]["fine"]

    def pay_fine(self, member_id, amount):
        member = self._members[member_id]
        if amount <= 0 or amount > member["fine"]:
            raise ValueError("bad amount")
        member["fine"] -= amount

    def active_members(self):
        return sorted(m for m, member in self._members.items() if not member["suspended"])

    def suspend(self, member_id):
        self._members[member_id]["suspended"] = True

    def reinstate(self, member_id):
        self._members[member_id]["suspended"] = False

    def _refuse_suspended(self, member_id):
        if self._members[member_id]["suspended"]:
            raise PermissionError("member is suspended")

    def loans_of(self, member_id):
        self._members[member_id]
        return sorted(isbn for isbn, holder in self._loans if holder == member_id)

    def member_report(self, member_id):
        member = self._members[member_id]
        return {"id": member_id, "name": member["name"], "fine": member["fine"],
                "loans": self.loans_of(member_id), "holds": self.holds_of(member_id),
                "suspended": member["suspended"]}

    # lending

    def checkout(self, isbn, member_id, day):
        member = self._members[member_id]
        self._books[isbn]
        self._refuse_suspended(member_id)
        if (isbn, member_id) in self._loans:
            raise ValueError("already borrowed")
        if member["fine"] >= MAX_FINE:
            raise ValueError("fine too high")
        if len(self.loans_of(member_id)) >= MAX_LOANS:
            raise ValueError("too many loans")
        queue = self.waiting_list(isbn)
        ahead = queue.index(member_id) if member_id in queue else len(queue)
        if self.available(isbn) <= ahead:
            raise ValueError("not available")
        if member_id in queue:
            self._holds[isbn].remove(member_id)
        self._loans[isbn, member_id] = day + LOAN_DAYS
        return day + LOAN_DAYS

    def renew(self, isbn, member_id, day):
        due = self._loans[isbn, member_id]
        self._refuse_suspended(member_id)
        if day > due:
            raise ValueError("overdue")
        if self.waiting_list(isbn):
            raise ValueError("someone is waiting")
        self._loans[isbn, member_id] = day + LOAN_DAYS
        return day + LOAN_DAYS

    def return_book(self, isbn, member_id, day):
        due = self._loans.pop((isbn, member_id))
        late = max(0, day - due)
        self._members[member_id]["fine"] += late * FINE_PER_DAY
        return late

    def due_date(self, isbn, member_id):
        return self._loans[isbn, member_id]

    def overdue(self, day):
        return sorted((isbn, member) for (isbn, member), due in self._loans.items() if due < day)

    # holds

    def place_hold(self, isbn, member_id):
        self._refuse_suspended(member_id)
        queue = self._holds[isbn]
        if member_id in queue or (isbn, member_id) in self._loans:
            raise ValueError("already held or borrowed")
        queue.append(member_id)

    def cancel_hold(self, isbn, member_id):
        self._holds[isbn].remove(member_id)

    def holds_of(self, member_id):
        return sorted(isbn for isbn, queue in self._holds.items() if member_id in queue)

    def waiting_list(self, isbn):
        return [m for m in self._holds[isbn] if not self._members[m]["suspended"]]

    def next_in_line(self, isbn):
        """Who may collect a copy now, or None."""
        queue = self.waiting_list(isbn)
        if queue and self.available(isbn) > 0:
            return queue[0]
        return None

    # reporting

    def popular_books(self, count=3):
        def demand(isbn):
            loans = sum(1 for loan_isbn, _ in self._loans if loan_isbn == isbn)
            return loans + len(self.waiting_list(isbn))

        return sorted(self._books, key=lambda i: (-demand(i), i))[:count]

    def export_members_csv(self):
        lines = ["id,name,fine,loans,suspended"]
        for member_id in sorted(self._members):
            member = self._members[member_id]
            lines.append(f"{member_id},{member['name']},{member['fine']},{len(self.loans_of(member_id))},"
                         f"{'yes' if member['suspended'] else 'no'}")
        return "\n".join(lines)

    def __len__(self):
        return len(self._books)
