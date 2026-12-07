import unittest
from jobs import Store
from stats import summary
from worker import run_one


def boom(payload):
    raise RuntimeError("boom " + payload)


class H(unittest.TestCase):
    def test_order(self):
        s = Store()
        for name, priority in (("a", 0), ("b", 2), ("c", 2), ("d", -1)):
            s.add(name, priority)
        seen = []
        while run_one(s, seen.append) is not None:
            pass
        self.assertEqual(seen, ["b", "c", "a", "d"])

    def test_retry_goes_behind(self):
        s = Store()
        a = s.add("a", max_attempts=2)
        b = s.add("b")
        self.assertEqual(run_one(s, boom), a)
        self.assertEqual(s.get(a), {"id": a, "payload": "a", "status": "pending", "priority": 0, "attempts": 1,
                                    "error": "boom a"})
        self.assertEqual(run_one(s, lambda p: None), b)
        self.assertEqual(run_one(s, boom), a)
        self.assertEqual((s.get(a)["status"], s.get(a)["attempts"]), ("failed", 2))
        self.assertIsNone(run_one(s, boom))
        self.assertEqual(summary(s), {"pending": 0, "done": 1, "failed": 1})

    def test_success_clears_error(self):
        s = Store()
        a = s.add("a", max_attempts=3)
        run_one(s, boom)
        run_one(s, lambda p: None)
        self.assertEqual((s.get(a)["status"], s.get(a)["attempts"], s.get(a)["error"]), ("done", 2, None))

    def test_interrupt(self):
        s = Store()
        a, _ = s.add("a"), s.add("b")

        def stop(payload):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            run_one(s, stop)
        self.assertEqual((s.get(a)["status"], s.get(a)["attempts"]), ("pending", 0))
        self.assertEqual(run_one(s, lambda p: None), a)

    def test_validation_and_copies(self):
        s = Store()
        for bad in (0, -1, 1.5, "2"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                s.add("x", max_attempts=bad)
        self.assertEqual(summary(s), {"pending": 0, "done": 0, "failed": 0})
        a = s.add("x")
        s.get(a)["status"] = "done"
        self.assertEqual(s.get(a)["status"], "pending")
        with self.assertRaises(KeyError):
            s.get(a + 1)
