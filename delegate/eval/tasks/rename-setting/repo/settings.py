DEFAULTS = {"timeout": 30, "retries": 2}


def load(overrides=None):
    return {**DEFAULTS, **(overrides or {})}
