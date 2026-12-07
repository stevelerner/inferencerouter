def describe(config):
    return f"timeout={config['timeout_ms'] / 1000:g}s retries={config['retries']}"
