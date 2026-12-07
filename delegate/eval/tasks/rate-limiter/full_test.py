import unittest
from limiter import SlidingLimiter


class T(unittest.TestCase):
    def test_basic(self):
        lim = SlidingLimiter(2, 10)
        self.assertTrue(lim.allow("a", 0))
        self.assertTrue(lim.allow("a", 1))
        self.assertFalse(lim.allow("a", 2))
        self.assertEqual(lim.retry_after("a", 2), 8.0)

    def test_constructor(self):
        for bad in ((-1, 5), (2.0, 5), (3, 0), (3, -1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                SlidingLimiter(*bad)
        SlidingLimiter(1, 0.5)

    def test_weights_boundary_keys(self):
        lim = SlidingLimiter(4, 3)
        self.assertTrue(lim.allow("x", 1, 3))
        self.assertFalse(lim.allow("x", 2, 2))
        self.assertTrue(lim.allow("x", 2, 1))
        self.assertTrue(lim.allow("y", 2, 4))
        self.assertFalse(lim.allow("x", 3.5, 1))
        self.assertTrue(lim.allow("x", 4, 3))

    def test_cost(self):
        lim = SlidingLimiter(2, 3)
        for cost in (-1, 0, 3, 2.0, "1"):
            for fn in (lim.allow, lim.retry_after):
                with self.subTest(cost=cost), self.assertRaises(ValueError):
                    fn("x", 0, cost)

    def test_time(self):
        lim = SlidingLimiter(1, 100)
        self.assertTrue(lim.allow("x", 20))
        self.assertTrue(not lim.allow("x", 20))
        self.assertFalse(lim.allow("x", 30))
        for fn in (lim.allow, lim.retry_after):
            with self.assertRaises(ValueError):
                fn("x", 25)
        lim.retry_after("x", 500)
        self.assertFalse(lim.allow("x", 31))
        self.assertTrue(lim.allow("z", 0))

    def test_retry_after(self):
        lim = SlidingLimiter(6, 20)
        lim.allow("x", 0, 3)
        lim.allow("x", 5, 3)
        self.assertEqual(lim.retry_after("x", 6, 3), 14.0)
        self.assertEqual(lim.retry_after("x", 6, 4), 19.0)
        self.assertEqual(lim.retry_after("x", 6, 4), 19.0)
        self.assertEqual(lim.retry_after("q", 6, 6), 0.0)
        self.assertIsInstance(lim.retry_after("q", 6), float)
        self.assertTrue(lim.allow("x", 20, 3))
