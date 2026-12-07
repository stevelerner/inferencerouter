def run_one(store, handler):
    job = store.next()
    if job is None:
        return None
    try:
        handler(job["payload"])
    except Exception as error:
        job["attempts"] += 1
        job["error"] = str(error)
        if job["attempts"] >= job["max_attempts"]:
            job["status"] = "failed"
        else:
            job["turn"] = store.turn()
    else:
        job["attempts"] += 1
        job["error"] = None
        job["status"] = "done"
    return job["id"]
