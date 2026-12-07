import datetime, unittest

from todo.recur import RuleError, parse_rule

D = datetime.date


def chain(rule, start, n):
    r, d, out = parse_rule(rule), start, []
    for _ in range(n):
        d = r.next(d)
        out.append(d)
    return out


class Rules(unittest.TestCase):
    def test_every_n_days(self):
        self.assertEqual(chain("every 3 days", D(2026, 12, 30), 2), [D(2027, 1, 2), D(2027, 1, 5)])
        self.assertEqual(chain("every day", D(2026, 2, 28), 1), [D(2026, 3, 1)])

    def test_weekly(self):
        # 2026-12-07 is a Monday
        self.assertEqual(chain("every week on mon,thu", D(2026, 12, 7), 3), [D(2026, 12, 10), D(2026, 12, 14), D(2026, 12, 17)])
        self.assertEqual(chain("every 2 weeks on wed,mon", D(2026, 12, 7), 3), [D(2026, 12, 9), D(2026, 12, 21), D(2026, 12, 23)])

    def test_weekday(self):
        self.assertEqual(chain("every weekday", D(2026, 12, 10), 3), [D(2026, 12, 11), D(2026, 12, 14), D(2026, 12, 15)])

    def test_monthly_day_clamps(self):
        self.assertEqual(chain("monthly on day 15", D(2026, 12, 15), 2), [D(2027, 1, 15), D(2027, 2, 15)])
        self.assertEqual(chain("monthly on day 31", D(2027, 1, 31), 3), [D(2027, 2, 28), D(2027, 3, 31), D(2027, 4, 30)])

    def test_monthly_last_weekday(self):
        self.assertEqual(chain("monthly on the last fri", D(2026, 12, 1), 3), [D(2026, 12, 25), D(2027, 1, 29), D(2027, 2, 26)])

    def test_normalised_text(self):
        self.assertEqual(parse_rule("  Every  2 Weeks on MON ").text, "every 2 weeks on mon")

    def test_bad_rules(self):
        for bad in ["", "every", "every 0 days", "every -1 days", "every week", "every week on funday", "monthly on day 32",
                    "monthly on day 0", "monthly on the last", "every 2 weeks on mon,mon", "yearly"]:
            with self.assertRaises(RuleError, msg=bad):
                parse_rule(bad)
