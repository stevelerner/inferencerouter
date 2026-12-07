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


class Storage(Base):
    def test_task_has_optional_due_date(self):
        self.assertIsNone(Task(1, "a").due)
        self.assertEqual(Task(1, "a", False, D(2026, 3, 1)).due, D(2026, 3, 1))

    def test_due_saved_as_iso_text_or_null_and_loaded(self):
        s = Store(self.path)
        s.tasks[1] = Task(1, "a", False, D(2026, 3, 1))
        s.tasks[2] = Task(2, "b")
        s.next_id = 3
        s.save()
        rows = json.loads(self.path.read_text())["tasks"]
        self.assertEqual([r["due"] for r in rows], ["2026-03-01", None])
        loaded = Store(self.path).tasks
        self.assertEqual((loaded[1].due, loaded[2].due), (D(2026, 3, 1), None))

    def test_old_file_without_due_loads(self):
        self.path.write_text(json.dumps({"next_id": 2, "tasks": [{"id": 1, "title": "a", "done": False}]}))
        self.assertIsNone(Store(self.path).tasks[1].due)
