def service_stats(spans):
    """Per-service request count, error count and mean duration in ms."""
    groups = {}
    for span in spans:
        groups.setdefault(span["service"], []).append(span)
    out = {}
    for name, group in groups.items():
        used = [s for s in group if s.get("kind") in ("server", "consumer")] or group
        out[name] = {"count": len(used), "errors": sum(s.get("status") == "error" for s in used),
                     "mean_ms": sum(s["ms"] for s in used) / len(used)}
    return out


def top_services(spans, n=3):
    stats = service_stats(spans)
    return sorted(stats, key=lambda name: (-stats[name]["count"], name))[:n]
