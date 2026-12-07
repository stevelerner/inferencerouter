import unittest
from events import EventStore


class T(unittest.TestCase):
    def test_severity(self):
        s = EventStore(":memory:")
        s.add(1, "a")
        s.add(2, "b", "error")
        self.assertEqual([e["message"] for e in s.recent(min_severity="warning")], ["b"])
        self.assertEqual(s.counts(), {"info": 1, "warning": 0, "error": 1})
