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


class Service(Base):
    def test_add_with_due(self):
        s = Store(self.path)
        t = service.add(s, "pay rent", due="2026-03-01")
        self.assertEqual(Store(self.path).tasks[t.id].due, D(2026, 3, 1))
        self.assertIsNone(service.add(s, "no date").due)

    def test_bad_dates_are_refused(self):
        s = Store(self.path)
        for bad in ["2026-3-1", "20260301", "2026-02-30", "2026-03-01 ", "tomorrow"]:
            with self.subTest(bad=bad), self.assertRaises(service.TodoError):
                service.add(s, "x", due=bad)
        self.assertEqual(s.tasks, {})

    def test_overdue_sorted_by_due_then_id(self):
        s = Store(self.path)
        service.add(s, "a", due="2026-03-05")
        service.add(s, "b", due="2026-03-01")
        service.add(s, "c", due="2026-03-05")
        service.add(s, "d", due="2026-03-10")
        service.add(s, "e")
        done = service.add(s, "f", due="2026-01-01")
        service.complete(s, done.id)
        self.assertEqual([t.title for t in service.overdue(s, D(2026, 3, 10))], ["b", "a", "c"])

    def test_snooze(self):
        s = Store(self.path)
        t = service.add(s, "a", due="2026-02-27")
        service.snooze(s, t.id, 3)
        self.assertEqual(Store(self.path).tasks[t.id].due, D(2026, 3, 2))
        for bad in [(t.id, 0), (service.add(s, "no date").id, 1), (99, 1)]:
            with self.subTest(bad=bad), self.assertRaises(service.TodoError):
                service.snooze(s, *bad)
