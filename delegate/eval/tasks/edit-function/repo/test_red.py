import unittest
from red import service_stats


def span(service, ms, kind=None, status="ok"):
    d = {"service": service, "ms": ms, "status": status}
    if kind:
        d["kind"] = kind
    return d


class T(unittest.TestCase):
    def test_server_spans_win(self):
        got = service_stats([span("a", 10, "server"), span("a", 90, "client", "error")])
        self.assertEqual(got["a"], {"count": 1, "errors": 0, "mean_ms": 10.0})

    def test_fallback(self):
        got = service_stats([span("b", 4, "client"), span("b", 6)])
        self.assertEqual(got["b"]["count"], 2)
