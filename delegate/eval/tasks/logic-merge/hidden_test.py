import unittest
from merge import merge_windows


class H(unittest.TestCase):
    def test_gap_nested_touching(self):
        self.assertEqual(merge_windows([("a", 1, 10), ("a", 2, 3), ("a", 10, 12)]), [("a", 1, 12)])
        self.assertEqual(merge_windows([("a", 1, 2), ("a", 4, 5)], gap=2), [("a", 1, 5)])
        self.assertEqual(merge_windows([("a", 1, 2), ("a", 5, 6)], gap=2), [("a", 1, 2), ("a", 5, 6)])

    def test_zero_length_and_input(self):
        data = [("a", 5, 5), ("a", 7, 8), ("a", 1, 2)]
        copy = list(data)
        self.assertEqual(merge_windows(iter(data), gap=1), [("a", 1, 2), ("a", 7, 8)])
        self.assertEqual(data, copy)
        self.assertEqual(merge_windows([]), [])

    def test_errors(self):
        with self.assertRaises(ValueError):
            merge_windows([("a", 3, 1)])
        with self.assertRaises(ValueError):
            merge_windows([], gap=-1)
