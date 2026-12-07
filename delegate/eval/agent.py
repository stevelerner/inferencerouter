#!/usr/bin/env python3
"""Minimal tool-using agent on local qwen: the stand-in for "use it as an agent" (it is not Zed).

    agent.py TASK.md --repo DIR

Same task file, write rules, model settings and log format as implement.py. The model can read any file in the
repo, write the allowed ones and run the check as often as it likes, within MAX_STEPS replies.
The check runs the model's code unsandboxed.
"""
import argparse, json, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import implement as imp

MAX_STEPS = 25


def tool(name, description, **props):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
        "required": list(props)}}}


TOOLS = [
    tool("list_files", "List every file in the repo."),
    tool("read_file", "Read one file.", path="path relative to the repo root"),
    tool("write_file", "Create or replace a file.", path="path relative to the repo root", content="whole new content"),
    tool("edit_file", "Replace text that appears exactly once.", path="path", old="exact existing text", new="replacement"),
    tool("run_check", "Run the 'Done when' command and see its output."),
]

SYSTEM = ("You are a coding agent working in a repository through tools. Read what you need, make the change, run the "
          "check, and fix what fails. Edit only files in 'May change'; never edit tests. Keep changes minimal. "
          "When the check passes and the task is met, reply with one sentence and no tool call.")


def chat(messages):
    body = {"model": imp.MODEL, "messages": messages, "tools": TOOLS, "stream": False, "think": imp.THINK,
            "options": {"num_ctx": imp.NUM_CTX, "temperature": 0.2}}
    req = urllib.request.Request(f"{imp.HOST}/api/chat", json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.load(r)


def call(name, args, repo, task, protected):
    """Run one tool call and return its text result. Mistakes are reported to the model, never raised."""
    root = repo.resolve()
    if name == "list_files":
        return "\n".join(sorted(p.relative_to(root).as_posix() for p in root.rglob("*")
                                if p.is_file() and not {".git", "__pycache__"} & set(p.parts)))
    if name == "run_check":
        code, out = imp.sh(task["done"], root)
        return f"exit {code}\n{out[-3000:]}"
    target = (root / str(args.get("path", ""))).resolve()
    if root not in target.parents or ".git" in target.parts:
        return "error: path outside the repo"
    rel = target.relative_to(root).as_posix()
    if name in ("read_file", "edit_file") and not target.is_file():
        return f"error: no such file: {rel}"
    if name == "read_file":
        return target.read_text(errors="replace")[:100_000]
    if name not in ("write_file", "edit_file"):
        return f"error: unknown tool {name}"
    why = imp.refusal(rel, target, task["may"], protected)
    if why:
        return "error: " + why
    if name == "write_file":
        content = str(args.get("content", ""))
    else:
        text, old = target.read_text(), str(args.get("old", ""))
        if not old or text.count(old) != 1:
            return f"error: 'old' matched {text.count(old) if old else 0} times, need exactly 1"
        content = text.replace(old, str(args.get("new", "")))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)
    return "ok"


def run(task, repo, send=chat):
    """Drive the model until the check passes and it stops, or it runs out of steps."""
    protected = imp.check_files(task["done"], repo)
    user = (f"## Goal\n{task['goal']}\n\n## May change\n" + "\n".join(task["may"]) +
            (f"\n\n## Constraints\n{task['constraints']}" if task["constraints"] else "") +
            "\n\n## Start by reading\n" + "\n".join(task["read"]) + f"\n\n## Done when\n{task['done']}")
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    ptok = ctok = steps = 0
    for steps in range(1, MAX_STEPS + 1):
        reply = send(messages)
        ptok += reply.get("prompt_eval_count", 0)
        ctok += reply.get("eval_count", 0)
        message = reply["message"]
        messages.append(message)
        calls = message.get("tool_calls") or []
        for c in calls:
            fn = c["function"]
            result = call(fn["name"], fn.get("arguments") or {}, repo, task, protected)
            messages.append({"role": "tool", "tool_name": fn["name"], "content": result})
        if not calls:
            code, out = imp.sh(task["done"], repo)
            if code == 0:
                break
            messages.append({"role": "user", "content": f"The check still fails (exit {code}):\n{out[-3000:]}\nKeep going."})
    return {"passed": imp.sh(task["done"], repo)[0] == 0, "rounds": steps, "prompt_tokens": ptok, "completion_tokens": ctok}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--repo", default=".")
    a = ap.parse_args()
    if not imp.HOST or not imp.MODEL:
        sys.exit("set LOCAL_BASE and LOCAL_MODEL")
    started = time.time()
    try:
        result = run(imp.parse_task(Path(a.task)), Path(a.repo).resolve())
    except OSError as e:
        result = {"passed": False, "rounds": 0, "prompt_tokens": 0, "completion_tokens": 0, "error": str(e)}
    result["seconds"] = round(time.time() - started, 1)
    imp.LOG.parent.mkdir(parents=True, exist_ok=True)
    imp.LOG.open("a").write(json.dumps(result) + "\n")
    print(("PASS" if result["passed"] else "FAIL"), json.dumps(result))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
