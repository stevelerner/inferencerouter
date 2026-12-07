def request_options(config):
    return {"timeout_s": config["timeout"], "retries": config["retries"]}
