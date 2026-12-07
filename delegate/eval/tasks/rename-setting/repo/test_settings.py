import unittest
import settings


class T(unittest.TestCase):
    def test_load(self):
        self.assertEqual(settings.load(), {"timeout_ms": 30000, "retries": 2})
        self.assertEqual(settings.load({"timeout": 5})["timeout_ms"], 5000)
