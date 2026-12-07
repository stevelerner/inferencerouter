def request_options(config):
    return {"timeout_s": config["timeout_ms"] / 1000, "retries": config["retries"]}
