#!/usr/bin/env python3
"""Fill the machine-specific values into a harness template.

Templates use {{REPO}} (this repo's absolute path), {{LOCAL_BASE}} (the Ollama URL) and {{LOCAL_MODEL}} (the coding model
tag). The values come from models.toml (the host marked current, the model with role "coding"); the environment
variables LOCAL_BASE and LOCAL_MODEL override them.

    render.py TEMPLATE                       # the whole template, filled in
    render.py TEMPLATE --from HEAD --to HEAD # only the lines from the first heading up to (not including) the second
    render.py --env                          # shell assignments: LOCAL_BASE=... LOCAL_MODEL=...
"""
import os
import shlex
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def values():
    cfg = tomllib.loads((HERE / "models.toml").read_text())
    base = next(h["url"] for h in cfg["hosts"].values() if h.get("current"))
    model = next(m["tag"] for m in cfg["models"] if m.get("role") == "coding")
    return {"REPO": str(HERE.parent), "LOCAL_BASE": os.environ.get("LOCAL_BASE") or base,
            "LOCAL_MODEL": os.environ.get("LOCAL_MODEL") or model}


def render(text, vals=None):
    for k, v in (vals or values()).items():
        text = text.replace("{{" + k + "}}", v)
    return text


def section(text, start, end):
    out, inside = [], False
    for line in text.splitlines(keepends=True):
        if line.startswith(start):
            inside = True
        elif inside and line.startswith(end):
            break
        if inside:
            out.append(line)
    return "".join(out)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--env"]:
        print("\n".join(f"{k}={shlex.quote(v)}" for k, v in values().items() if k != "REPO"))
    elif len(args) in (1, 5) and (len(args) == 1 or (args[1], args[3]) == ("--from", "--to")):
        text = render(Path(args[0]).read_text())
        sys.stdout.write(section(text, args[2], args[4]) if len(args) == 5 else text)
    else:
        sys.exit(__doc__)
