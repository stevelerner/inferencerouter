def summary(store):
    counts = {"pending": 0, "done": 0, "failed": 0}
    for job in store.jobs:
        counts[job["status"]] += 1
    return counts
