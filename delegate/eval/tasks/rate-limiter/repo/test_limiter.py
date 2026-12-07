import unittest
from limiter import SlidingLimiter


class T(unittest.TestCase):
    def test_basic(self):
        lim = SlidingLimiter(2, 10)
        self.assertTrue(lim.allow("a", 0))
        self.assertTrue(lim.allow("a", 1))
        self.assertFalse(lim.allow("a", 2))
        self.assertEqual(lim.retry_after("a", 2), 8.0)
