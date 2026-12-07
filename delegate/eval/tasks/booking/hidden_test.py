import unittest
from booking import Calendar


class H(unittest.TestCase):
    def test_peak_not_sum(self):
        c = Calendar(3)
        c.book(0, 5, 2)
        c.book(5, 10, 2)
        self.assertEqual(c.free_seats(0, 10), 1)
        c.book(0, 10, 1)
        self.assertEqual(c.free_seats(4, 6), 0)
        self.assertEqual(c.free_seats(10, 11), 3)

    def test_inner_booking_counts(self):
        c = Calendar(2)
        c.book(4, 6, 2)
        self.assertEqual(c.free_seats(0, 10), 0)
        with self.assertRaises(ValueError):
            c.book(0, 10)
        self.assertEqual(c.free_seats(0, 4), 2)

    def test_first_slot(self):
        c = Calendar(2)
        c.book(2, 4, 2)
        c.book(7, 9, 1)
        self.assertEqual(c.first_slot(2), 0)
        self.assertEqual(c.first_slot(3), 4)
        self.assertEqual(c.first_slot(3, 2), 4)
        self.assertEqual(c.first_slot(4, 2), 9)
        self.assertEqual(c.first_slot(4, 1), 4)
        self.assertEqual(c.first_slot(1, 2, after=8), 9)
        self.assertEqual(c.first_slot(1, 1, after=-5), -5)
        self.assertIsNone(c.first_slot(1, 3))

    def test_cancel_and_ids(self):
        c = Calendar(1)
        a = c.book(0, 2)
        c.cancel(a)
        b = c.book(0, 2)
        self.assertNotEqual(a, b)
        for bad in (a, 999):
            with self.assertRaises(KeyError):
                c.cancel(bad)

    def test_validation(self):
        for bad in (0, -1, 1.5, "2"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Calendar(bad)
        c = Calendar(2)
        for args in ((3, 3), (4, 3), (0.5, 2), (0, 2.5), (0, 2, 0), (0, 2, 1.0), (0, 2, 3)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                c.book(*args)
        for bad in (0, -2, 1.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                c.first_slot(bad)
        self.assertEqual(c.free_seats(0, 10), 2)
