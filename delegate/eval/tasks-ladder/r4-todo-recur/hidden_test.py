import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from todo import service
from todo.cli import main
from todo.recur import RuleError, parse_rule
from todo.store import Store

D = datetime.date


def chain(rule, start, n):
    r, d, out = parse_rule(rule), start, []
    for _ in range(n):
        d = r.next(d)
        out.append(d)
    return out


class HiddenRules(unittest.TestCase):
    def test_clamp_does_not_drift(self):
        self.assertEqual(chain("monthly on day 30", D(2027, 1, 30), 3), [D(2027, 2, 28), D(2027, 3, 30), D(2027, 4, 30)])
        self.assertEqual(chain("monthly on day 31", D(2027, 12, 31), 3), [D(2028, 1, 31), D(2028, 2, 29), D(2028, 3, 31)])

    def test_monthly_from_earlier_in_month(self):
        self.assertEqual(chain("monthly on day 20", D(2027, 3, 5), 2), [D(2027, 3, 20), D(2027, 4, 20)])
        self.assertEqual(chain("monthly on day 31", D(2027, 2, 10), 1), [D(2027, 2, 28)])

    def test_last_weekday_edges(self):
        self.assertEqual(chain("monthly on the last fri", D(2026, 12, 25), 1), [D(2027, 1, 29)])
        self.assertEqual(chain("monthly on the last sun", D(2027, 2, 27), 2), [D(2027, 2, 28), D(2027, 3, 28)])

    def test_weekly_wraps_and_skips(self):
        # 2026-12-12 is a Saturday; the cycle week is the one holding prev
        self.assertEqual(chain("every 2 weeks on mon", D(2026, 12, 12), 2), [D(2026, 12, 21), D(2027, 1, 4)])
        self.assertEqual(chain("every 3 weeks on sun,tue", D(2026, 12, 8), 3), [D(2026, 12, 13), D(2026, 12, 29), D(2027, 1, 3)])
        self.assertEqual(chain("every week on sun", D(2026, 12, 13), 1), [D(2026, 12, 20)])

    def test_weekday_from_weekend(self):
        self.assertEqual(chain("every weekday", D(2026, 12, 12), 1), [D(2026, 12, 14)])
        self.assertEqual(chain("every weekday", D(2026, 12, 13), 1), [D(2026, 12, 14)])

    def test_more_bad_rules(self):
        for bad in ["every 01 days", "every ２ days", "every 366 days", "every day on mon", "every week on ",
                    "every week on mon,,tue", "every week on mon, tue", "monthly on the last friday", "every weekdays",
                    "monthly on day 3x", "every 2"]:
            with self.assertRaises(RuleError, msg=bad):
                parse_rule(bad)
        self.assertEqual(parse_rule("every 365 days").next(D(2027, 1, 1)), D(2028, 1, 1))


class HiddenService(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "todo.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_completing_twice_makes_one_successor(self):
        s = Store(self.path)
        t = service.add(s, "Bins", "2026-12-07", "every 2 days")
        service.complete(s, t.id)
        self.assertIsNone(service.complete(s, t.id))
        self.assertEqual(len(Store(self.path).tasks), 2)

    def test_successor_chain_and_ids(self):
        s = Store(self.path)
        service.add(s, "other")
        t = service.add(s, "Rent", "2027-01-31", "monthly on day 31")
        a = service.complete(s, t.id)
        b = service.complete(s, a.id)
        self.assertEqual([(a.id, a.due), (b.id, b.due)], [(3, D(2027, 2, 28)), (4, D(2027, 3, 31))])
        self.assertEqual(Store(self.path).next_id, 5)

    def test_old_rows_and_upcoming_errors(self):
        self.path.write_text(json.dumps({"next_id": 2, "tasks": [{"id": 1, "title": "t", "done": False, "due": "2027-01-01"}]}))
        s = Store(self.path)
        self.assertIsNone(s.tasks[1].repeat)
        with self.assertRaises(service.TodoError):
            service.upcoming(s, 1, 3)
        t = service.add(s, "r", "2027-01-01", "every day")
        for n in (0, 51):
            with self.assertRaises(service.TodoError):
                service.upcoming(s, t.id, n)
        self.assertEqual(len(service.upcoming(s, t.id, 50)), 50)

    def test_cli_bad_rule_and_plain_done(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(main(["--db", str(self.path), "add", "x", "--due", "2027-01-01", "--repeat", "every week"]), 1)
            self.assertEqual(main(["--db", str(self.path), "add", "plain"]), 0)
            self.assertEqual(main(["--db", str(self.path), "done", "1"]), 0)
        self.assertEqual(out.getvalue(), "1\n")
        self.assertTrue(err.getvalue().startswith("error:"))
