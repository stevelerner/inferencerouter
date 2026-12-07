import contextlib, io, tempfile, unittest
from pathlib import Path

from library.cli import main


class CategoriesCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "lib.json")

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", self.db, "--today", "2026-01-01", *args])
        return code, out.getvalue()

    def test_flow(self):
        self.assertEqual(self.cli("add-book", "0-306-40615-2", "Dune", "Frank Herbert", "1965", "--category", "children"),
                         (0, "added 0306406152\n"))
        self.cli("add-book", "978-0-306-40615-7", "Emma", "Jane Austen", "1815")
        self.assertEqual(self.cli("search", "--category", "children")[1], "0306406152  Dune / Frank Herbert (1965)\n")
        self.assertEqual(self.cli("set-category", "9780306406157", "reference")[0], 0)
        self.assertEqual(self.cli("set-category", "9780306406157", "poetry")[0], 1)
        self.cli("register", "Kit Kim", "kit@x.org", "--tier", "junior")
        self.assertEqual(self.cli("checkout", "0306406152", "M0001"), (0, "loan 1 due 2026-01-15\n"))
        self.assertEqual(self.cli("checkout", "9780306406157", "M0001")[0], 1)
        self.assertIn("loans by category: {'children': 1}", self.cli("stats")[1])

    def test_import_category_column(self):
        csv = Path(self.tmp.name) / "books.csv"
        csv.write_text("isbn,title,author,year,copies,category\n0306406152,Dune,F H,1965,1,children\n"
                       "9780306406157,Emma,J A,1815,1,\n0198526636,Atlas,M C,2001,1,maps\n")
        self.assertEqual(self.cli("import-books", str(csv)), (0, "imported 2 books, 1 problems\n"))
        self.assertIn("0306406152,Dune,F H,1965,children,", self.cli("export", "books")[1])
        self.assertIn("9780306406157,Emma,J A,1815,adult,", self.cli("export", "books")[1])
