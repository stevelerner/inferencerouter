import datetime, json, tempfile, unittest
from pathlib import Path

from library import catalog, export, loans, members, policy, reports, stats
from library.errors import LibraryError
from library.store import Store

D = datetime.date
DUNE, EMMA, ATLAS = "0306406152", "9780306406157", "0198526636"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "lib.json"
        self.s = Store(self.path)
        catalog.add_book(self.s, DUNE, "Dune", "Frank Herbert", 1965, 2, D(2026, 1, 1))
        catalog.add_book(self.s, EMMA, "Emma", "Jane Austen", 1815, 2, D(2026, 1, 1), "children")
        catalog.add_book(self.s, ATLAS, "Atlas", "Map Co", 2001, 1, D(2026, 1, 1), "Reference")
        self.ann = members.register(self.s, "Ann Lee", "ann@x.org", D(2026, 1, 1)).id                 # standard
        self.kid = members.register(self.s, "Kit Kim", "kit@x.org", D(2026, 1, 1), "junior").id
        self.bo = members.register(self.s, "Bo Diaz", "bo@x.org", D(2026, 1, 1), "premium").id

    def tearDown(self):
        self.tmp.cleanup()


class Categories(Base):
    def test_stored(self):
        self.assertEqual([self.s.books[i].category for i in (DUNE, EMMA, ATLAS)], ["adult", "children", "reference"])
        self.assertEqual(Store(self.path).books[ATLAS].category, "reference")
        self.assertEqual({b["isbn"]: b["category"] for b in json.loads(self.path.read_text())["books"]}[DUNE], "adult")
        with self.assertRaises(LibraryError):
            catalog.add_book(self.s, "0262033844", "X", "Y", 2000, 1, D(2026, 1, 1), "comics")

    def test_rules(self):
        with self.assertRaises(LibraryError):
            loans.checkout(self.s, ATLAS, self.ann, D(2026, 1, 2))            # reference: never lent
        with self.assertRaises(LibraryError):
            loans.checkout(self.s, DUNE, self.kid, D(2026, 1, 2))             # junior: children's books only
        kid_loan = loans.checkout(self.s, EMMA, self.kid, D(2026, 1, 2))
        self.assertEqual(kid_loan.due, D(2026, 1, 16))                        # junior: 14 days
        bo_loan = loans.checkout(self.s, EMMA, self.bo, D(2026, 1, 2))
        self.assertEqual(bo_loan.due, D(2026, 1, 16))                         # children's books: at most 14 days
        self.assertEqual(loans.renew(self.s, bo_loan.id, D(2026, 1, 3)).due, D(2026, 1, 30))
        self.assertEqual(loans.checkout(self.s, DUNE, self.bo, D(2026, 1, 2)).due, D(2026, 1, 30))   # premium: 28

    def test_policy_helpers(self):
        self.assertEqual(policy.TIERS["junior"], policy.Tier(3, 14, 1, 0, 0, 0))
        self.assertEqual(policy.loan_days("staff", "children"), 14)
        self.assertEqual(policy.loan_days("staff", "adult"), 42)
        self.assertEqual([policy.may_borrow(t, c) for t, c in [("junior", "adult"), ("junior", "children"),
                          ("staff", "reference"), ("standard", "adult")]], [False, True, False, True])

    def test_set_category_and_search(self):
        loans.checkout(self.s, DUNE, self.ann, D(2026, 1, 2))
        with self.assertRaises(LibraryError):
            catalog.set_category(self.s, DUNE, "reference")                   # on loan
        catalog.set_category(self.s, DUNE, " CHILDREN ")
        self.assertEqual(self.s.books[DUNE].category, "children")
        self.assertEqual([b.isbn for b in catalog.search(self.s, category="children")], [DUNE, EMMA])

    def test_reports_export_stats(self):
        loans.checkout(self.s, EMMA, self.kid, D(2026, 1, 2))
        self.assertEqual(reports.inventory(self.s).splitlines(), [
            "ISBN           TITLE  CATEGORY   COPIES  OUT  AVAILABLE",
            "0198526636     Atlas  reference       1    0          1",
            "0306406152     Dune   adult           2    0          2",
            "9780306406157  Emma   children        2    1          1"])
        self.assertEqual(export.books_csv(self.s).splitlines()[:2], [
            "isbn,title,author,year,category,copies,available,tags", "0198526636,Atlas,Map Co,2001,reference,1,1,"])
        self.assertEqual(stats.loans_by_category(self.s), {"children": 1})
