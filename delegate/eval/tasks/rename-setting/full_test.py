import unittest
import client, health, settings, worker


class T(unittest.TestCase):
    def test_load(self):
        self.assertEqual(settings.load(), {"timeout_ms": 30000, "retries": 2})
        self.assertEqual(settings.load({"timeout": 5})["timeout_ms"], 5000)
        self.assertNotIn("timeout", settings.load({"timeout": 5}))
        overrides = {"timeout": 9, "timeout_ms": 250}
        self.assertEqual(settings.load(overrides)["timeout_ms"], 250)
        self.assertEqual(overrides, {"timeout": 9, "timeout_ms": 250})

    def test_users(self):
        c = settings.load({"timeout": 12, "retries": 1})
        self.assertEqual(client.request_options(c), {"timeout_s": 12, "retries": 1})
        self.assertEqual(worker.deadline(c, 100), 124)
        self.assertEqual(health.describe(c), "timeout=12s retries=1")
        self.assertEqual(health.describe(settings.load({"timeout_ms": 2500})), "timeout=2.5s retries=2")
