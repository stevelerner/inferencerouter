def upgrade(overrides):
    new = dict(overrides or {})
    if "attempts" in new:
        old = new.pop("attempts")
        new.setdefault("retries", old - 1)
    return new
