import datetime, json, tempfile, unittest
from pathlib import Path

from library import catalog, holds, loans, members, notices, reports
from library.errors import LibraryError
from library.store import Store

D = datetime.date
DUNE, EMMA = "0306406152", "9780306406157"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "lib.json"
        self.s = Store(self.path)
        catalog.add_book(self.s, DUNE, "Dune", "Frank Herbert", 1965, 1, D(2026, 1, 1))
        catalog.add_book(self.s, EMMA, "Emma", "Jane Austen", 1815, 2, D(2026, 1, 1))
        self.ann = members.register(self.s, "Ann Lee", "ann@x.org", D(2026, 1, 1)).id            # M0001 standard
        self.bo = members.register(self.s, "Bo Diaz", "bo@x.org", D(2026, 1, 1), "premium").id   # M0002
        self.cy = members.register(self.s, "Cy Park", "cy@x.org", D(2026, 1, 1)).id              # M0003

    def tearDown(self):
        self.tmp.cleanup()


class Holds(Base):
    def test_place_only_when_nothing_available(self):
        with self.assertRaises(LibraryError):
            holds.place(self.s, DUNE, self.bo, D(2026, 1, 2))
        loans.checkout(self.s, DUNE, self.ann, D(2026, 1, 2))
        h = holds.place(self.s, DUNE, self.bo, D(2026, 1, 3))
        self.assertEqual((h.id, h.isbn, h.member_id, h.placed, h.state, h.ready_on, h.expires),
                         (1, DUNE, self.bo, D(2026, 1, 3), "waiting", None, None))
        with self.assertRaises(LibraryError):
            holds.place(self.s, DUNE, self.bo, D(2026, 1, 3))      # second hold on the same book
        with self.assertRaises(LibraryError):
            holds.place(self.s, DUNE, self.ann, D(2026, 1, 3))     # has it on loan

    def test_return_makes_first_in_queue_ready(self):
        loan = loans.checkout(self.s, DUNE, self.ann, D(2026, 1, 2))
        first = holds.place(self.s, DUNE, self.bo, D(2026, 1, 3))
        holds.place(self.s, DUNE, self.cy, D(2026, 1, 4))
        _, fee, made = loans.return_book(self.s, loan.id, D(2026, 1, 10))
        self.assertIsNone(fee)
        self.assertEqual([h.id for h in made], [first.id])
        self.assertEqual((first.state, first.ready_on, first.expires), ("ready", D(2026, 1, 10), D(2026, 1, 17)))  # premium: 7 days
        self.assertEqual(catalog.available(self.s, DUNE), 0)
        with self.assertRaises(LibraryError):
            loans.checkout(self.s, DUNE, self.cy, D(2026, 1, 11))  # the copy is kept for Bo
        loans.checkout(self.s, DUNE, self.bo, D(2026, 1, 11))
        self.assertEqual(first.state, "collected")

    def test_expire_passes_copy_on(self):
        loan = loans.checkout(self.s, DUNE, self.bo, D(2026, 1, 2))
        a = holds.place(self.s, DUNE, self.ann, D(2026, 1, 3))
        c = holds.place(self.s, DUNE, self.cy, D(2026, 1, 3))
        loans.return_book(self.s, loan.id, D(2026, 1, 10))
        self.assertEqual(a.expires, D(2026, 1, 13))                # standard: 3 days
        self.assertEqual(holds.expire(self.s, D(2026, 1, 13)), ([], []))
        gone, made = holds.expire(self.s, D(2026, 1, 14))
        self.assertEqual(([h.id for h in gone], [h.id for h in made]), ([a.id], [c.id]))
        self.assertEqual((a.state, c.state, c.expires), ("expired", "ready", D(2026, 1, 17)))

    def test_cancel(self):
        loan = loans.checkout(self.s, DUNE, self.bo, D(2026, 1, 2))
        a = holds.place(self.s, DUNE, self.ann, D(2026, 1, 3))
        c = holds.place(self.s, DUNE, self.cy, D(2026, 1, 4))
        loans.return_book(self.s, loan.id, D(2026, 1, 5))
        with self.assertRaises(LibraryError):
            holds.cancel(self.s, a.id, self.cy, D(2026, 1, 6))     # not Cy's hold
        made = holds.cancel(self.s, a.id, self.ann, D(2026, 1, 6))
        self.assertEqual(([h.id for h in made], a.state, c.state), ([c.id], "cancelled", "ready"))

    def test_persisted(self):
        loans.checkout(self.s, DUNE, self.ann, D(2026, 1, 2))
        holds.place(self.s, DUNE, self.bo, D(2026, 1, 3))
        h = Store(self.path).holds[1]
        self.assertEqual((h.member_id, h.state, h.placed), (self.bo, "waiting", D(2026, 1, 3)))
        raw = json.loads(self.path.read_text())
        self.assertEqual(raw["holds"][0]["state"], "waiting")
        self.assertEqual(raw["next_ids"]["hold"], 2)

    def test_reports_and_notice(self):
        loan = loans.checkout(self.s, DUNE, self.ann, D(2026, 1, 2))
        h = holds.place(self.s, DUNE, self.bo, D(2026, 1, 3))
        holds.place(self.s, DUNE, self.cy, D(2026, 1, 4))
        loans.return_book(self.s, loan.id, D(2026, 1, 5))
        self.assertEqual(reports.holds(self.s).splitlines(), [
            "HOLD  ISBN        MEMBER  STATE    PLACED      EXPIRES",
            "   1  0306406152  M0002   ready    2026-01-03  2026-01-12",
            "   2  0306406152  M0003   waiting  2026-01-04  -"])
        self.assertEqual(reports.inventory(self.s).splitlines()[:2], [
            "ISBN           TITLE  COPIES  OUT  HELD  AVAILABLE",
            "0306406152     Dune        1    0     1          0"])
        self.assertEqual(notices.hold_ready_notice(self.s, h), "To: Bo Diaz <bo@x.org>\nSubject: Ready to collect: Dune\n\n"
                         "\"Dune\" is waiting for you at the desk until 2026-01-12.")
