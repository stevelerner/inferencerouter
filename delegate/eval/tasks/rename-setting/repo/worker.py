def deadline(config, started):
    """Latest finish time in seconds, allowing for every retry."""
    return started + config["timeout"] * (config["retries"] + 1)
