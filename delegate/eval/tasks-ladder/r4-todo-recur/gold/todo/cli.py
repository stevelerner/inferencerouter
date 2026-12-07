import argparse
import datetime
import sys

from . import report, service
from .store import Store


def main(argv=None):
    ap = argparse.ArgumentParser(prog="todo")
    ap.add_argument("--db", default="todo.json")
    ap.add_argument("--today")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("title")
    p.add_argument("--due")
    p.add_argument("--repeat")
    p = sub.add_parser("done")
    p.add_argument("id", type=int)
    sub.add_parser("list")
    sub.add_parser("overdue")
    p = sub.add_parser("upcoming")
    p.add_argument("id", type=int)
    p.add_argument("n", type=int)
    p = sub.add_parser("snooze")
    p.add_argument("id", type=int)
    p.add_argument("days", type=int)
    a = ap.parse_args(argv)
    store = Store(a.db)
    try:
        today = service.parse_date(a.today) if a.today else datetime.date.today()
        if a.cmd == "add":
            print(service.add(store, a.title, a.due, a.repeat).id)
        elif a.cmd == "done":
            nxt = service.complete(store, a.id)
            if nxt:
                print(f"next: {nxt.id} due {nxt.due.isoformat()}")
        elif a.cmd == "upcoming":
            for d in service.upcoming(store, a.id, a.n):
                print(d.isoformat())
        elif a.cmd == "list":
            print(report.render(service.open_tasks(store), today))
        elif a.cmd == "overdue":
            print(report.render(service.overdue(store, today), today))
        elif a.cmd == "snooze":
            service.snooze(store, a.id, a.days)
    except service.TodoError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
