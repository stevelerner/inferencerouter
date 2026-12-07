import datetime
import re

from .models import Task
from .recur import RuleError, parse_rule


class TodoError(ValueError):
    pass


def parse_date(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise TodoError(f"bad date {text!r}: use YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise TodoError(f"bad date {text!r}: no such day") from None


def rule(text):
    try:
        return parse_rule(text)
    except RuleError as e:
        raise TodoError(str(e)) from None


def add(store, title, due=None, repeat=None):
    title = title.strip()
    if not title:
        raise TodoError("title is empty")
    if repeat is not None and due is None:
        raise TodoError("a repeating task needs a due date")
    task = Task(store.next_id, title, due=parse_date(due) if due is not None else None,
                repeat=rule(repeat).text if repeat is not None else None)
    store.tasks[task.id] = task
    store.next_id += 1
    store.save()
    return task


def complete(store, task_id):
    """Mark done. A repeating open task gets a successor (same title and rule, next due date), which is returned."""
    task = _get(store, task_id)
    nxt = None
    if task.repeat and not task.done:
        nxt = Task(store.next_id, task.title, due=rule(task.repeat).next(task.due), repeat=task.repeat)
        store.tasks[nxt.id] = nxt
        store.next_id += 1
    task.done = True
    store.save()
    return nxt


def upcoming(store, task_id, n):
    task = _get(store, task_id)
    if not task.repeat:
        raise TodoError(f"task {task_id} does not repeat")
    if not 1 <= n <= 50:
        raise TodoError("n must be 1-50")
    r, d, out = rule(task.repeat), task.due, []
    for _ in range(n):
        d = r.next(d)
        out.append(d)
    return out


def open_tasks(store):
    return sorted((t for t in store.tasks.values() if not t.done), key=lambda t: t.id)


def overdue(store, today):
    return sorted((t for t in store.tasks.values() if not t.done and t.due and t.due < today), key=lambda t: (t.due, t.id))


def snooze(store, task_id, days):
    task = _get(store, task_id)
    if days < 1:
        raise TodoError("days must be at least 1")
    if task.due is None:
        raise TodoError(f"task {task_id} has no due date")
    task.due += datetime.timedelta(days=days)
    store.save()


def _get(store, task_id):
    try:
        return store.tasks[task_id]
    except KeyError:
        raise TodoError(f"no task {task_id}") from None
