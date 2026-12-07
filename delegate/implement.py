#!/usr/bin/env python3
"""Hand a coding task to the local Qwen on Ollama; get back a reviewed-by-tests diff.

    implement.py TASK.md [--repo DIR] [--rounds 2] [--in-place] [--cleanup]

Creates a git worktree on branch qwen/<task>, asks the model for file edits, applies them (allow-list enforced),
runs the task's test command, feeds failures back up to --rounds times, then prints a short report.
Nothing is committed. Review with: git -C <worktree> diff. Stdlib only.
A reply applies fully or not at all. Files the 'Done when' command depends on (tests, check scripts, build config) are
refused unless 'May change' names them exactly. A failed --in-place run restores the files it changed; a failed worktree
run leaves them in the worktree. "Done when" runs the model's code unsandboxed.
Env (same names as server.py): LOCAL_BASE (a trailing /v1 is ignored), LOCAL_MODEL (both required).
Optional: IMPLEMENT_NUM_CTX (196608), IMPLEMENT_THINK (low), IMPLEMENT_MAX_PROMPT_TOKENS (90000),
IMPLEMENT_NUM_PREDICT (-1, no output cap), IMPLEMENT_CHECK_TIMEOUT (600 seconds), IMPLEMENT_LOG,
IMPLEMENT_TEMPERATURE (0.2; "default" sends none, so the model's own sampling settings apply).
"""
import argparse, difflib, fnmatch, http.client, json, os, re, shlex, signal, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST = (os.environ.get("LOCAL_BASE") or "").rstrip("/")
HOST = HOST[:-3] if HOST.endswith("/v1") else HOST
MODEL = os.environ.get("LOCAL_MODEL", "")
NUM_CTX = int(os.environ.get("IMPLEMENT_NUM_CTX", "196608"))
NUM_PREDICT = int(os.environ.get("IMPLEMENT_NUM_PREDICT", "-1"))     # -1: no output cap
THINK = {"false": False, "true": True}.get(os.environ.get("IMPLEMENT_THINK", "low"), os.environ.get("IMPLEMENT_THINK"))
LOG = Path(os.environ.get("IMPLEMENT_LOG", "~/.local/state/local-delegate/implement.jsonl")).expanduser()
MAX_PROMPT_TOKENS = int(os.environ.get("IMPLEMENT_MAX_PROMPT_TOKENS", "90000"))
CHECK_TIMEOUT = int(os.environ.get("IMPLEMENT_CHECK_TIMEOUT", "600"))
TEMPERATURE = os.environ.get("IMPLEMENT_TEMPERATURE", "0.2")
TEST_DIRS = {"test", "tests", "__tests__", "testdata", "fixtures"}
CHECK_NAMES = ["test_*.py", "*_test.py", "check_*.py", "conftest.py", "*_test.go", "*.test.*", "*.spec.*", "test_*.sh",
               "*_test.sh", "makefile", "pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml", "package.json"]
ENV_PROBLEM = r"No module named|command not found|not found|ModuleNotFoundError|No such file"


def sh(cmd, cwd, timeout=CHECK_TIMEOUT):
    p = subprocess.Popen(cmd, cwd=cwd, shell=isinstance(cmd, str), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace", start_new_session=True)
    try:
        out = p.communicate(timeout=timeout)[0]
        return p.returncode, out
    except BaseException as e:
        os.killpg(p.pid, signal.SIGKILL)                       # children of the shell would otherwise keep running
        out = p.communicate()[0]
        if not isinstance(e, subprocess.TimeoutExpired):
            raise
        return 124, f"{out}\ncommand timed out after {timeout}s"


def parse_task(path: Path) -> dict:
    sections, cur = {}, None
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            cur = line[3:].strip().lower()
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    lines = lambda k: [l.strip() for l in sections.get(k, []) if l.strip() and not l.strip().startswith("<")]
    text = lambda k: "\n".join(sections.get(k, [])).strip()
    task = {"name": re.sub(r"[^a-z0-9-]+", "-", path.stem.lower()).strip("-"), "goal": text("goal"), "read": lines("read"),
            "may": lines("may change"), "constraints": (text("constraints") + ("\n- Shape: " + text("shape") if text("shape") and not text("shape").startswith("<") else "")).strip(), "done": "\n".join(lines("done when"))}
    for k in ("goal", "may", "done"):
        if not task[k]:
            sys.exit(f"task file is missing '## {k}' content")
    return task


def chat(messages):
    body = {"model": MODEL, "messages": messages, "stream": False, "think": THINK,
            "options": {"num_ctx": NUM_CTX, "num_predict": NUM_PREDICT,
                        **({} if TEMPERATURE == "default" else {"temperature": float(TEMPERATURE)})}}
    req = urllib.request.Request(f"{HOST}/api/chat", json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.load(r)


FILE_RE = re.compile(r"^=== (FILE|EDIT): (.+?) ===\n(.*?)^=== END ===", re.S | re.M)
HEADER_RE = re.compile(r"^=== (FILE|EDIT): (.+?) ===$", re.M)
EDIT_RE = re.compile(r"<<<<<<< SEARCH\n(.*?)\n?=======\n(.*?)\n?>>>>>>> REPLACE", re.S)


def check_files(done: str, wt: Path) -> set[Path]:
    """Existing files the 'Done when' command names, directly, by directory, or as a dotted module."""
    try:
        lex = shlex.shlex(done, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        tokens = done.split()
    root = wt.resolve()
    bases = [root] + [root / d for c, d in zip(tokens, tokens[1:]) if c == "cd"]
    found = set()
    for token in tokens:
        token = token.split("::")[0].split("=")[-1]
        if not token or token.startswith("-"):
            continue
        parts = token.split(".")
        names = [token] + ["/".join(parts[:i]) + ".py" for i in range(len(parts), 0, -1)]
        for base in bases:
            for name in names:
                f = (base / name).resolve()
                if f.is_file() and root in f.parents:
                    found.add(f)
                elif name == token and f.is_dir() and root in f.parents and f not in bases:
                    found.update(x for x in f.rglob("*") if x.is_file())
    return found


def refusal(rel: str, target: Path, allowed: list[str], protected: set[Path]) -> str:
    parts = rel.lower().split("/")
    if ".git" in parts:
        return f"path not allowed: {rel}"
    if rel in [a.removeprefix("./") for a in allowed]:                      # named exactly: the task author's choice
        return ""
    if not any(fnmatch.fnmatch(rel, a) for a in allowed):
        return f"path not allowed: {rel}"
    if (TEST_DIRS & set(parts[:-1]) or any(fnmatch.fnmatchcase(parts[-1], g) for g in CHECK_NAMES)
            or target.exists() and any(p.exists() and target.samefile(p) for p in protected)):
        return f"path not allowed: {rel} (the check depends on it; tests and check files are read-only)"
    return ""


def apply_reply(text: str, wt: Path, allowed: list[str], protected: set[Path] = frozenset(), journal: dict = None):
    """Return (changed paths, errors). Any error means nothing at all is written.
    journal collects, per changed path, the content before the first change and after the last one."""
    blocks = [(k, p.strip(), body) for k, p, body in FILE_RE.findall(text)]
    errors = [f"unterminated {k} block in {p.strip()}" for k, p in HEADER_RE.findall(FILE_RE.sub("", text))]
    root, staged = wt.resolve(), {}
    for kind, p, body in blocks:
        target = (root / p).resolve()
        if root not in target.parents:
            errors.append(f"path not allowed: {p}")
            continue
        rel = target.relative_to(root).as_posix()
        why = refusal(rel, target, allowed, protected)
        if why or target.is_dir():
            errors.append(why or f"path is a directory: {rel}")
            continue
        if kind == "FILE":
            staged[rel] = body if body.endswith("\n") else body + "\n"
            continue
        if rel not in staged and not target.is_file():
            errors.append(f"EDIT on missing file: {rel}")
            continue
        src = staged[rel] if rel in staged else target.read_text()
        pairs = EDIT_RE.findall(body)
        if not pairs or EDIT_RE.sub("", body).strip():
            errors.append(f"EDIT in {rel} has no parseable SEARCH/REPLACE block, or text outside one")
            continue
        for old, new in pairs:
            if src.count(old) != 1:
                errors.append(f"SEARCH text in {rel} matched {src.count(old)} times (need exactly 1): {old[:60]!r}")
                break
            src = src.replace(old, new)
        staged[rel] = src
    if errors or not blocks:
        return [], errors or ["no === FILE/EDIT === blocks found in the reply"]
    for rel, content in staged.items():
        target = root / rel
        entry = None
        if journal is not None:
            before = target.read_bytes() if target.is_file() else None
            made = [d for d in target.parents if root in d.parents and not d.exists()]
            entry = journal.setdefault(rel, {"before": before, "mode": target.stat().st_mode if before is not None else None,
                                             "dirs": made})
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        if content.startswith("#!"):
            target.chmod(target.stat().st_mode | 0o111)
        if entry is not None:
            entry["after"] = target.read_bytes()
    return list(staged), []


def restore(wt: Path, journal: dict) -> tuple[list[str], list[str]]:
    """Undo the run's own changes. A file someone else changed since the run wrote it is left alone."""
    restored, left = [], []
    for rel, e in journal.items():
        target = wt / rel
        if not target.is_file() or target.read_bytes() != e["after"]:
            left.append(rel)
            continue
        if e["before"] is None:
            target.unlink()
            for d in e["dirs"]:
                if not any(d.iterdir()):
                    d.rmdir()
        else:
            target.write_bytes(e["before"])
            target.chmod(e["mode"])
        restored.append(rel)
    return restored, left


def run_diff(wt: Path, journal: dict) -> str:
    """Diff of what the run changed only, so the user's own uncommitted edits are not mixed in."""
    out = []
    for rel, e in sorted(journal.items()):
        old, new = ((b or b"").decode(errors="replace").splitlines(keepends=True) for b in (e["before"], e["after"]))
        lines = difflib.unified_diff(old, new, "/dev/null" if e["before"] is None else f"a/{rel}", f"b/{rel}")
        out += [l if l.endswith("\n") else l + "\n\\ No newline at end of file\n" for l in lines]
    return "".join(out)


def expected_missing(out: str, wt: Path, allowed: list[str]) -> bool:
    """True when the 'missing' thing in the output is a file this task is allowed to create."""
    for line in (l for l in out.splitlines() if re.search(ENV_PROBLEM, l)):
        names = []
        for module in re.findall(r"No module named '?([\w.]+)", line):
            path = module.replace(".", "/")
            names += [path + ".py", path + "/__init__.py"]
        names += re.findall(r"[\w./-]+\.\w+", line)
        for name in (n.removeprefix("./") for n in names):
            for a in (a.removeprefix("./") for a in allowed):
                exact = not any(c in a for c in "*?[")
                if exact and (a == name or a.endswith("/" + name)) and not (wt / a).exists():
                    return True
                if not exact and fnmatch.fnmatch(name, a) and not (wt / name).exists():
                    return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--in-place", action="store_true", help="edit --repo directly (no worktree); the caller owns isolation")
    ap.add_argument("--cleanup", action="store_true", help="remove the worktree and branch afterwards")
    a = ap.parse_args()

    if not HOST or not MODEL:
        sys.exit("set LOCAL_BASE and LOCAL_MODEL (same variables as server.py), e.g. http://localhost:11434 and qwen3:14b")
    t = parse_task(Path(a.task))
    code, out = sh("git rev-parse --show-toplevel", a.repo)
    if code:
        sys.exit("not a git repo: " + out)
    repo = Path(out.strip())
    branch = f"qwen/{t['name']}"
    if a.in_place:
        wt = repo
    else:
        wt = Path("/tmp/implement") / f"{repo.name}-{t['name']}"
        if wt.exists():
            sys.exit(f"worktree {wt} exists; remove it first (git worktree remove --force {wt}; git branch -D {branch})")
        wt.parent.mkdir(parents=True, exist_ok=True)
        code, out = sh(["git", "worktree", "add", "-b", branch, str(wt), "HEAD"], repo)
        if code:
            sys.exit(out)

    protected = check_files(t["done"], wt)
    code, out = sh(t["done"], wt)
    if (code and re.search(ENV_PROBLEM, out) and not re.search(r"assert|Error:|FAILED|failed", out.replace("ModuleNotFoundError", ""))
            and not expected_missing(out, wt, t["may"])):
        if not a.in_place:
            sh(["git", "worktree", "remove", "--force", str(wt)], repo)
            sh(["git", "branch", "-D", branch], repo)
        sys.exit("preflight: the 'Done when' command cannot run here (environment problem, not a code failure):\n" + out[-800:])
    if code == 0:
        print("note: the check already passes before any change")

    files = []
    for p in t["read"]:
        fp = wt / p
        files.append(f"--- {p} ---\n{fp.read_text()}" if fp.is_file() else f"--- {p} --- (does not exist yet)")
    user = (f"# Task: {t['name']}\n\n## Goal\n{t['goal']}\n\n## May change\n" + "\n".join(t["may"]) +
            (f"\n\n## Constraints\n{t['constraints']}" if t["constraints"] else "") +
            f"\n\n## Done when this passes (run from the repo root)\n{t['done']}\n\n## Files\n" + "\n\n".join(files))
    system = (HERE / "implement-rules.md").read_text()
    est = (len(system) + len(user)) // 3
    if est > MAX_PROMPT_TOKENS:
        sys.exit(f"prompt ~{est} tokens exceeds {MAX_PROMPT_TOKENS}; trim the Read list")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    started, ptok, ctok, passed, last_out, notes = time.time(), 0, 0, False, "", []
    rounds, journal, error, finished = 0, {}, "", False
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("terminated"))
    try:
        for rounds in range(1, a.rounds + 1):
            try:
                r = chat(messages)
                reply = r["message"]["content"]
            except (OSError, http.client.HTTPException, ValueError, KeyError) as e:
                error = last_out = f"Ollama request to {HOST} failed: {type(e).__name__}: {e}"
                break
            ptok += r.get("prompt_eval_count", 0)
            ctok += r.get("eval_count", 0)
            if r.get("prompt_eval_count", NUM_CTX) < est * 0.5:
                notes.append(f"WARNING: prompt_eval_count {r.get('prompt_eval_count')} is far below the ~{est} tokens sent: Ollama may have truncated the prompt")
            notes += [l for l in reply.splitlines() if l.startswith("NOTE:")]
            changed, errors = apply_reply(reply, wt, t["may"], protected, journal)
            messages.append({"role": "assistant", "content": reply})
            if errors:
                last_out = "could not apply the reply:\n" + "\n".join(errors)
                named = {p.strip() for _, p, _ in FILE_RE.findall(reply)}
                cur = "".join(f"\n--- current {p} ---\n{(wt / p).read_text()}" for p in sorted(named)
                              if (wt / p).is_file() and wt.resolve() in (wt / p).resolve().parents)
                messages.append({"role": "user", "content": last_out + "\nNothing from that reply was applied. Reply again with every change, using the required format and only allowed paths." + cur})
                continue
            code, out = sh(t["done"], wt)
            last_out = out[-3000:]
            if code == 0:
                passed = True
                break
            messages.append({"role": "user", "content": f"The check failed (exit {code}). Last output:\n{last_out}\nFix the code and reply in the same format."})
        finished = True
    finally:
        if not finished and a.in_place:                        # interrupted or crashed: do not leave edits behind
            print("restored: {}; NOT restored: {}".format(*(", ".join(x) or "none" for x in restore(wt, journal))))

    secs = round(time.time() - started, 1)
    diff_path = Path("/tmp/implement") / f"{wt.name}-{t['name']}.diff"
    diff_path.parent.mkdir(parents=True, exist_ok=True)
    if a.in_place:
        diff = run_diff(wt, journal)
        stat = "changed: " + (", ".join(sorted(journal)) or "nothing")
    else:
        stat, diff = "", ""
        if journal:
            sh(["git", "add", "-N", "--", *sorted(journal)], wt)
            _, stat = sh(["git", "diff", "--stat"], wt)
            _, diff = sh(["git", "diff"], wt)
    diff_path.write_text(diff)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.open("a").write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "task": t["name"], "passed": passed, "rounds": rounds,
                                    "prompt_tokens": ptok, "completion_tokens": ctok, "seconds": secs, "model": MODEL, **({"error": error} if error else {})}) + "\n")
    print(f"{'PASS' if passed else 'FAIL'}  task={t['name']} rounds={rounds} qwen_tokens={ptok}+{ctok} {secs}s")
    print(f"worktree: {wt}\nbranch:   {'(in place)' if a.in_place else branch}\ndiff:     {diff_path} ({len(diff.splitlines())} lines)\n{stat.strip()}")
    for n in notes:
        print(n)
    if not passed:
        print("--- last failure ---\n" + last_out[-1500:])
        if a.in_place:
            restored, left = restore(wt, journal)
            print(f"restored: {', '.join(restored) or 'nothing to restore'}")
            if left:
                print(f"NOT restored (changed after the run wrote them; check by hand): {', '.join(left)}")
        else:
            print(f"left in the worktree: {', '.join(sorted(journal)) or 'no changes'}"
                  + ("" if a.cleanup else f"\nremove: git worktree remove --force {wt}; git branch -D {branch}"))
    if a.cleanup and not a.in_place:
        sh(["git", "worktree", "remove", "--force", str(wt)], repo)
        sh(["git", "branch", "-D", branch], repo)
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
