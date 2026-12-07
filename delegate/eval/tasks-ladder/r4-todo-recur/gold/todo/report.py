def render(tasks, today=None):
    """One line per task: id right-aligned in 4, a space, [x] or [ ], a space, the title; then, for a task with a due date,
    two spaces and "due YYYY-MM-DD", followed by " !" when today is given and the task is open and past due."""
    lines = []
    for t in tasks:
        line = f"{t.id:>4} {'[x]' if t.done else '[ ]'} {t.title}"
        if t.due:
            line += f"  due {t.due.isoformat()}"
            if today is not None and not t.done and t.due < today:
                line += " !"
        if t.repeat:
            line += "  (repeat)"
        lines.append(line)
    return "\n".join(lines)
