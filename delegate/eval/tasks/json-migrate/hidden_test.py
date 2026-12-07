import json, os, tempfile, unittest
from unittest import mock
from todos import TodoStore


class H(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.path = os.path.join(tmp.name, "t.json")

    def write(self, data):
        with open(self.path, "w") as f:
            json.dump(data, f)

    def read(self):
        with open(self.path) as f:
            return f.read()

    def test_old_file(self):
        self.write([{"title": "x", "done": True}, {"title": "y", "done": False}])
        before = self.read()
        s = TodoStore(self.path)
        self.assertEqual(s.list(), [{"id": 1, "title": "x", "status": "done"}, {"id": 2, "title": "y", "status": "open"}])
        self.assertEqual(self.read(), before)
        self.assertEqual(s.add("z"), 3)
        data = json.loads(self.read())
        self.assertEqual((data["version"], data["next_id"], len(data["items"])), (2, 4, 3))

    def test_ids_not_reused(self):
        s = TodoStore(self.path)
        self.assertEqual(s.list(), [])
        self.assertFalse(os.path.exists(self.path))
        s.add("a")
        s.remove(s.add("b"))
        s = TodoStore(self.path)
        self.assertEqual(s.add("c"), 3)
        self.assertEqual([i["id"] for i in TodoStore(self.path).list()], [1, 3])

    def test_errors_and_copies(self):
        s = TodoStore(self.path)
        s.add("a")
        for call in (lambda: s.set_status(9, "done"), lambda: s.remove(9)):
            with self.assertRaises(KeyError):
                call()
        with self.assertRaises(ValueError):
            s.set_status(1, "Done")
        s.list()[0]["title"] = "mutated"
        self.assertEqual(s.list("open"), [{"id": 1, "title": "a", "status": "open"}])
        self.assertEqual(s.list("done"), [])

    def test_unknown_version(self):
        self.write({"version": 3, "next_id": 1, "items": []})
        before = self.read()
        with self.assertRaises(ValueError):
            TodoStore(self.path)
        self.assertEqual(self.read(), before)

    def test_atomic(self):
        s = TodoStore(self.path)
        s.add("a")
        before, items = self.read(), s.list()
        for call in (lambda: s.add("b"), lambda: s.set_status(1, "done"), lambda: s.remove(1)):
            with mock.patch("os.replace", side_effect=OSError("disk")), self.assertRaises(OSError):
                call()
            self.assertEqual((self.read(), s.list(), os.listdir(self.dir)), (before, items, ["t.json"]))
        self.assertEqual(s.add("b"), 2)
