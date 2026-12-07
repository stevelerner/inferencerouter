#!/usr/bin/env python3
"""Which change makes local qwen code better? Runs only qwen: no Claude calls, no cost.

    run.py check                                  # tasks are sound (no model calls)
    run.py run [-n 3] [--arms A ...] [--tasks T ...]   # resumes: finished runs are skipped; easy tasks only if named
    run.py report

Needs LOCAL_BASE and LOCAL_MODEL for 'run'. The checks run qwen's code unsandboxed.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

from summary import summarize, table

HERE = Path(__file__).resolve().parent
TASKS = HERE / "tasks"
RESULTS = HERE / "results.jsonl"
KEEP = Path("/tmp/eval")
RUN_TIMEOUT = int(os.environ.get("EVAL_RUN_TIMEOUT", "1800"))   # seconds for one implement.py run
# Each arm differs from baseline in exactly one thing, except combinations.
ARMS = {
    "baseline": {},
    "agent": {"agent": True},       # 1. tool loop instead of one-shot implement.py
    "think": {"think": "low"},      # 2. thinking on
    "shape": {"shape": True},       # 3. one-line Shape hint in the spec
    "pattern": {"pattern": True},   # 4. a pattern file to copy
    "agent-think": {"agent": True, "think": "low"},     # both together
    "best-of-3": {"attempts": 3},   # fresh attempts until one passes the visible check
    "full-test": {"full": True},    # the visible test covers every stated requirement
    "think-full": {"think": "low", "full": True},       # both together: what the rule now asks for
    "think-default": {"think": "true"},                 # thinking at the model's own default level
    "think-full-default": {"think": "true", "full": True},
    "agent-default": {"agent": True, "think": "true"},
}
DONE = "python3 -m unittest {} -q"


def load(tid):
    d = TASKS / tid
    return {**json.loads((d / "task.json").read_text()), "id": tid, "dir": d}


def visible_test(task):
    return next(p.stem for p in (task["dir"] / "repo").glob("test_*.py"))


def task_file(task, arm):
    options = ARMS[arm]
    read = list(task["read"])
    constraints = task["constraints"]
    if options.get("pattern"):
        read.append(task["pattern"])
        constraints += f"\n- Follow the style of {task['pattern']}."
    parts = [("Goal", task["goal"]), ("Read", "\n".join(read)), ("May change", "\n".join(task["may"])),
             ("Constraints", constraints), ("Shape", task["shape"] if options.get("shape") else ""),
             ("Done when", DONE.format(visible_test(task)))]
    return "".join(f"## {title}\n{body}\n\n" for title, body in parts if body)


def sh(cmd, cwd, env=None, timeout=RUN_TIMEOUT):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **(env or {})}
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return p.returncode, p.stdout + p.stderr


def make_repo(task, path, full=False):
    shutil.copytree(task["dir"] / "repo", path)
    if full:
        shutil.copy(task["dir"] / "full_test.py", path / f"{visible_test(task)}.py")
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.name=eval", "-c", "user.email=eval@localhost",
                                                "-c", "commit.gpgsign=false", "commit", "-qm", "base"]):
        code, out = sh(["git", *cmd], path)
        assert code == 0, out


def changes(repo):
    sh(["git", "add", "-AN"], repo)
    names = sh(["git", "diff", "--name-only"], repo)[1].split()
    return [n for n in names if "__pycache__" not in n], sh(["git", "diff"], repo)[1]


def diff_lines(diff):
    return sum(l.startswith(("+", "-")) and not l.startswith(("+++", "---")) for l in diff.splitlines())


def grade(task, repo):
    """0: visible check fails or files out of scope. 1: passes it but not the held-out tests. 2: passes both."""
    names, _ = changes(repo)
    test = [sys.executable, "-m", "unittest", "-q"]
    if set(names) - set(task["may"]) or sh(test + [visible_test(task)], repo, timeout=60)[0]:
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(repo, copy)
        shutil.copy(task["dir"] / "hidden_test.py", copy / "test_hidden.py")
        return 1 if sh(test + ["test_hidden"], copy, timeout=60)[0] else 2


def best_of(n, attempt):
    """Retry until the visible check passes (score > 0). Held-out results never steer the choice."""
    rows = []
    for i in range(n):
        rows.append(attempt(i))
        if rows[-1]["score"]:
            break
    return {**rows[-1], "attempts": len(rows), "seconds": round(sum(r["seconds"] for r in rows), 1),
            "tokens": sum(r["tokens"] for r in rows)}


def attempt_once(task, arm, name):
    work = KEEP / f"{name}-{time.strftime('%Y%m%d%H%M%S')}"
    repo = work / "repo"
    work.mkdir(parents=True)
    make_repo(task, repo, ARMS[arm].get("full", False))
    spec = work / f"{name}.md"
    spec.write_text(task_file(task, arm))
    log = work / "log.jsonl"
    env = {"IMPLEMENT_LOG": str(log), "IMPLEMENT_THINK": ARMS[arm].get("think", "false")}
    if ARMS[arm].get("agent"):
        cmd = [sys.executable, str(HERE / "agent.py"), str(spec), "--repo", str(repo)]
    else:
        cmd = [sys.executable, str(HERE.parent / "implement.py"), str(spec), "--repo", str(repo), "--in-place"]
    started = time.time()
    code, out = sh(cmd, repo, env)
    seconds = round(time.time() - started, 1)
    (work / "output.txt").write_text(out)
    rows = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    info = rows[-1] if rows else {}
    if info.get("error") or (not info and code != 124):      # setup or Ollama trouble is not a model result
        sys.exit(f"{name}: run did not complete, nothing recorded. See {work / 'output.txt'}\n{out[-800:]}")
    _, diff = changes(repo)
    if not diff:                                            # implement.py rolls back a failure; keep its attempt
        attempt = Path("/tmp/implement") / f"{repo.name}-{spec.stem.lower()}.diff"
        diff = attempt.read_text() if attempt.exists() and attempt.stat().st_mtime >= started else ""
    (work / "run.diff").write_text(diff)
    return {"score": grade(task, repo), "seconds": seconds,
           "tokens": info.get("prompt_tokens", 0) + info.get("completion_tokens", 0),
           "diff_lines": diff_lines(diff), "rounds": info.get("rounds"), "timeout": code == 124,
           "work": str(work)}


def run_once(task, arm, rep, results):
    name = f"{task['id']}-{arm}-{rep}"
    result = best_of(ARMS[arm].get("attempts", 1),
                     lambda i: attempt_once(task, arm, f"{name}-a{i + 1}" if i else name))
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "task": task["id"], "arm": arm, "rep": rep,
           "model": os.environ["LOCAL_MODEL"], **result}
    with results.open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(f"{name}: score={row['score']} {row['seconds']}s tokens={row['tokens']} rounds={row['rounds']}", flush=True)


def read_rows(results):
    return [json.loads(l) for l in results.read_text().splitlines()] if results.exists() else []


def cmd_check(a):
    bad = 0
    for tid in a.tasks:
        task = load(tid)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            make_repo(task, repo)
            base = grade(task, repo)
            shutil.copytree(task["dir"] / "gold", repo, dirs_exist_ok=True)
            gold = grade(task, repo)
            full = None
            if (task["dir"] / "full_test.py").exists():
                repo = Path(tmp) / "full"
                make_repo(task, repo, full=True)
                full_base = grade(task, repo)
                shutil.copytree(task["dir"] / "gold", repo, dirs_exist_ok=True)
                full = (full_base, grade(task, repo))
        ok = base == 0 and gold == 2 and full in (None, (0, 2))
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {tid}: base={base} (want 0) gold={gold} (want 2) full-test={full}")
    sys.exit(1 if bad else 0)


def cmd_run(a):
    base = os.environ.get("LOCAL_BASE", "").rstrip("/").removesuffix("/v1")
    if not base or not os.environ.get("LOCAL_MODEL"):
        sys.exit("set LOCAL_BASE and LOCAL_MODEL")
    try:
        urllib.request.urlopen(f"{base}/api/tags", timeout=5).close()
    except OSError as e:
        sys.exit(f"Ollama at {base} is unreachable: {e}")
    for tid in a.tasks:                                      # fail before the first model call, not hours in
        task = load(tid)
        for arm in a.arms:
            needs = {"shape": "shape", "pattern": "pattern", "full": "full_test.py"}
            for option, need in needs.items():
                if ARMS[arm].get(option) and not (need in task or (task["dir"] / need).exists()):
                    sys.exit(f"{tid}: arm {arm} needs {need}")
    done = {(r["task"], r["arm"], r["rep"]) for r in read_rows(a.results)}
    # Arms are interleaved so drift on the model host does not favor one of them.
    for rep in range(1, a.n + 1):
        for tid in a.tasks:
            for arm in a.arms:
                if (tid, arm, rep) not in done:
                    run_once(load(tid), arm, rep, a.results)


def cmd_report(a):
    rows = [r for r in read_rows(a.results) if r["task"] in a.tasks]
    if not rows:
        sys.exit("no results yet")
    rows.sort(key=lambda r: list(ARMS).index(r["arm"]))
    print(table(summarize(rows)))
    print("\nSolid runs per task (solid/runs):\n")
    arms = [x for x in ARMS if any(r["arm"] == x for r in rows)]
    print("| task | " + " | ".join(arms) + " |")
    print("|---" * (len(arms) + 1) + "|")
    for tid in sorted({r["task"] for r in rows}):
        cells = []
        for arm in arms:
            rs = [r for r in rows if r["task"] == tid and r["arm"] == arm]
            cells.append(f"{sum(r['score'] == 2 for r in rs)}/{len(rs)}" if rs else "-")
        print(f"| {tid} | " + " | ".join(cells) + " |")
    if len({sum(r["arm"] == x for r in rows) for x in arms}) > 1:
        print("\nWARNING: arms have different run counts; finish the run before comparing.")


def main():
    all_tasks = sorted(p.name for p in TASKS.iterdir() if p.is_dir())
    hard = [t for t in all_tasks if not load(t).get("easy")]
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("check", cmd_check), ("run", cmd_run), ("report", cmd_report)):
        p = sub.add_parser(name)
        p.set_defaults(f=fn)
        p.add_argument("--results", type=Path, default=RESULTS)
        p.add_argument("--tasks", nargs="+", default=all_tasks if name == "check" else hard, choices=all_tasks)
        if name == "run":
            p.add_argument("-n", type=int, default=3)
            p.add_argument("--arms", nargs="+", default=list(ARMS), choices=list(ARMS))
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
