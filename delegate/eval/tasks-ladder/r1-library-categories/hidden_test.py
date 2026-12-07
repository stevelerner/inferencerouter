import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from library import catalog, importer, loans, members, stats, validation
from library.cli import main
from library.errors import LibraryError
from library.store import Store

D = datetime.date
DUNE, EMMA, ATLAS = "0306406152", "9780306406157", "0198526636"


class Hidden(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "lib.json"
        self.s = Store(self.path)
        catalog.add_book(self.s, DUNE, "Dune", "Frank Herbert", 1965, 2, D(2026, 1, 1))
        catalog.add_book(self.s, EMMA, "Emma", "Jane Austen", 1815, 3, D(2026, 1, 1), "children")
        self.kid = members.register(self.s, "Kit Kim", "kit@x.org", D(2026, 1, 1), "junior").id
        self.staff = members.register(self.s, "Sam", "sam@x.org", D(2026, 1, 1), "staff").id
        self.std = members.register(self.s, "Ann", "ann@x.org", D(2026, 1, 1)).id

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_category(self):
        self.assertEqual(validation.check_category("  Adult\t"), "adult")
        for bad in ["", "adults", "child", None, 3, "ｃhildren"]:
            with self.assertRaises(LibraryError, msg=bad):
                validation.check_category(bad)

    def test_old_file_defaults_to_adult(self):
        raw = json.loads(self.path.read_text())
        for b in raw["books"]:
            b.pop("category", None)
        self.path.write_text(json.dumps(raw))
        self.assertEqual({b.category for b in Store(self.path).books.values()}, {"adult"})

    def test_junior_limits(self):
        l = loans.checkout(self.s, EMMA, self.kid, D(2026, 1, 1))
        self.assertEqual(loans.renew(self.s, l.id, D(2026, 1, 2)).due, D(2026, 1, 29))
        with self.assertRaises(LibraryError):
            loans.renew(self.s, l.id, D(2026, 1, 3))                       # junior: one renewal
        members.change_tier(self.s, self.kid, "standard")
        loans.checkout(self.s, DUNE, self.kid, D(2026, 1, 4))               # no longer junior

    def test_staff_children_renewal_capped(self):
        l = loans.checkout(self.s, EMMA, self.staff, D(2026, 1, 1))
        self.assertEqual(l.due, D(2026, 1, 15))
        self.assertEqual(loans.renew(self.s, l.id, D(2026, 1, 2)).due, D(2026, 1, 29))
        l2 = loans.checkout(self.s, DUNE, self.staff, D(2026, 1, 1))
        self.assertEqual(loans.renew(self.s, l2.id, D(2026, 1, 2)).due, D(2026, 3, 26))

    def test_category_change_affects_renewal_not_existing_due(self):
        l = loans.checkout(self.s, DUNE, self.std, D(2026, 1, 1))
        self.assertEqual(l.due, D(2026, 1, 22))
        catalog.set_category(self.s, DUNE, "children")
        self.assertEqual(l.due, D(2026, 1, 22))
        self.assertEqual(loans.renew(self.s, l.id, D(2026, 1, 2)).due, D(2026, 2, 5))

    def test_reference_failure_changes_nothing(self):
        catalog.set_category(self.s, DUNE, "reference")
        with self.assertRaises(LibraryError):
            loans.checkout(self.s, DUNE, self.staff, D(2026, 1, 1))
        self.assertEqual(Store(self.path).loans, {})
        with self.assertRaises(LibraryError):
            catalog.set_category(self.s, "0262033844", "adult")             # unknown book

    def test_search_category_validated_and_combined(self):
        catalog.tag(self.s, EMMA, "classic")
        catalog.tag(self.s, DUNE, "classic")
        self.assertEqual([b.isbn for b in catalog.search(self.s, "", "any", "classic", "CHILDREN")], [EMMA])
        self.assertEqual([b.isbn for b in catalog.search(self.s, "frank", "author", None, None)], [DUNE])
        with self.assertRaises(LibraryError):
            catalog.search(self.s, category="kids")

    def test_stats_skip_removed_books(self):
        l = loans.checkout(self.s, DUNE, self.std, D(2026, 1, 1))
        loans.checkout(self.s, EMMA, self.std, D(2026, 1, 1))
        loans.checkout(self.s, EMMA, self.kid, D(2026, 1, 1))
        self.assertEqual(stats.loans_by_category(self.s), {"adult": 1, "children": 2})
        loans.return_book(self.s, l.id, D(2026, 1, 2))
        catalog.remove_book(self.s, DUNE)
        self.assertEqual(stats.loans_by_category(self.s), {"children": 2})

    def test_import_without_category_column_and_case(self):
        csv = Path(self.tmp.name) / "b.csv"
        csv.write_text("isbn,title,author,year\n0198526636,Atlas,M C,2001\n")
        self.assertEqual(importer.import_books(self.s, csv, D(2026, 1, 1)), (1, []))
        self.assertEqual(self.s.books[ATLAS].category, "adult")
        csv.write_text("isbn,title,author,year,category\n0262033844,Algo,C L R S,1990, Reference \n")
        importer.import_books(self.s, csv, D(2026, 1, 1))
        self.assertEqual(self.s.books["0262033844"].category, "reference")

    def test_cli_defaults(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--db", str(self.path), "--today", "2026-01-01", "add-book", "0198526636", "Atlas",
                                   "M C", "2001"]), 0)
            self.assertEqual(main(["--db", str(self.path), "--today", "2026-01-01", "add-book", "0262033844", "Algo",
                                   "C", "1990", "--category", "maps"]), 1)
            self.assertEqual(main(["--db", str(self.path), "--today", "2026-01-01", "search", "--category", "maps"]), 1)
        self.assertEqual(Store(self.path).books[ATLAS].category, "adult")
