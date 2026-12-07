#!/usr/bin/env python3
"""How big a piece can local qwen take? One big multi-file feature spec against the same spec split into pieces.

    multi.py check                     # each task is sound: base fails every piece test, gold passes all + hidden (no model)
    multi.py run [-n 3] [--tasks T ...] [--arms big split]   # resumes; needs LOCAL_BASE and LOCAL_MODEL
    multi.py report

Tasks live in tasks-multi/<name>/: repo/ (the project before the feature), gold/ (changed files after it), tests/ (visible
tests, one per piece), hidden_test.py (held-out cases), spec.json (big spec, per-piece specs, read list).

Both arms see the same visible tests and are graded the same way; only the packaging differs:
- big:   one implement.py run, Goal and Constraints for the whole feature, every source file allowed, all piece tests at once.
- split: one implement.py run per piece, in order, each with its own Goal/Constraints/May change and its test added on top of
         the earlier ones (Done when runs all tests so far). The repo is committed after each passed piece. A failed piece
         ends the run, as the workflow says (escalate to Claude after a failed task).
implement.py runs with --rounds 3 (first try plus two fix rounds with the failing output) and its own defaults otherwise
(thinking low, temperature 0.2), i.e. exactly how delegation runs today.
Score per run: 2 = all visible tests and the hidden test pass, only allowed files changed; 1 = visible pass, hidden fails;
0 = otherwise. Model-written code runs UNSANDBOXED.
"""
import argparse, json, os, shutil, statistics, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS = HERE / os.environ.get("MULTI_TASKS", "tasks-multi")   # tasks-ladder / results-ladder for the complexity ladder
OUT = HERE / os.environ.get("MULTI_OUT", "results-multi")
KEEP = Path("/tmp/eval-multi")
ROUNDS = int(os.environ.get("MULTI_ROUNDS", "3"))
TIMEOUT = int(os.environ.get("MULTI_TIMEOUT", "3600"))


def sh(cmd, cwd, env=None, timeout=TIMEOUT):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **(env or {})}
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return p.returncode, p.stdout + p.stderr


def git(repo, *args):
    code, out = sh(["git", "-c", "user.name=eval", "-c", "user.email=eval@localhost", "-c", "commit.gpgsign=false", *args], repo)
    assert code == 0, out
    return out


def load(name):
    d = TASKS / name
    return {**json.loads((d / "spec.json").read_text()), "name": name, "dir": d}


def new_repo(task, path):
    shutil.copytree(task["dir"] / "repo", path)
    git(path, "init", "-q")
    git(path, "add", "-A")
    git(path, "commit", "-qm", "base")


def add_tests(task, repo, names):
    for n in names:
        shutil.copy(task["dir"] / "tests" / f"{n}.py", repo / f"{n}.py")


def unittest_cmd(names):
    return "python3 -m unittest " + " ".join(names) + " -q"


def all_source(task):
    return sorted({p for piece in task.get("pieces", []) for p in piece["may"]} | set(task["big"]["may"]))


def task_md(goal, read, may, constraints, done):
    parts = [("Goal", goal), ("Read", "\n".join(read)), ("May change", "\n".join(may)),
             ("Constraints", constraints), ("Done when", done)]
    return "".join(f"## {t}\n{b}\n\n" for t, b in parts if b)


class InfraError(Exception):
    """Ollama or the harness failed (e.g. HTTP 500): not a model result. The run is dropped and redone by the next pass."""


def implement(spec_text, repo, work, name):
    spec = work / f"{name}.md"
    spec.write_text(spec_text)
    log = work / f"{name}.log.jsonl"
    started = time.time()
    code, out = sh([sys.executable, str(HERE.parent / "implement.py"), str(spec), "--repo", str(repo), "--in-place",
                    "--rounds", str(ROUNDS)], repo, {"IMPLEMENT_LOG": str(log)})
    (work / f"{name}.out.txt").write_text(out)
    rows = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    info = rows[-1] if rows else {}
    if info.get("error") or (not info and code != 124):
        raise InfraError(f"{name}: implement.py did not complete, nothing recorded. See {work / (name + '.out.txt')}\n{out[-400:]}")
    return {"passed": bool(info.get("passed")), "rounds": info.get("rounds"), "seconds": round(time.time() - started, 1),
            "tokens": info.get("prompt_tokens", 0) + info.get("completion_tokens", 0), "timeout": code == 124}


def grade(task, repo):
    """2: every visible test and the hidden test pass and only allowed files changed. 1: visible pass, hidden fails. 0: else."""
    sh(["git", "add", "-AN"], repo)
    changed = [n for n in sh(["git", "diff", "--name-only", git(repo, "rev-list", "--max-parents=0", "HEAD").strip()],
                             repo)[1].split() if "__pycache__" not in n]
    allowed = set(all_source(task)) | {f"{t}.py" for t in task["tests"]}
    if set(changed) - allowed:
        return 0, changed
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(repo, copy, ignore=shutil.ignore_patterns(".git"))
        add_tests(task, copy, task["tests"])                         # the untouched originals, whatever happened in the run
        if sh([sys.executable, "-m", "unittest", *task["tests"], "-q"], copy, timeout=120)[0]:
            return 0, changed
        shutil.copy(task["dir"] / "hidden_test.py", copy / "test_hidden.py")
        return (1 if sh([sys.executable, "-m", "unittest", "test_hidden", "-q"], copy, timeout=120)[0] else 2), changed


def run_big(task, repo, work):
    add_tests(task, repo, task["tests"])
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "tests")
    b = task["big"]
    r = implement(task_md(b["goal"], all_source(task) + [f"{t}.py" for t in task["tests"]], b["may"], b["constraints"],
                          unittest_cmd(task["tests"])), repo, work, "big")
    return {**r, "pieces": [r], "pieces_passed": int(r["passed"])}


def run_split(task, repo, work):
    pieces, done = [], []
    for i, (piece, test) in enumerate(zip(task["pieces"], task["tests"]), 1):
        add_tests(task, repo, [test])
        done.append(test)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", f"test {i}")
        r = implement(task_md(piece["goal"], all_source(task) + [f"{t}.py" for t in done], piece["may"], piece["constraints"],
                              unittest_cmd(done)), repo, work, f"piece{i}")
        pieces.append(r)
        if not r["passed"]:
            break
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", f"piece {i}")
    return {"passed": all(p["passed"] for p in pieces) and len(pieces) == len(task["pieces"]),
            "rounds": sum(p["rounds"] or 0 for p in pieces), "seconds": round(sum(p["seconds"] for p in pieces), 1),
            "tokens": sum(p["tokens"] for p in pieces), "timeout": any(p["timeout"] for p in pieces),
            "pieces": pieces, "pieces_passed": sum(p["passed"] for p in pieces)}


def rows():
    f = OUT / "results.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []


def cmd_run(a):
    if not os.environ.get("LOCAL_BASE") or not os.environ.get("LOCAL_MODEL"):
        sys.exit("set LOCAL_BASE and LOCAL_MODEL")
    OUT.mkdir(exist_ok=True)
    done = {(r["task"], r["arm"], r["rep"]) for r in rows()}
    names = a.tasks or sorted(p.name for p in TASKS.iterdir() if (p / "spec.json").exists())
    for rep in range(1, a.n + 1):                        # one full repetition at a time, so a partial run stays balanced
        for name in names:
            task = load(name)
            for arm in a.arms:
                if (name, arm, rep) in done:
                    continue
                work = KEEP / f"{name}-{arm}-{rep}-{time.strftime('%Y%m%d%H%M%S')}"
                work.mkdir(parents=True)
                repo = work / "repo"
                new_repo(task, repo)
                try:
                    r = (run_big if arm == "big" else run_split)(task, repo, work)
                except InfraError as e:
                    print(f"{name} {arm} r{rep}: SKIPPED (infrastructure, redone on the next pass): {e}", flush=True)
                    continue
                score, changed = grade(task, repo)
                row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "task": name, "rung": task.get("rung"), "arm": arm, "rep": rep,
                       "model": os.environ["LOCAL_MODEL"], "score": score, "changed": changed, "work": str(work), **r}
                with (OUT / "results.jsonl").open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"{name} {arm} r{rep}: score={score} pieces={r['pieces_passed']}/{1 if arm == 'big' else len(task['pieces'])} "
                      f"rounds={[p['rounds'] for p in r['pieces']]} {r['seconds']}s tokens={r['tokens']}", flush=True)
    cmd_report(a)


def cmd_report(a):
    data = rows()
    print("| task | arm | runs | score 2 (all tests) | score 1 (hidden fails) | score 0 | median s | median tokens | rounds used per piece |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name in sorted({r["task"] for r in data}):
        for arm in ("big", "split"):
            rs = [r for r in data if (r["task"], r["arm"]) == (name, arm)]
            if not rs:
                continue
            n = [sum(r["score"] == s for r in rs) for s in (2, 1, 0)]
            print(f"| {name} {rs[0].get('rung') or ''} | {arm} | {len(rs)} | {n[0]} | {n[1]} | {n[2]} | {statistics.median(r['seconds'] for r in rs):g} "
                  f"| {statistics.median(r['tokens'] for r in rs):g} | {'; '.join(str([p['rounds'] for p in r['pieces']]) for r in rs)} |")
    for arm in ("big", "split"):
        rs = [r for r in data if r["arm"] == arm]
        if rs:
            print(f"\n{arm}: {sum(r['score'] == 2 for r in rs)}/{len(rs)} fully correct, "
                  f"{sum(r['score'] >= 1 for r in rs)}/{len(rs)} pass the visible tests")


def cmd_check(a):
    bad = []
    for name in sorted(p.name for p in TASKS.iterdir() if (p / "spec.json").exists()):
        task = load(name)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            shutil.copytree(task["dir"] / "repo", base)
            add_tests(task, base, task["tests"])
            for t in task["tests"]:
                if not sh([sys.executable, "-m", "unittest", t, "-q"], base, timeout=60)[0]:
                    bad.append(f"{name}: {t} already passes on the base repo")
            gold = Path(tmp) / "gold"
            shutil.copytree(task["dir"] / "repo", gold)
            shutil.copytree(task["dir"] / "gold", gold, dirs_exist_ok=True)
            new = Path(tmp) / "gitgold"
            new_repo(task, new)
            shutil.copytree(task["dir"] / "gold", new, dirs_exist_ok=True)
            score, changed = grade(task, new)
            if score != 2:
                bad.append(f"{name}: gold scores {score}")
            # each piece's test passes once the earlier pieces' gold files are in (split order is coherent)
            for i, piece in enumerate(task.get("pieces", [])):
                part = Path(tmp) / f"part{i}"
                shutil.copytree(task["dir"] / "repo", part)
                for p in [p for pc in task["pieces"][:i + 1] for p in pc["may"]]:
                    if (task["dir"] / "gold" / p).exists():
                        shutil.copy(task["dir"] / "gold" / p, part / p)
                add_tests(task, part, task["tests"][:i + 1])
                code, out = sh([sys.executable, "-m", "unittest", *task["tests"][:i + 1], "-q"], part, timeout=60)
                if code:
                    bad.append(f"{name}: piece {i + 1} gold does not pass its tests:\n{out[-600:]}")
            gold_hidden = Path(tmp) / "gh"
            shutil.copytree(gold, gold_hidden)
            shutil.copy(task["dir"] / "hidden_test.py", gold_hidden / "test_hidden.py")
            if sh([sys.executable, "-m", "unittest", "test_hidden", "-q"], gold_hidden, timeout=60)[0]:
                bad.append(f"{name}: hidden test fails on gold")
            shutil.copy(task["dir"] / "hidden_test.py", base / "test_hidden.py")
            if not sh([sys.executable, "-m", "unittest", "test_hidden", "-q"], base, timeout=60)[0]:
                bad.append(f"{name}: hidden test passes on the base repo")
        print(f"{name}: rung {task.get('rung', '-')}, {len(task.get('pieces', []))} pieces, files {all_source(task)}")
    sys.exit("BAD:\n" + "\n".join(bad) if bad else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "run", "report"])
    ap.add_argument("-n", type=int, default=3)
    ap.add_argument("--tasks", nargs="*")
    ap.add_argument("--arms", nargs="*", default=["big", "split"])
    a = ap.parse_args()
    {"check": cmd_check, "run": cmd_run, "report": cmd_report}[a.cmd](a)
