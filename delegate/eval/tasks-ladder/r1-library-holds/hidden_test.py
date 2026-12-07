import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from library import catalog, holds, loans, members, policy
from library.cli import main
from library.errors import LibraryError
from library.store import Store

D = datetime.date
DUNE, EMMA = "0306406152", "9780306406157"


class Hidden(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "lib.json"
        self.s = Store(self.path)
        catalog.add_book(self.s, DUNE, "Dune", "Frank Herbert", 1965, 1, D(2026, 1, 1))
        catalog.add_book(self.s, EMMA, "Emma", "Jane Austen", 1815, 2, D(2026, 1, 1))
        self.m = [members.register(self.s, f"P{i}", f"p{i}@x.org", D(2026, 1, 1), t).id
                  for i, t in enumerate(["standard", "premium", "standard", "staff", "standard"])]

    def tearDown(self):
        self.tmp.cleanup()

    def test_tier_fields(self):
        self.assertEqual([(policy.TIERS[t].hold_days, policy.TIERS[t].max_holds) for t in ("standard", "premium", "staff")],
                         [(3, 3), (7, 10), (7, 20)])

    def test_queue_order_by_placed_then_id(self):
        loans.checkout(self.s, DUNE, self.m[0], D(2026, 1, 2))
        late = holds.place(self.s, DUNE, self.m[1], D(2026, 1, 9))
        early = holds.place(self.s, DUNE, self.m[2], D(2026, 1, 5))
        same = holds.place(self.s, DUNE, self.m[3], D(2026, 1, 5))
        self.assertEqual([h.id for h in holds.queue(self.s, DUNE)], [early.id, same.id, late.id])
        _, _, made = loans.return_book(self.s, 1, D(2026, 1, 10))
        self.assertEqual([h.id for h in made], [early.id])

    def test_two_copies_two_holds(self):
        l1 = loans.checkout(self.s, EMMA, self.m[0], D(2026, 1, 2))
        l2 = loans.checkout(self.s, EMMA, self.m[1], D(2026, 1, 2))
        a = holds.place(self.s, EMMA, self.m[2], D(2026, 1, 3))
        b = holds.place(self.s, EMMA, self.m[3], D(2026, 1, 3))
        loans.return_book(self.s, l1.id, D(2026, 1, 4))
        self.assertEqual((a.state, b.state), ("ready", "waiting"))
        _, _, made = loans.return_book(self.s, l2.id, D(2026, 1, 6))
        self.assertEqual((made, b.state, b.expires), ([b], "ready", D(2026, 1, 13)))   # staff: 7 days
        self.assertEqual((catalog.available(self.s, EMMA), holds.on_shelf(self.s, EMMA)), (0, 2))

    def test_return_without_queue(self):
        l1 = loans.checkout(self.s, DUNE, self.m[0], D(2026, 1, 2))
        self.assertEqual(loans.return_book(self.s, l1.id, D(2026, 1, 3))[2], [])
        self.assertEqual(catalog.available(self.s, DUNE), 1)

    def test_limits_and_inactive(self):
        for isbn in (DUNE, EMMA):
            loans.checkout(self.s, isbn, self.m[1], D(2026, 1, 2))
        loans.checkout(self.s, EMMA, self.m[3], D(2026, 1, 2))
        catalog.add_book(self.s, "0-19-852663-6", "Gamma", "G", 1990, 1, D(2026, 1, 1))
        catalog.add_book(self.s, "0-262-03384-4", "Delta", "D", 1990, 1, D(2026, 1, 1))
        loans.checkout(self.s, "0198526636", self.m[1], D(2026, 1, 2))
        loans.checkout(self.s, "0262033844", self.m[1], D(2026, 1, 2))
        for isbn in (DUNE, EMMA, "0198526636"):
            holds.place(self.s, isbn, self.m[0], D(2026, 1, 3))
        with self.assertRaises(LibraryError):
            holds.place(self.s, "0262033844", self.m[0], D(2026, 1, 3))      # standard max 3
        members.deactivate(self.s, self.m[4])
        with self.assertRaises(LibraryError):
            holds.place(self.s, DUNE, self.m[4], D(2026, 1, 3))
        with self.assertRaises(LibraryError):
            holds.place(self.s, "9999999999999", self.m[2], D(2026, 1, 3))

    def test_remove_and_deactivate_refused(self):
        loan = loans.checkout(self.s, DUNE, self.m[0], D(2026, 1, 2))
        holds.place(self.s, DUNE, self.m[2], D(2026, 1, 3))
        loans.return_book(self.s, loan.id, D(2026, 1, 4))
        with self.assertRaises(LibraryError):
            catalog.remove_book(self.s, DUNE)
        with self.assertRaises(LibraryError):
            members.deactivate(self.s, self.m[2])

    def test_hold_shelf_copy_allows_new_holds_and_respects_loan_rules(self):
        loan = loans.checkout(self.s, DUNE, self.m[0], D(2026, 1, 2))
        a = holds.place(self.s, DUNE, self.m[2], D(2026, 1, 3))
        loans.return_book(self.s, loan.id, D(2026, 1, 4))
        b = holds.place(self.s, DUNE, self.m[0], D(2026, 1, 4))       # nothing available: the copy is on the shelf
        self.assertEqual(b.state, "waiting")
        self.s.members[self.m[2]].tier = "standard"
        for i, isbn in enumerate(["0198526636", "0262033844", "0131103628", "0201633612", "0596007124"]):
            catalog.add_book(self.s, isbn, f"B{i}", "X", 2000, 1, D(2026, 1, 1))
            loans.checkout(self.s, isbn, self.m[2], D(2026, 1, 4))
        with self.assertRaises(LibraryError):
            loans.checkout(self.s, DUNE, self.m[2], D(2026, 1, 5))
        self.assertEqual(a.state, "ready")

    def test_cancel_cases(self):
        loan = loans.checkout(self.s, DUNE, self.m[0], D(2026, 1, 2))
        a = holds.place(self.s, DUNE, self.m[2], D(2026, 1, 3))
        b = holds.place(self.s, DUNE, self.m[3], D(2026, 1, 3))
        self.assertEqual(holds.cancel(self.s, b.id, self.m[3], D(2026, 1, 3)), [])     # waiting: nothing to pass on
        self.assertEqual(b.state, "cancelled")
        with self.assertRaises(LibraryError):
            holds.cancel(self.s, b.id, self.m[3], D(2026, 1, 3))                       # not open any more
        loans.return_book(self.s, loan.id, D(2026, 1, 4))
        loans.checkout(self.s, DUNE, self.m[2], D(2026, 1, 4))
        with self.assertRaises(LibraryError):
            holds.cancel(self.s, a.id, self.m[2], D(2026, 1, 5))                       # collected
        with self.assertRaises(LibraryError):
            holds.cancel(self.s, 99, self.m[2], D(2026, 1, 5))

    def test_expire_several_books(self):
        l1 = loans.checkout(self.s, DUNE, self.m[1], D(2026, 1, 2))
        l2 = loans.checkout(self.s, EMMA, self.m[1], D(2026, 1, 2))
        l3 = loans.checkout(self.s, EMMA, self.m[3], D(2026, 1, 2))
        hd = holds.place(self.s, DUNE, self.m[0], D(2026, 1, 3))
        he = holds.place(self.s, EMMA, self.m[2], D(2026, 1, 3))
        he2 = holds.place(self.s, EMMA, self.m[4], D(2026, 1, 3))
        loans.return_book(self.s, l2.id, D(2026, 1, 4))
        loans.return_book(self.s, l1.id, D(2026, 1, 5))
        gone, made = holds.expire(self.s, D(2026, 1, 9))
        self.assertEqual([h.id for h in gone], [hd.id, he.id])
        self.assertEqual([h.id for h in made], [he2.id])
        self.assertEqual(Store(self.path).holds[he2.id].expires, D(2026, 1, 12))
        self.assertEqual(catalog.available(self.s, DUNE), 1)

    def test_old_file_loads(self):
        raw = json.loads(self.path.read_text())
        raw.pop("holds", None)
        raw["next_ids"].pop("hold", None)
        self.path.write_text(json.dumps(raw))
        s = Store(self.path)
        self.assertEqual(s.holds, {})
        loans.checkout(s, DUNE, self.m[0], D(2026, 1, 2))
        self.assertEqual(holds.place(s, DUNE, self.m[1], D(2026, 1, 2)).id, 1)

    def test_cli_cancel_promotes_and_errors(self):
        db = str(self.path)
        def cli(today, *args):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(["--db", db, "--today", today, *args])
            return code, out.getvalue()
        cli("2026-01-02", "checkout", DUNE, self.m[0])
        cli("2026-01-02", "place-hold", DUNE, self.m[1])
        cli("2026-01-02", "place-hold", DUNE, self.m[2])
        cli("2026-01-03", "return", "1")
        self.assertEqual(cli("2026-01-04", "cancel-hold", "1", self.m[1]), (0, f"hold 2 ready for {self.m[2]}\n"))
        self.assertEqual(cli("2026-01-04", "place-hold", EMMA, self.m[1])[0], 1)
        self.assertEqual(cli("2026-01-30", "expire-holds"), (0, "expired 1\n"))
