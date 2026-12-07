import datetime
import re

from .models import Task


class TodoError(ValueError):
    pass


def parse_date(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise TodoError(f"bad date {text!r}: use YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise TodoError(f"bad date {text!r}: no such day") from None


def add(store, title, due=None):
    title = title.strip()
    if not title:
        raise TodoError("title is empty")
    task = Task(store.next_id, title, due=parse_date(due) if due is not None else None)
    store.tasks[task.id] = task
    store.next_id += 1
    store.save()
    return task


def complete(store, task_id):
    _get(store, task_id).done = True
    store.save()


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
