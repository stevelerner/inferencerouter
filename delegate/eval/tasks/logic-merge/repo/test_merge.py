import unittest
from merge import merge_windows


class T(unittest.TestCase):
    def test_overlap(self):
        self.assertEqual(merge_windows([("a", 5, 9), ("a", 1, 6)]), [("a", 1, 9)])

    def test_hosts_separate(self):
        self.assertEqual(merge_windows([("b", 1, 2), ("a", 1, 2)]), [("a", 1, 2), ("b", 1, 2)])
