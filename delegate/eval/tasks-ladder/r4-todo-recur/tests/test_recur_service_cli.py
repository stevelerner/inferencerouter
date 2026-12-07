import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from todo import report, service
from todo.cli import main
from todo.store import Store

D = datetime.date


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "todo.json"

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", str(self.path), *args])
        return code, out.getvalue()


class Service(Base):
    def test_add_and_persist(self):
        s = Store(self.path)
        t = service.add(s, "Rent", "2027-01-31", "Monthly on day 31")
        self.assertEqual(t.repeat, "monthly on day 31")
        self.assertEqual(Store(self.path).tasks[t.id].repeat, "monthly on day 31")
        with self.assertRaises(service.TodoError):
            service.add(s, "x", None, "every day")
        with self.assertRaises(service.TodoError):
            service.add(s, "x", "2027-01-01", "every blue moon")

    def test_complete_creates_next(self):
        s = Store(self.path)
        t = service.add(s, "Rent", "2027-01-31", "monthly on day 31")
        nxt = service.complete(s, t.id)
        self.assertEqual((nxt.id, nxt.title, nxt.due, nxt.repeat, nxt.done), (2, "Rent", D(2027, 2, 28), "monthly on day 31", False))
        self.assertTrue(Store(self.path).tasks[1].done)
        self.assertIsNone(service.complete(s, service.add(s, "once").id))

    def test_upcoming(self):
        s = Store(self.path)
        t = service.add(s, "Standup", "2026-12-11", "every weekday")
        self.assertEqual(service.upcoming(s, t.id, 2), [D(2026, 12, 14), D(2026, 12, 15)])

    def test_render(self):
        s = Store(self.path)
        service.add(s, "Rent", "2027-01-31", "monthly on day 31")
        self.assertEqual(report.render(service.open_tasks(s)), "   1 [ ] Rent  due 2027-01-31  (repeat)")

    def test_cli(self):
        self.assertEqual(self.cli("add", "Gym", "--due", "2026-12-07", "--repeat", "every week on mon,thu"), (0, "1\n"))
        self.assertEqual(self.cli("done", "1"), (0, "next: 2 due 2026-12-10\n"))
        self.assertEqual(self.cli("upcoming", "2", "2"), (0, "2026-12-14\n2026-12-17\n"))
        self.assertEqual(self.cli("add", "x", "--repeat", "every day")[0], 1)
