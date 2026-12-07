import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .cart import ShopError
from .catalog import PRICES


@dataclass(frozen=True)
class Promo:
    name: str
    kind: str              # "multibuy" or "bundle"
    items: tuple           # ((sku, qty), ...) sorted by sku: the units one application uses
    price: int             # cents paid for those units in one application

    @property
    def saving(self):
        return sum(PRICES[s] * q for s, q in self.items) - self.price


def _int(v, lo, hi=None):
    return isinstance(v, int) and not isinstance(v, bool) and v >= lo and (hi is None or v <= hi)


def load_promos(path):
    promos, names = [], set()
    for row in json.loads(Path(path).read_text()):
        name, kind = row.get("name"), row.get("kind")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ShopError(f"bad promotion name {name!r}")
        names.add(name)
        if kind == "multibuy":
            sku, buy, pay = row.get("sku"), row.get("buy"), row.get("pay")
            if sku not in PRICES or not _int(buy, 2) or not _int(pay, 1, (buy - 1) if _int(buy, 2) else 0):
                raise ShopError(f"bad promotion {name}")
            promos.append(Promo(name, kind, ((sku, buy),), PRICES[sku] * pay))
        elif kind == "bundle":
            items, price = row.get("items"), row.get("price")
            if (not isinstance(items, dict) or any(s not in PRICES or not _int(q, 1) for s, q in items.items())
                    or sum(items.values()) < 2 or not _int(price, 0)):
                raise ShopError(f"bad promotion {name}")
            promos.append(Promo(name, kind, tuple(sorted(items.items())), price))
        else:
            raise ShopError(f"bad promotion {name}")
    return promos


def best(lines, promos):
    """Best use of promos on lines (sku -> qty): (total saving in cents, {promo name: times applied}).
    Each unit counts toward at most one application; applications that would not save money are never used."""
    useful = [p for p in promos if p.saving > 0]
    skus = sorted(lines)
    index = {s: i for i, s in enumerate(skus)}
    needs = []
    for p in useful:
        if all(s in index for s, _ in p.items):
            need = [0] * len(skus)
            for s, q in p.items:
                need[index[s]] = q
            needs.append((p, tuple(need)))

    @lru_cache(maxsize=None)
    def solve(left, start):
        # promos are tried in a fixed order, each from `start` on, so every multiset of applications is counted once
        best_saving, best_plan = 0, ()
        for k in range(start, len(needs)):
            p, need = needs[k]
            if all(n <= l for n, l in zip(need, left)):
                saving, plan = solve(tuple(l - n for l, n in zip(left, need)), k)
                if saving + p.saving > best_saving:
                    best_saving, best_plan = saving + p.saving, (k,) + plan
        return best_saving, best_plan

    saving, plan = solve(tuple(lines[s] for s in skus), 0)
    solve.cache_clear()
    applied = {}
    for k in plan:
        applied[needs[k][0].name] = applied.get(needs[k][0].name, 0) + 1
    return saving, applied
