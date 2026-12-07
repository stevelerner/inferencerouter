DEFAULTS = {"timeout_ms": 30000, "retries": 2}


def load(overrides=None):
    new = dict(overrides or {})
    if "timeout" in new:
        old = new.pop("timeout")
        new.setdefault("timeout_ms", old * 1000)
    return {**DEFAULTS, **new}
