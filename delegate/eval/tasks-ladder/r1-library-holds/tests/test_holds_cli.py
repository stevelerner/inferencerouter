import contextlib, io, tempfile, unittest
from pathlib import Path

from library.cli import main


class HoldsCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "lib.json")

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, today, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", self.db, "--today", today, *args])
        return code, out.getvalue(), err.getvalue()

    def test_flow(self):
        self.cli("2026-01-01", "add-book", "0-306-40615-2", "Dune", "Frank Herbert", "1965")
        self.cli("2026-01-01", "register", "Ann Lee", "ann@x.org")
        self.cli("2026-01-01", "register", "Bo Diaz", "bo@x.org")
        self.cli("2026-01-01", "checkout", "0306406152", "M0001")
        self.assertEqual(self.cli("2026-01-02", "place-hold", "0306406152", "M0002")[:2], (0, "hold 1\n"))
        self.assertEqual(self.cli("2026-01-05", "return", "1")[:2], (0, "returned\nhold 1 ready for M0002\n"))
        self.assertEqual(self.cli("2026-01-05", "holds")[1].splitlines()[1],
                         "   1  0306406152  M0002   ready  2026-01-02  2026-01-08")
        self.assertEqual(self.cli("2026-01-09", "expire-holds")[:2], (0, "expired 1\n"))
        code, _, err = self.cli("2026-01-09", "cancel-hold", "1", "M0002")
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("error:"))
