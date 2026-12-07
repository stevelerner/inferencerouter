class Store:
    def __init__(self):
        self.jobs = []

    def add(self, payload):
        job = {"id": len(self.jobs) + 1, "payload": payload, "status": "pending"}
        self.jobs.append(job)
        return job["id"]

    def next(self):
        """The oldest pending job, or None."""
        return next((j for j in self.jobs if j["status"] == "pending"), None)

    def get(self, job_id):
        for job in self.jobs:
            if job["id"] == job_id:
                return job
        raise KeyError(job_id)
