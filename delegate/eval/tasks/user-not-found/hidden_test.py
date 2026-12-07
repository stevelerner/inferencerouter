import unittest
import admin, api, billing, greeting, repo


class H(unittest.TestCase):
    def test_callers(self):
        self.assertTrue(issubclass(repo.UserNotFound, KeyError))
        self.assertEqual((greeting.greet(2), greeting.greet(7)), ("Hello, Bob", "Hello, guest"))
        self.assertEqual((billing.total_due([7, 1, 8, 1, 2]), billing.total_due([])), (60, 0))
        self.assertEqual((admin.is_admin(1), admin.is_admin(2), admin.is_admin(7)), (True, False, False))
        self.assertEqual(api.show(2), (200, {"name": "Bob"}))
        self.assertEqual(api.show(7), (404, {"error": "no such user"}))
