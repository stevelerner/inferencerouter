class Store:
    def __init__(self):
        self.jobs = []
        self._turn = 0

    def add(self, payload, priority=0, max_attempts=1):
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("max_attempts must be an int >= 1")
        job = {"id": len(self.jobs) + 1, "payload": payload, "status": "pending", "priority": priority,
               "attempts": 0, "error": None, "max_attempts": max_attempts, "turn": self.turn()}
        self.jobs.append(job)
        return job["id"]

    def turn(self):
        self._turn += 1
        return self._turn

    def next(self):
        """The pending job to run next, or None."""
        pending = [j for j in self.jobs if j["status"] == "pending"]
        return min(pending, key=lambda j: (-j["priority"], j["turn"]), default=None)

    def find(self, job_id):
        for job in self.jobs:
            if job["id"] == job_id:
                return job
        raise KeyError(job_id)

    def get(self, job_id):
        job = self.find(job_id)
        return {k: job[k] for k in ("id", "payload", "status", "priority", "attempts", "error")}
