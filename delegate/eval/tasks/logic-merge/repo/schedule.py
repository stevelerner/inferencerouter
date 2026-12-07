def busy_minutes(windows):
    """Total minutes covered by (host, start, end) windows, counted per window."""
    total = 0
    for _host, start, end in sorted(windows):
        if end < start:
            raise ValueError("end before start")
        total += end - start
    return total
