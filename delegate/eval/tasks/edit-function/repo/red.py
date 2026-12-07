def service_stats(spans):
    """Per-service request count, error count and mean duration in ms."""
    out = {}
    for span in spans:
        s = out.setdefault(span["service"], {"count": 0, "errors": 0, "total_ms": 0.0})
        s["count"] += 1
        s["errors"] += span.get("status") == "error"
        s["total_ms"] += span["ms"]
    return {name: {"count": s["count"], "errors": s["errors"], "mean_ms": s["total_ms"] / s["count"]}
            for name, s in out.items()}


def top_services(spans, n=3):
    stats = service_stats(spans)
    return sorted(stats, key=lambda name: (-stats[name]["count"], name))[:n]
