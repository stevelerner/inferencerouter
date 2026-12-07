import os, tempfile, unittest
from todos import TodoStore


class T(unittest.TestCase):
    def test_status(self):
        with tempfile.TemporaryDirectory() as d:
            s = TodoStore(os.path.join(d, "t.json"))
            first = s.add("a")
            s.set_status(first, "doing")
            self.assertEqual(s.list(), [{"id": 1, "title": "a", "status": "doing"}])
