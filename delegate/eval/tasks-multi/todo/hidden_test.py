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


class Hidden(Base):
    def test_more_bad_dates(self):
        s = Store(self.path)
        for bad in ["2026-03-01\n", " 2026-03-01", "２０２６-03-01", "2026-03-1", "2026/03/01", ""]:
            with self.subTest(bad=bad), self.assertRaises(service.TodoError):
                service.add(s, "x", due=bad)

    def test_due_today_is_not_overdue(self):
        s = Store(self.path)
        service.add(s, "a", due="2026-03-05")
        self.assertEqual(service.overdue(s, D(2026, 3, 5)), [])
        from todo.report import render
        self.assertEqual(render(list(s.tasks.values()), D(2026, 3, 5)), "   1 [ ] a  due 2026-03-05")

    def test_done_task_is_never_marked(self):
        from todo.report import render
        self.assertEqual(render([Task(3, "x", True, D(2026, 1, 1))], D(2026, 3, 5)), "   3 [x] x  due 2026-01-01")

    def test_render_without_today_has_no_marks(self):
        from todo.report import render
        self.assertEqual(render([Task(1, "a", False, D(2020, 1, 1))]), "   1 [ ] a  due 2020-01-01")

    def test_snooze_across_month_and_year(self):
        s = Store(self.path)
        t = service.add(s, "a", due="2026-12-30")
        service.snooze(s, t.id, 5)
        self.assertEqual(s.tasks[t.id].due, D(2027, 1, 4))

    def test_cli_list_marks_overdue(self):
        self.cli("add", "a", "--due", "2026-03-01")
        self.cli("add", "b")
        code, out = self.cli("--today", "2026-03-05", "list")
        self.assertEqual(out.splitlines(), ["   1 [ ] a  due 2026-03-01 !", "   2 [ ] b"])

    def test_cli_bad_today_and_bad_snooze(self):
        self.cli("add", "a", "--due", "2026-03-01")
        self.assertEqual(self.cli("--today", "2026-3-5", "overdue")[0], 1)
        self.assertEqual(self.cli("snooze", "1", "0")[0], 1)

    def test_saved_file_has_null_due(self):
        s = Store(self.path)
        service.add(s, "a")
        self.assertEqual(json.loads(self.path.read_text())["tasks"][0]["due"], None)
