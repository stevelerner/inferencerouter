import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from todo import service
from todo.cli import main
from todo.models import Task
from todo.store import Store

D = datetime.date


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "db.json"

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", str(self.path), *args])
        return code, out.getvalue()


class ReportAndCli(Base):
    def test_render_due_and_overdue_mark(self):
        from todo.report import render
        tasks = [Task(1, "a", False, D(2026, 3, 1)), Task(2, "b", False, D(2026, 3, 9)), Task(12, "c")]
        self.assertEqual(render(tasks, D(2026, 3, 5)).splitlines(),
                         ["   1 [ ] a  due 2026-03-01 !", "   2 [ ] b  due 2026-03-09", "  12 [ ] c"])

    def test_cli_add_overdue_snooze(self):
        self.assertEqual(self.cli("add", "a", "--due", "2026-03-01")[1].strip(), "1")
        self.cli("add", "b", "--due", "2026-03-20")
        code, out = self.cli("--today", "2026-03-05", "overdue")
        self.assertEqual((code, out.splitlines()), (0, ["   1 [ ] a  due 2026-03-01 !"]))
        self.assertEqual(self.cli("snooze", "1", "7")[0], 0)
        self.assertEqual(self.cli("--today", "2026-03-05", "overdue")[1].strip(), "")
        self.assertEqual(self.cli("add", "c", "--due", "2026-13-01")[0], 1)
