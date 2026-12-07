def deadline(config, started):
    """Latest finish time in seconds, allowing for every retry."""
    return started + config["timeout_ms"] / 1000 * (config["retries"] + 1)
