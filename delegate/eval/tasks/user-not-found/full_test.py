import unittest
import admin, api, billing, greeting, repo


class T(unittest.TestCase):
    def test_missing(self):
        with self.assertRaises(repo.UserNotFound):
            repo.get_user(99)
        with self.assertRaises(KeyError):
            repo.get_user(0)
        self.assertEqual(repo.get_user(1)["name"], "Ada")

    def test_callers(self):
        self.assertEqual((greeting.greet(1), greeting.greet(99)), ("Hello, Ada", "Hello, guest"))
        self.assertEqual(billing.total_due([1, 99, 2]), 30)
        self.assertEqual((admin.is_admin(1), admin.is_admin(99)), (True, False))
        self.assertEqual(api.show(1), (200, {"name": "Ada"}))
        self.assertEqual(api.show(99), (404, {"error": "no such user"}))
