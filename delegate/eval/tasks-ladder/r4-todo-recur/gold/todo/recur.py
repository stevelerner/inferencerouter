import calendar
import datetime
import re
from dataclasses import dataclass

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
ONE = datetime.timedelta(days=1)


class RuleError(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    kind: str            # "days", "weeks", "monthday", "lastweekday", "weekday"
    n: int = 1
    days: tuple = ()     # weekday numbers 0-6, sorted (weeks); one item (lastweekday)
    monthday: int = 0
    text: str = ""

    def next(self, prev):
        if self.kind == "days":
            return prev + self.n * ONE
        if self.kind == "weekday":
            d = prev + ONE
            while d.weekday() > 4:
                d += ONE
            return d
        if self.kind == "weeks":
            later = [w for w in self.days if w > prev.weekday()]
            monday = prev - prev.weekday() * ONE
            if later:
                return monday + later[0] * ONE
            return monday + (7 * self.n + self.days[0]) * ONE
        y, m = prev.year, prev.month
        while True:
            d = self._in_month(y, m)
            if d > prev:
                return d
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)

    def _in_month(self, y, m):
        last = calendar.monthrange(y, m)[1]
        if self.kind == "monthday":
            return datetime.date(y, m, min(self.monthday, last))
        d = datetime.date(y, m, last)
        while d.weekday() != self.days[0]:
            d -= ONE
        return d


def parse_rule(text):
    norm = " ".join(text.split()).lower() if isinstance(text, str) else ""
    if not norm.isascii():
        raise RuleError(f"bad rule {text!r}")
    if norm == "every weekday":
        return Rule("weekday", text=norm)
    m = re.fullmatch(r"every (?:([1-9][0-9]*) )?(day|days|week|weeks)(?: on ([a-z,]+))?", norm)
    if m:
        n = int(m.group(1) or 1)
        if n > 365:
            raise RuleError(f"bad rule {text!r}")
        if m.group(2).startswith("day"):
            if m.group(3):
                raise RuleError(f"bad rule {text!r}")
            return Rule("days", n, text=norm)
        if not m.group(3):
            raise RuleError(f"bad rule {text!r}: say which days")
        names = m.group(3).split(",")
        if any(d not in DAYS for d in names) or len(set(names)) != len(names):
            raise RuleError(f"bad rule {text!r}")
        return Rule("weeks", n, tuple(sorted(DAYS.index(d) for d in names)), text=norm)
    m = re.fullmatch(r"monthly on day ([1-9][0-9]?)", norm)
    if m and int(m.group(1)) <= 31:
        return Rule("monthday", monthday=int(m.group(1)), text=norm)
    m = re.fullmatch(r"monthly on the last ([a-z]+)", norm)
    if m and m.group(1) in DAYS:
        return Rule("lastweekday", days=(DAYS.index(m.group(1)),), text=norm)
    raise RuleError(f"bad rule {text!r}")
