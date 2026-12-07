def render(tasks):
    """One line per task: id right-aligned in 4, a space, [x] or [ ], a space, the title."""
    return "\n".join(f"{t.id:>4} {'[x]' if t.done else '[ ]'} {t.title}" for t in tasks)
