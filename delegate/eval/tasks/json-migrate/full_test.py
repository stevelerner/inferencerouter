import json, os, tempfile, unittest
from unittest import mock
from todos import TodoStore


class T(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.path = os.path.join(tmp.name, "list.json")

    def dump(self, data):
        with open(self.path, "w") as f:
            json.dump(data, f)

    def text(self):
        with open(self.path) as f:
            return f.read()

    def test_status(self):
        s = TodoStore(self.path)
        first = s.add("a")
        s.set_status(first, "doing")
        self.assertEqual(s.list(), [{"id": 1, "title": "a", "status": "doing"}])
        self.assertEqual(s.list("doing"), s.list())
        self.assertEqual(s.list("open"), [])
        s.list()[0]["status"] = "x"
        self.assertEqual(s.list()[0]["status"], "doing")

    def test_old_file(self):
        self.dump([{"title": "p", "done": False}, {"title": "q", "done": True}])
        before = self.text()
        s = TodoStore(self.path)
        self.assertEqual([(i["id"], i["status"]) for i in s.list()], [(1, "open"), (2, "done")])
        self.assertEqual(self.text(), before)
        s.set_status(1, "doing")
        self.assertEqual(json.loads(self.text()), {"version": 2, "next_id": 3, "items": [
            {"id": 1, "title": "p", "status": "doing"}, {"id": 2, "title": "q", "status": "done"}]})

    def test_errors_and_ids(self):
        s = TodoStore(self.path)
        self.assertFalse(os.path.exists(self.path))
        s.remove(s.add("gone"))
        s = TodoStore(self.path)
        self.assertEqual(s.add("next"), 2)
        for call in (lambda: s.set_status(1, "done"), lambda: s.remove(1)):
            with self.assertRaises(KeyError):
                call()
        with self.assertRaises(ValueError):
            s.set_status(2, "later")

    def test_unknown_version(self):
        self.dump({"version": 9, "items": []})
        before = self.text()
        with self.assertRaises(ValueError):
            TodoStore(self.path)
        self.assertEqual(self.text(), before)

    def test_atomic(self):
        s = TodoStore(self.path)
        s.add("keep")
        before, items = self.text(), s.list()
        for call in (lambda: s.set_status(1, "doing"), lambda: s.add("no"), lambda: s.remove(1)):
            with mock.patch("os.replace", side_effect=OSError("full")), self.assertRaises(OSError):
                call()
            self.assertEqual((self.text(), s.list(), os.listdir(self.dir)), (before, items, ["list.json"]))
