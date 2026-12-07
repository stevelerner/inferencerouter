def export(notes, tenant):
    """All notes as 'title: body' lines, oldest first."""
    return "\n".join(f"{r['title']}: {r['body']}" for r in notes.db.all(tenant))
