import unittest
import repo


class T(unittest.TestCase):
    def test_missing(self):
        with self.assertRaises(repo.UserNotFound):
            repo.get_user(99)
