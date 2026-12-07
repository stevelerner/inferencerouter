import argparse
import sys

from . import report, service
from .store import Store


def main(argv=None):
    ap = argparse.ArgumentParser(prog="todo")
    ap.add_argument("--db", default="todo.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("title")
    p = sub.add_parser("done")
    p.add_argument("id", type=int)
    sub.add_parser("list")
    a = ap.parse_args(argv)
    store = Store(a.db)
    try:
        if a.cmd == "add":
            print(service.add(store, a.title).id)
        elif a.cmd == "done":
            service.complete(store, a.id)
        elif a.cmd == "list":
            print(report.render(service.open_tasks(store)))
    except service.TodoError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
