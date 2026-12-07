def edge_counts(spans):
    """Calls per (caller, callee), from client spans only."""
    calls = {}
    for span in spans:
        if span.get("kind") == "client" and span.get("peer"):
            calls.setdefault((span["service"], span["peer"]), []).append(span)
    return {edge: len(group) for edge, group in calls.items()}
