"""In-memory inventory with stock movements and simple reporting."""
import csv
import io


class Inventory:
    def __init__(self):
        self._items = {}
        self._moves = []
        self._deleted = {}
        self._value_cache = None

    # -- writing -------------------------------------------------------

    def add(self, sku, name, category, price, qty=0):
        if sku in self._items:
            raise ValueError(f"duplicate sku: {sku}")
        if price < 0 or qty < 0:
            raise ValueError("price and qty must not be negative")
        self._items[sku] = {"sku": sku, "name": name, "category": category, "price": price, "qty": qty,
                            "reserved": 0}
        self._record(sku, "add", qty)

    def restock(self, sku, qty):
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._items[sku]["qty"] += qty
        self._record(sku, "restock", qty)

    def reserve(self, sku, qty):
        item = self._items[sku]
        if qty <= 0 or qty > item["qty"] - item["reserved"]:
            raise ValueError("cannot reserve")
        item["reserved"] += qty
        self._record(sku, "reserve", qty)

    def release(self, sku, qty):
        item = self._items[sku]
        if qty <= 0 or qty > item["reserved"]:
            raise ValueError("cannot release")
        item["reserved"] -= qty
        self._record(sku, "release", qty)

    def reprice(self, sku, price):
        if price < 0:
            raise ValueError("price must not be negative")
        self._items[sku]["price"] = price
        self._record(sku, "reprice", price)

    def rename(self, sku, name):
        self._items[sku]["name"] = name
        self._record(sku, "rename", 0)

    def reprice_category(self, category, factor):
        changed = 0
        for item in self._items.values():
            if item["category"] == category:
                item["price"] = round(item["price"] * factor, 2)
                changed += 1
        self._value_cache = None
        return changed

    def delete(self, sku):
        self._deleted[sku] = self._items.pop(sku)
        self._record(sku, "delete", 0)

    def _record(self, sku, kind, amount):
        self._value_cache = None
        self._moves.append((sku, kind, amount))

    # -- reading -------------------------------------------------------

    def get(self, sku):
        return dict(self._items[sku])

    def __contains__(self, sku):
        return sku in self._items

    def __len__(self):
        return len(self._items)

    def list_items(self):
        return [dict(self._items[sku]) for sku in sorted(self._items)]

    def search(self, text):
        needle = text.lower()
        return [dict(i) for _, i in sorted(self._items.items()) if needle in i["name"].lower()]

    def available(self, sku):
        item = self._items[sku]
        return item["qty"] - item["reserved"]

    def history(self, sku):
        return [(kind, amount) for s, kind, amount in self._moves if s == sku]

    # -- reporting -----------------------------------------------------

    def total_value(self):
        if self._value_cache is None:
            self._value_cache = sum(i["price"] * i["qty"] for i in self._items.values())
        return self._value_cache

    def low_stock(self, threshold=5):
        return sorted(sku for sku, i in self._items.items() if i["qty"] - i["reserved"] < threshold)

    def categories(self):
        return sorted({i["category"] for i in self._items.values()})

    def by_category(self):
        out = {}
        for sku in sorted(self._items):
            out.setdefault(self._items[sku]["category"], []).append(sku)
        return out

    def most_valuable(self, n=3):
        ranked = sorted(self._items.values(), key=lambda i: (-i["price"] * i["qty"], i["sku"]))
        return [i["sku"] for i in ranked[:n]]

    def reserved_total(self):
        return sum(i["reserved"] for i in self._items.values())

    def export_csv(self):
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["sku", "name", "category", "price", "qty"])
        for sku in sorted(self._items):
            i = self._items[sku]
            writer.writerow([sku, i["name"], i["category"], i["price"], i["qty"]])
        return buf.getvalue()
