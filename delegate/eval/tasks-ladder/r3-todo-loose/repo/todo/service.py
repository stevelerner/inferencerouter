from .models import Task


class TodoError(ValueError):
    pass


def add(store, title):
    title = title.strip()
    if not title:
        raise TodoError("title is empty")
    task = Task(store.next_id, title)
    store.tasks[task.id] = task
    store.next_id += 1
    store.save()
    return task


def complete(store, task_id):
    _get(store, task_id).done = True
    store.save()


def open_tasks(store):
    return sorted((t for t in store.tasks.values() if not t.done), key=lambda t: t.id)


def _get(store, task_id):
    try:
        return store.tasks[task_id]
    except KeyError:
        raise TodoError(f"no task {task_id}") from None
