import unittest
from limiter import SlidingLimiter


class H(unittest.TestCase):
    def test_boundary_and_rejects(self):
        lim = SlidingLimiter(2, 10)
        self.assertTrue(lim.allow("a", 0, 2))
        self.assertFalse(lim.allow("a", 9.5))
        self.assertTrue(lim.allow("a", 10, 2))
        self.assertTrue(lim.allow("b", 0))

    def test_weighted_retry(self):
        lim = SlidingLimiter(5, 10)
        for t, c in ((0, 1), (2, 2), (4, 2)):
            self.assertTrue(lim.allow("k", t, c))
        self.assertEqual(lim.retry_after("k", 5, 1), 5.0)
        self.assertEqual(lim.retry_after("k", 5, 3), 7.0)
        self.assertEqual(lim.retry_after("k", 5, 5), 9.0)
        self.assertEqual(lim.retry_after("new", 5, 5), 0.0)
        self.assertIsInstance(lim.retry_after("new", 5), float)

    def test_validation(self):
        for bad in ((0, 1), (1.5, 1), (1, 0), (1, -2)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                SlidingLimiter(*bad)
        lim = SlidingLimiter(3, 10)
        for cost in (0, 4, 1.5):
            for fn in (lim.allow, lim.retry_after):
                with self.subTest(cost=cost), self.assertRaises(ValueError):
                    fn("a", 0, cost)

    def test_time(self):
        lim = SlidingLimiter(1, 10)
        lim.allow("a", 5)
        lim.allow("a", 7)
        with self.assertRaises(ValueError):
            lim.allow("a", 6)
        with self.assertRaises(ValueError):
            lim.retry_after("a", 6)
        lim.retry_after("a", 100)
        self.assertFalse(lim.allow("a", 8))
        self.assertFalse(lim.allow("a", 8))
