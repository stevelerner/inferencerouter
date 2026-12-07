def run_one(store, handler):
    job = store.next()
    if job is None:
        return None
    handler(job["payload"])
    job["status"] = "done"
    return job["id"]
