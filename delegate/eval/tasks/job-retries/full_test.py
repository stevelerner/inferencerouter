import unittest
from jobs import Store
from stats import summary
from worker import run_one


def fail(payload):
    raise ValueError("no " + str(payload))


def ok(payload):
    pass


class T(unittest.TestCase):
    def test_priority(self):
        s = Store()
        s.add("low")
        s.add("high", priority=5)
        s.add("high2", priority=5)
        seen = []
        run_one(s, seen.append)
        self.assertEqual(seen, ["high"])
        self.assertEqual(summary(s), {"pending": 2, "done": 1, "failed": 0})
        run_one(s, seen.append)
        run_one(s, seen.append)
        self.assertEqual(seen, ["high", "high2", "low"])
        self.assertIsNone(run_one(s, seen.append))

    def test_failures(self):
        s = Store()
        x = s.add("x", priority=1, max_attempts=2)
        y = s.add("y", priority=1)
        z = s.add("z", max_attempts=5)
        self.assertEqual(run_one(s, fail), x)
        self.assertEqual((s.get(x)["status"], s.get(x)["attempts"], s.get(x)["error"]), ("pending", 1, "no x"))
        self.assertEqual(run_one(s, ok), y)
        self.assertEqual(run_one(s, fail), x)
        self.assertEqual(s.get(x)["status"], "failed")
        self.assertEqual(run_one(s, fail), z)
        self.assertEqual(run_one(s, ok), z)
        self.assertEqual(s.get(z), {"id": z, "payload": "z", "status": "done", "priority": 0, "attempts": 2,
                                    "error": None})
        self.assertEqual(summary(s), {"pending": 0, "done": 2, "failed": 1})

    def test_interrupt(self):
        s = Store()
        x = s.add("x", max_attempts=1)
        s.add("y")

        def leave(payload):
            raise SystemExit(1)

        with self.assertRaises(SystemExit):
            run_one(s, leave)
        self.assertEqual((s.get(x)["status"], s.get(x)["attempts"]), ("pending", 0))
        self.assertEqual(run_one(s, ok), x)

    def test_validation_and_get(self):
        s = Store()
        for bad in (0, -3, 2.0, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                s.add("x", max_attempts=bad)
        self.assertEqual(summary(s), {"pending": 0, "done": 0, "failed": 0})
        x = s.add("x")
        s.get(x)["priority"] = 99
        self.assertEqual(s.get(x)["priority"], 0)
        with self.assertRaises(KeyError):
            s.get(50)
