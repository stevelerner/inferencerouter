import unittest
import client, health, settings, worker


class H(unittest.TestCase):
    def test_users(self):
        c = settings.load()
        self.assertEqual(client.request_options(c), {"timeout_s": 30, "retries": 2})
        self.assertEqual(worker.deadline(c, 10), 100)
        self.assertEqual(health.describe(c), "timeout=30s retries=2")
        self.assertEqual(health.describe(settings.load({"timeout_ms": 1500})), "timeout=1.5s retries=2")

    def test_overrides(self):
        o = {"timeout": 5, "timeout_ms": 700}
        self.assertEqual(settings.load(o), {"timeout_ms": 700, "retries": 2})
        self.assertEqual(o, {"timeout": 5, "timeout_ms": 700})
