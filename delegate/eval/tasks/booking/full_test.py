import unittest
from booking import Calendar


class T(unittest.TestCase):
    def test_basic(self):
        c = Calendar(2)
        c.book(0, 10, 2)
        with self.assertRaises(ValueError):
            c.book(5, 6)
        self.assertEqual(c.first_slot(3), 10)
        self.assertEqual(c.free_seats(10, 20), 2)

    def test_peak(self):
        c = Calendar(5)
        c.book(10, 20, 3)
        c.book(20, 30, 4)
        self.assertEqual(c.free_seats(10, 30), 1)
        c.book(14, 16, 2)
        self.assertEqual((c.free_seats(12, 18), c.free_seats(16, 20)), (0, 2))

    def test_first_slot(self):
        c = Calendar(3)
        c.book(5, 8, 3)
        c.book(12, 15, 2)
        self.assertEqual(c.first_slot(5), 0)
        self.assertEqual(c.first_slot(6), 8)
        self.assertEqual(c.first_slot(5, 2), 0)
        self.assertEqual(c.first_slot(5, 2, after=1), 15)
        self.assertEqual(c.first_slot(2, 1, after=6), 8)
        self.assertIsNone(c.first_slot(2, 4))

    def test_cancel(self):
        c = Calendar(1)
        a = c.book(3, 6)
        c.cancel(a)
        self.assertNotEqual(c.book(3, 6), a)
        for bad in (a, 42):
            with self.assertRaises(KeyError):
                c.cancel(bad)

    def test_validation(self):
        for bad in (0, -4, 2.0, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Calendar(bad)
        c = Calendar(4)
        for args in ((8, 8), (9, 1), (1.0, 5), (1, 5.0), (1, 5, -1), (1, 5, 2.0), (1, 5, 5)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                c.book(*args)
        for bad in (0, -1, 2.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                c.first_slot(bad)
        self.assertEqual(c.free_seats(0, 100), 4)
