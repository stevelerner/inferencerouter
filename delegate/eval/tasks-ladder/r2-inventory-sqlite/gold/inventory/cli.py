import argparse
import sys

from . import report, service
from .store import Store, import_json


def main(argv=None):
    ap = argparse.ArgumentParser(prog="inventory")
    ap.add_argument("--db", default="inventory.db")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("sku")
    p.add_argument("name")
    p = sub.add_parser("receive")
    p.add_argument("sku")
    p.add_argument("qty", type=int)
    p = sub.add_parser("ship")
    p.add_argument("sku")
    p.add_argument("qty", type=int)
    p.add_argument("--order")
    p = sub.add_parser("reserve")
    p.add_argument("sku")
    p.add_argument("order")
    p.add_argument("qty", type=int)
    p = sub.add_parser("release")
    p.add_argument("sku")
    p.add_argument("order")
    sub.add_parser("report")
    p = sub.add_parser("history")
    p.add_argument("sku")
    p = sub.add_parser("import")
    p.add_argument("path")
    a = ap.parse_args(argv)
    store = Store(a.db)
    try:
        if a.cmd == "add":
            service.add_item(store, a.sku, a.name)
        elif a.cmd == "receive":
            service.receive(store, a.sku, a.qty)
        elif a.cmd == "ship":
            service.ship(store, a.sku, a.qty, a.order)
        elif a.cmd == "reserve":
            service.reserve(store, a.sku, a.order, a.qty)
        elif a.cmd == "release":
            service.release(store, a.sku, a.order)
        elif a.cmd == "report":
            print(report.stock_report(store))
        elif a.cmd == "history":
            print(report.history(store, a.sku))
        elif a.cmd == "import":
            print(f"imported {import_json(store, a.path)} items")
    except service.StockError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
