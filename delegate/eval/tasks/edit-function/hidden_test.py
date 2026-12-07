import unittest
from red import service_stats, top_services


class H(unittest.TestCase):
    def test_consumer_and_mixed(self):
        spans = [{"service": "w", "ms": 8, "kind": "consumer", "status": "error"},
                 {"service": "w", "ms": 2, "kind": "server"},
                 {"service": "w", "ms": 500, "kind": "producer"},
                 {"service": "w", "ms": 500},
                 {"service": "x", "ms": 3, "kind": "internal"},
                 {"service": "x", "ms": 5, "kind": "producer", "status": "error"}]
        got = service_stats(spans)
        self.assertEqual(got["w"], {"count": 2, "errors": 1, "mean_ms": 5.0})
        self.assertEqual(got["x"], {"count": 2, "errors": 1, "mean_ms": 4.0})

    def test_order_and_empty(self):
        spans = [{"service": "a", "ms": 1, "kind": "client"}] * 3 + [{"service": "a", "ms": 1, "kind": "server"}]
        spans += [{"service": "b", "ms": 1, "kind": "server"}] * 2
        self.assertEqual(top_services(spans, 1), ["b"])
        self.assertEqual(service_stats([]), {})
