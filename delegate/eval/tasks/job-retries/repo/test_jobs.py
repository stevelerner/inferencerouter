import unittest
from jobs import Store
from stats import summary
from worker import run_one


class T(unittest.TestCase):
    def test_priority(self):
        s = Store()
        s.add("low")
        s.add("high", priority=5)
        seen = []
        run_one(s, seen.append)
        self.assertEqual(seen, ["high"])
        self.assertEqual(summary(s), {"pending": 1, "done": 1, "failed": 0})
