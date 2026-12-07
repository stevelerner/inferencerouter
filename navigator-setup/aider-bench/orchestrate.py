#!/usr/bin/env python3
"""Aider polyglot benchmark over the models in matrix.toml. Stop and start whenever you like; it picks up where it left.

    orchestrate.py status                  # results so far, live, per run (reads files only: no GPU, no Docker)
    orchestrate.py compare A B             # same exercises, run A against run B: who solved what
    orchestrate.py check                   # what a start would do: runs, exercises left, partial exercises to redo
    orchestrate.py start [--only a,b] [--round 1] [--hours 3]    # detached; returns at once
    orchestrate.py run   [same options]    # the same in the foreground
    orchestrate.py stop                    # stop cleanly (the exercise in flight is redone on the next start)
    orchestrate.py report                  # write results/report.md
    orchestrate.py retry-timeouts [--only a,b]   # reset exercises whose tests hit the test timeout; the next start redoes them
    orchestrate.py promote [--top 2] [--repeats 1]   # stage B/C: best screened runs -> all 225 exercises + repeats

Like rsync, it is idempotent: every command can be repeated, and `start` only does what is left.
- One exercise is the unit of progress. Aider caches each finished exercise's result in its folder.
- An exercise that was cut off (stop, crash, reboot) is restored to its pristine files before the next start, so the
  model never sees its own half-finished edits.
- A run's settings are recorded; if matrix.toml or the exercise subset changed since, that run refuses to continue
  (rename it) instead of mixing two setups into one number.
- Only one orchestrator runs at a time (a file lock that disappears when the process does).
- `--hours N` stops by itself after N hours. A failed run is retried once, then skipped, and the next run goes ahead.

What a run is: benchmark.py inside the aider-benchmark Docker image (model-written code never runs on the host),
exercises from polyglot-subset (make_subset.py), edit format "whole", 2 tries, the model's own sampling (Aider's default
temperature 0 is switched off), thinking level through Ollama's OpenAI-compatible endpoint.
"""
import argparse, fcntl, hashlib, json, math, os, re, shutil, signal, subprocess, sys, time, tomllib, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
AIDER = Path(os.environ.get("AIDER_SRC", Path.home() / "bench/aider-src"))
BENCH = AIDER / "tmp.benchmarks"
SETTINGS = AIDER / "tmp.model-settings"
LOGS = Path(os.environ.get("BENCH_LOGS", Path.home() / "aider-bench-logs"))
OUT = HERE / "results"
DEFAULT_SUBSET = "polyglot-subset"      # the 77-exercise screen; polyglot-full is all 225
STAMP = "2026-12-06-00-00-00"            # fixed date prefix: Aider reuses a folder with this name, so a start resumes
OLLAMA = "http://127.0.0.1:11434"
EDIT_FORMAT, TRIES = "whole", 2
RUN_TIMEOUT = int(os.environ.get("BENCH_RUN_TIMEOUT", 12 * 3600))      # seconds for one model's whole run, per attempt
MIN_FREE_GB = 100
TICK = 60                                # seconds between progress lines
STOP = {"why": None}


# ----------------------------------------------------------------------------- small helpers
def log(msg):
    print(f"{time.strftime('%F %T')} {msg}", flush=True)


def ollama(path, body=None):
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode() if body else None, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def installed():
    return {m["name"] for m in ollama("/api/tags")["models"]}


def gpu_apps():
    return subprocess.run(["nvidia-smi", "--query-compute-apps=name", "--format=csv,noheader"],
                          capture_output=True, text=True).stdout.strip()


def unload_all():
    try:
        for m in ollama("/api/ps").get("models", []):
            ollama("/api/generate", {"model": m["name"], "keep_alive": 0})
    except Exception as e:
        log(f"could not unload models: {e}")


def free_gpu(wait=300):
    """Unload every Ollama model, then wait for the GPU to empty (unloading takes a while)."""
    unload_all()
    deadline = time.time() + wait
    time.sleep(5)
    while (apps := gpu_apps()) and time.time() < deadline:
        time.sleep(5)
    if apps:
        raise RuntimeError(f"GPU still in use after {wait}s: {apps}")


def load_matrix():
    runs = tomllib.loads((HERE / "matrix.toml").read_text())["run"]
    extra = HERE / "matrix.finalists.toml"           # written by `promote`
    return runs + (tomllib.loads(extra.read_text())["run"] if extra.exists() else [])


def select(runs, only=None, rnd=None):
    if only:
        names = only.split(",")
        unknown = set(names) - {r["name"] for r in runs}
        if unknown:
            sys.exit(f"unknown run(s): {', '.join(sorted(unknown))}")
        runs = [r for r in runs if r["name"] in names]
    if rnd:
        runs = [r for r in runs if str(r.get("round", "1")) == str(rnd)]
    return runs


def dirname_of(run):
    return f"{STAMP}--{run['name']}"


def effort_of(run):
    """The thinking level to send. "auto" = high if Ollama says the model has a thinking mode, else none."""
    e = run.get("effort")
    if e != "auto":
        return e
    try:
        caps = ollama("/api/show", {"model": run["model"]}).get("capabilities", [])
    except Exception:
        return None
    return "high" if "thinking" in caps else None


def subset_of(run):
    return run.get("subset", DEFAULT_SUBSET)


def exercise_names(subset=DEFAULT_SUBSET):
    return sorted(p.relative_to(BENCH / subset).as_posix() for p in (BENCH / subset).glob("*/exercises/practice/*") if p.is_dir())


def subset_id(subset=DEFAULT_SUBSET):
    return hashlib.sha1("\n".join(exercise_names(subset)).encode()).hexdigest()[:10]


def results_of(dirname):
    """{exercise: result json} for every exercise finished in this run folder."""
    out = {}
    base = BENCH / dirname
    for f in base.glob("*/exercises/practice/*/.aider.results.json"):
        try:
            out[f.parent.relative_to(base).as_posix()] = json.loads(f.read_text())
        except json.JSONDecodeError:
            pass                                          # half-written: counts as not finished
    return out


def summarize(dirname):
    rs = list(results_of(dirname).values())
    n = len(rs)
    if not n:
        return {"done": 0}
    p1 = sum(bool(r["tests_outcomes"][:1] and r["tests_outcomes"][0]) for r in rs)
    p2 = sum(any(r["tests_outcomes"][:TRIES]) for r in rs)
    return {"done": n, "p1": 100 * p1 / n, "p2": 100 * p2 / n,
            "secs": sum(r.get("duration", 0) for r in rs) / n,
            "malformed": sum(bool(r.get("num_malformed_responses")) for r in rs),
            "timeouts": sum(bool(r.get("test_timeouts")) for r in rs),
            "tokens": sum(r.get("completion_tokens", 0) for r in rs) / n}


def run_config(run):
    commit = subprocess.run(["git", "-C", str(AIDER), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    sub = subset_of(run)
    cfg = {"model": run["model"], "effort": effort_of(run), "edit_format": EDIT_FORMAT, "tries": TRIES,
           "subset": subset_id(sub), "exercises": len(exercise_names(sub)), "aider": commit}
    if sub != DEFAULT_SUBSET:                      # only added for the new kinds of run, so recorded configs stay equal
        cfg["subset_name"] = sub
    if run.get("seed_from"):
        cfg["seed_from"] = run["seed_from"]
    return cfg


def status_file():
    f = OUT / "status.json"
    return json.loads(f.read_text()) if f.exists() else {}


def save_status(status):
    OUT.mkdir(exist_ok=True)
    (OUT / "status.json").write_text(json.dumps(status, indent=1))


def lock_holder():
    """pid of a running orchestrator, or None. The flock is released by the kernel when the process dies."""
    f = OUT / "orchestrate.lock"
    if not f.exists():
        return None
    with open(f, "a+") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return None
        except OSError:
            fh.seek(0)
            return int(fh.read().strip() or 0) or None


# ----------------------------------------------------------------------------- docker
def docker_cmd(args, name):
    return ["docker", "run", "--rm", "--name", name, "--memory=12g", "--memory-swap=12g",
            # host network: the bridge cannot reach the host's Ollama on this box (firewall); see the plan doc
            "--network", "host",
            "-v", f"{AIDER}:/aider", "-v", f"{BENCH}:/benchmarks",
            "-e", "OPENAI_API_KEY=ollama", "-e", "OPENAI_API_BASE=http://127.0.0.1:11434/v1",
            "-e", "AIDER_DOCKER=1", "-e", "AIDER_BENCHMARK_DIR=/benchmarks", "-w", "/aider",
            "aider-benchmark", "bash", "-lc", args]


def docker_run(args, name, timeout, logfile, tick=None, deadline=None):
    """Run a container, call tick() every TICK seconds. Returns an exit code, or 'stopped' / 'deadline' / 124."""
    started = time.time()
    with open(logfile, "a") as f:
        f.write(f"\n=== {time.strftime('%F %T')} {args}\n")
        f.flush()
        p = subprocess.Popen(docker_cmd(args, name), stdout=f, stderr=subprocess.STDOUT)
        last = 0
        while p.poll() is None:
            time.sleep(1)
            why = "stopped" if STOP["why"] else "deadline" if deadline and time.time() > deadline else \
                124 if time.time() - started > timeout else None
            if why:
                subprocess.run(["docker", "kill", name], capture_output=True)
                p.wait()
                return why
            if tick and time.time() - last >= TICK:
                last = time.time()
                tick()
        return p.returncode


def write_settings(run):
    SETTINGS.mkdir(exist_ok=True)
    f = SETTINGS / f"{run['name']}.yml"
    # use_temperature: false -> no temperature is sent, so the model's own recommended sampling applies
    f.write_text(f"- name: openai/{run['model']}\n  edit_format: {EDIT_FORMAT}\n  use_temperature: false\n")
    return f"/aider/tmp.model-settings/{f.name}"


def benchmark_cmd(run, dirname, exercises, extra=""):
    effort = f"--reasoning-effort {effort_of(run)} " if effort_of(run) else ""
    return (f"./benchmark/benchmark.py {dirname} --model openai/{run['model']} --edit-format {EDIT_FORMAT} "
            f"--threads 1 --tries {TRIES} --exercises-dir {exercises} --read-model-settings {write_settings(run)} "
            f"{effort}{extra}")


def partial_exercises(dirname, subset=DEFAULT_SUBSET):
    """Exercises that were started but have no result: cut off. (A run folder holds copies of every exercise from the
    start; only one Aider has touched has a chat history file.)"""
    base = BENCH / dirname
    if not base.exists():
        return []
    done = set(results_of(dirname))
    return [e for e in exercise_names(subset) if (base / e / ".aider.chat.history.md").exists() and e not in done]


def restore_partial(dirname, subset=DEFAULT_SUBSET):
    """Put cut-off exercises back to their pristine files (Docker wrote them as root, so Docker restores them)."""
    todo = partial_exercises(dirname, subset)
    if todo:
        subprocess.run(["docker", "run", "--rm", "-v", f"{BENCH}:/benchmarks", "aider-benchmark", "bash", "-lc",
                        'for p in "$@"; do rm -rf "/benchmarks/' + dirname + '/$p"; cp -r "/benchmarks/' + subset + '/$p" '
                        '"/benchmarks/' + dirname + '/$p"; done', "_", *todo], capture_output=True)
        log(f"restored {len(todo)} cut-off exercise(s) to their original files")
    return len(todo)


def container_reaches_ollama():
    r = subprocess.run(docker_cmd("curl -s -m 10 -o /dev/null -w '%{http_code}' http://127.0.0.1:11434/api/tags", "aiderbench-net"),
                       capture_output=True, text=True)
    return r.stdout.strip() == "200"


def smoke(run):
    """One easy exercise with this run's model, end to end. A broken model or setup fails in a minute, not after hours."""
    name = f"{STAMP}--smoke-{int(time.time())}"      # new folder each time: a cached result would fake a pass
    rc = docker_run(benchmark_cmd(run, name, "polyglot-benchmark", "--keywords python/exercises/practice/proverb"),
                    "aiderbench-smoke", 1800, LOGS / "smoke.log")
    files = list((BENCH / name).glob("*/exercises/practice/*/.aider.results.json"))
    if rc != 0 or not files:
        return f"smoke test failed (exit {rc}, {len(files)} results); see {LOGS / 'smoke.log'}"
    r = json.loads(files[0].read_text())
    if not r.get("completion_tokens"):
        return f"smoke test: the model produced nothing: {r}"
    log(f"smoke ok for {run['model']}: outcomes={r.get('tests_outcomes')} completion_tokens={r.get('completion_tokens')}")
    return None


# ----------------------------------------------------------------------------- reporting
HEAD = ["run", "model", "thinking", "done", "pass 1st try %", "pass in 2 tries %", "s/exercise", "tokens/exercise", "test timeouts", "state"]


def row(run, status):
    s = summarize(dirname_of(run))
    total = len(exercise_names(subset_of(run)))
    state = status.get(run["name"], {}).get("state", "not started")
    if not s["done"]:
        return [run["name"], run["model"], (effort_of(run) or "-"), f"0/{total}", "-", "-", "-", "-", "-", state]
    return [run["name"], run["model"], (effort_of(run) or "-"), f"{s['done']}/{total}", f"{s['p1']:.0f}", f"{s['p2']:.0f}",
            f"{s['secs']:.0f}", f"{s['tokens']:.0f}", str(s["timeouts"]), state]


def table(runs, status, markdown=True):
    rows = [HEAD] + [row(r, status) for r in runs]
    if markdown:
        return "\n".join(["| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)] + ["| " + " | ".join(r) + " |" for r in rows[1:]])
    widths = [max(len(str(r[i])) for r in rows) for i in range(len(HEAD))]
    return "\n".join("  ".join(str(c).ljust(w) for c, w in zip(r, widths)) for r in rows)


def export_results(runs):
    """Copy every finished exercise's result into the repo (one compact file per run), so the numbers outlive ~/bench."""
    for r in runs:
        rs = results_of(dirname_of(r))
        if rs:
            slim = {e: {k: v for k, v in x.items() if k not in ("chat_hashes", "testdir")} for e, x in sorted(rs.items())}
            (OUT / f"{r['name']}.results.json").write_text(json.dumps(slim, indent=1))


def write_report(runs, status):
    OUT.mkdir(exist_ok=True)
    export_results(runs)
    note = ("\nPass rates are over the exercises finished so far. 77 exercises give about +-10 points of error on one rate; "
            "use `compare` for a paired view.\n")
    (OUT / "report.md").write_text(table(runs, status) + "\n" + note)


def cmd_status(args):
    runs, status = select(load_matrix(), args.only, args.round), status_file()
    pid = lock_holder()
    print(f"orchestrator: {'RUNNING, pid ' + str(pid) if pid else 'not running'}   screen subset: {len(exercise_names())} exercises   "
          f"{time.strftime('%F %T')}\n")
    print(table(runs, status, markdown=False))
    if status.get("_error"):
        print("\nlast problem:", "; ".join(status["_error"]))


def cmd_report(args):
    write_report(load_matrix(), status_file())
    print((OUT / "report.md").read_text())


def cmd_compare(args):
    a, b = (results_of(f"{STAMP}--{n}") for n in (args.a, args.b))
    common = sorted(set(a) & set(b))
    if not common:
        sys.exit("no exercises finished in both runs yet")
    ok = lambda r: any(r["tests_outcomes"][:TRIES])
    both = [e for e in common if ok(a[e]) and ok(b[e])]
    only_a = [e for e in common if ok(a[e]) and not ok(b[e])]
    only_b = [e for e in common if ok(b[e]) and not ok(a[e])]
    neither = [e for e in common if not ok(a[e]) and not ok(b[e])]
    n = len(only_a) + len(only_b)
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(min(len(only_a), len(only_b)) + 1)) / 2 ** n) if n else 1.0
    print(f"{len(common)} exercises finished in both (solved within {TRIES} tries)\n")
    print(f"  both solved   {len(both):3}\n  only {args.a:14} {len(only_a):3}\n  only {args.b:14} {len(only_b):3}\n  neither       {len(neither):3}")
    print(f"\n  {args.a}: {100 * (len(both) + len(only_a)) / len(common):.0f}%   {args.b}: {100 * (len(both) + len(only_b)) / len(common):.0f}%")
    print(f"  exact sign test on the {n} exercises where they differ: p = {p:.3f}"
          f"  ({'a gap this size is unlikely by chance' if p < 0.05 else 'cannot tell them apart yet'})")
    for title, es in ((f"only {args.a}", only_a), (f"only {args.b}", only_b)):
        if es:
            print(f"\n{title}: " + ", ".join(es))


def cmd_retry_timeouts(args):
    """An exercise whose tests hit Aider's test timeout measured the build, not the model. Save its result, restore the
    exercise to its original files, and the next start redoes it. Each exercise is retried at most --max times."""
    for run in select(load_matrix(), args.only, args.round):
        d, sub = dirname_of(run), subset_of(run)
        counts_f = OUT / f"{run['name']}.retried.json"
        counts = json.loads(counts_f.read_text()) if counts_f.exists() else {}
        bad = [e for e, r in sorted(results_of(d).items()) if r.get("test_timeouts") and counts.get(e, 0) < args.max]
        if not bad:
            print(f"{run['name']}: no timed-out exercises to redo")
            continue
        with open(OUT / f"{run['name']}.timeouts.jsonl", "a") as f:        # keep what the timed-out try looked like
            for e in bad:
                f.write(json.dumps({"exercise": e, "attempt": counts.get(e, 0) + 1,
                                    "result": {k: v for k, v in results_of(d)[e].items() if k not in ("chat_hashes", "testdir")}}) + "\n")
        script = 'for p in "$@"; do rm -rf "/benchmarks/' + d + '/$p"; cp -r "/benchmarks/' + sub + '/$p" "/benchmarks/' + d + '/$p"; done'
        r = subprocess.run(["docker", "run", "--rm", "-v", f"{BENCH}:/benchmarks", "aider-benchmark", "bash", "-lc", script, "_", *bad],
                           capture_output=True, text=True)
        if r.returncode:
            print(f"{run['name']}: restore failed: {r.stderr[-200:]}")
            continue
        for e in bad:
            counts[e] = counts.get(e, 0) + 1
        counts_f.write_text(json.dumps(counts, indent=1))
        print(f"{run['name']}: {len(bad)} timed-out exercise(s) reset to be redone: {', '.join(bad)}")


def prepare_seeded(run):
    """Build a full-set run's folder by hand: every exercise pristine, then the exercises already finished in the run it
    extends copied over, so they are not redone. Only valid when both runs use the same model and settings."""
    d, src, sub = dirname_of(run), f"{STAMP}--{run['seed_from']}", subset_of(run)
    done = sorted(results_of(src))
    if not done:
        log(f"{run['name']}: nothing finished in {run['seed_from']} to seed from")
        return
    script = (f'set -e; cd /benchmarks; mkdir -p "{d}"; for l in {sub}/*/; do l=$(basename $l); mkdir -p "{d}/$l/exercises"; '
              f'cp -r "{sub}/$l/exercises/practice" "{d}/$l/exercises/"; done; '
              f'for p in "$@"; do rm -rf "{d}/$p"; cp -r "{src}/$p" "{d}/$p"; done')
    r = subprocess.run(["docker", "run", "--rm", "-v", f"{BENCH}:/benchmarks", "aider-benchmark", "bash", "-lc", script, "_", *done],
                       capture_output=True, text=True)
    log(f"{run['name']}: seeded with {len(done)} exercise(s) from {run['seed_from']}" + (f" (failed: {r.stderr[-200:]})" if r.returncode else ""))


def cmd_promote(args):
    """Stage B and C: put the best screened runs on all 225 exercises (seeded from what they already did) and repeat them."""
    if not (BENCH / "polyglot-full").is_dir():
        sys.exit("polyglot-full is missing: python3 make_subset.py --every 1 --dest polyglot-full")
    screened = [r for r in load_matrix() if subset_of(r) == DEFAULT_SUBSET]
    n = len(exercise_names())
    ranked = sorted(((summarize(dirname_of(r)), r) for r in screened if (BENCH / dirname_of(r)).exists()),
                    key=lambda x: (x[0].get("p2", 0), x[0].get("p1", 0)), reverse=True)
    ranked = [(s, r) for s, r in ranked if s["done"] >= n]
    picks = [r for r in screened if r["name"] in args.names] if args.names else [r for _, r in ranked[:args.top]]
    if not picks:
        sys.exit("no finished screen runs to promote yet")
    f = HERE / "matrix.finalists.toml"
    text = f.read_text() if f.exists() else "# Written by `orchestrate.py promote`: finalists on all 225 exercises, and their repeats.\n"
    have = {r["name"] for r in (tomllib.loads(text)["run"] if "[[run]]" in text else [])}
    def entry(name, base, rnd, seed):
        eff = f'effort = "{effort_of(base)}"\n' if effort_of(base) else ""
        sd = f'seed_from = "{base["name"]}"\n' if seed else ""
        return (f'\n[[run]]\nname = "{name}"\nmodel = "{base["model"]}"\n{eff}subset = "polyglot-full"\n{sd}round = "{rnd}"\n')
    added = []
    for r in picks:
        for name, rnd, seed in [(f"{r['name']}-full", "B", True)] + [(f"{r['name']}-full-r{k}", "C", False) for k in range(2, args.repeats + 2)]:
            if name not in have:
                text += entry(name, r, rnd, seed)
                added.append(name)
    f.write_text(text)
    print("promoted: " + ", ".join(r["name"] for r in picks) + "\nadded: " + (", ".join(added) or "(nothing new)"))


# ----------------------------------------------------------------------------- start / stop / run
def plan(runs):
    lines, problems = [], []
    if not (BENCH / DEFAULT_SUBSET).is_dir() or not exercise_names():
        problems.append("polyglot-subset is missing or empty: run make_subset.py")
    if subprocess.run(["docker", "image", "inspect", "aider-benchmark"], capture_output=True).returncode:
        problems.append("Docker image aider-benchmark is missing: AIDER_SRC/benchmark/docker_build.sh")
    free = shutil.disk_usage(Path.home()).free / 1e9
    if free < MIN_FREE_GB:
        problems.append(f"only {free:.0f} GB free, need {MIN_FREE_GB}")
    try:
        have = installed()
    except Exception as e:
        have = set()
        problems.append(f"Ollama is not reachable: {e}")
    for r in runs:
        r["available"] = r["model"] in have
        d, sub = dirname_of(r), subset_of(r)
        total = len(exercise_names(sub)) if (BENCH / sub).is_dir() else 0
        done = len(results_of(d)) if (BENCH / d).exists() else 0
        cfg = OUT / f"{r['name']}.config.json"
        r["stale"] = bool(cfg.exists() and total and json.loads(cfg.read_text()) != run_config(r))
        cut = len(partial_exercises(d, sub))
        note = "MODEL NOT INSTALLED, will skip" if not r["available"] else \
            f"SUBSET {sub} MISSING: make_subset.py --every 1 --dest {sub}" if not total else \
            "SETTINGS CHANGED since it started: rename the run" if r["stale"] else \
            "complete" if total and done >= total else f"{total - done} left" + (f", {cut} cut-off to redo" if cut else "")
        lines.append(f"  {r['name']:16} {r['model']:30} effort={(effort_of(r) or '-'):6} round={r.get('round', '1'):3} {done:3}/{total}  {note}")
    return lines, problems


def cmd_check(args):
    lines, problems = plan(select(load_matrix(), args.only, args.round))
    print("\n".join(lines))
    if problems:
        print("\nPROBLEMS: " + "; ".join(problems))
        sys.exit(2)
    print("\nlooks ok")


def cmd_start(args):
    if lock_holder():
        sys.exit(f"already running (pid {lock_holder()}); `status` to look, `stop` to stop")
    LOGS.mkdir(exist_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()), "run"] + sys.argv[2:]
    p = subprocess.Popen(cmd, stdout=open(LOGS / "orchestrate.log", "a"), stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    time.sleep(3)
    if p.poll() is not None:
        sys.exit(f"it exited at once (code {p.returncode}); see {LOGS / 'orchestrate.log'}")
    print(f"started, pid {p.pid}. Watch: `{Path(sys.argv[0]).name} status`  or  tail -f {LOGS / 'orchestrate.log'}")


def cmd_stop(args):
    pid = lock_holder()
    if not pid:
        print("not running")
        return
    os.kill(pid, signal.SIGTERM)
    for _ in range(90):
        time.sleep(1)
        if not lock_holder():
            print("stopped")
            return
    sys.exit(f"pid {pid} did not stop within 90 s")


def cmd_run(args):
    OUT.mkdir(exist_ok=True)
    LOGS.mkdir(exist_ok=True)
    lockfile = open(OUT / "orchestrate.lock", "a+")
    try:
        fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("another orchestrator is already running")
    lockfile.seek(0)
    lockfile.truncate()
    lockfile.write(str(os.getpid()))
    lockfile.flush()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: STOP.update(why="stopped"))

    runs = select(load_matrix(), args.only, args.round)
    lines, problems = plan(runs)
    log(f"{len(runs)} run(s) selected" + (f", for at most {args.hours} h" if args.hours else ""))
    print("\n".join(lines), flush=True)
    status = status_file()
    if problems:
        log("PREFLIGHT FAILED: " + "; ".join(problems))
        save_status({**status, "_error": problems})
        sys.exit(2)
    if not container_reaches_ollama():
        error = "a Docker container cannot reach Ollama at 127.0.0.1:11434"
        log(error)
        save_status({**status, "_error": [error]})
        sys.exit(3)
    status.pop("_error", None)
    deadline = time.time() + args.hours * 3600 if args.hours else None

    for run in runs:
        name, d = run["name"], dirname_of(run)
        total = len(exercise_names(subset_of(run))) if (BENCH / subset_of(run)).is_dir() else 0
        if not total:
            status[name] = {"state": f"skipped: subset {subset_of(run)} is missing"}
            log(f"{name}: skipped, subset {subset_of(run)} is missing")
            continue
        if STOP["why"] or (deadline and time.time() > deadline):
            break
        try:
            run["available"] = run["model"] in installed()      # looked up again now: a model may have been imported since the start
        except Exception:
            pass
        if not run["available"]:
            status[name] = {"state": "skipped: model not installed (a later start will pick it up)"}
            log(f"{name}: skipped, {run['model']} is not installed")
            continue
        if run["stale"]:
            status[name] = {"state": "refused: settings changed since it started, rename the run"}
            log(f"{name}: refused, its recorded settings differ from matrix.toml / the subset")
            continue
        if (BENCH / d).exists() and len(results_of(d)) >= total:
            status[name] = {"state": "done", "finished": total}
            continue
        (OUT / f"{name}.config.json").write_text(json.dumps(run_config(run), indent=1))
        if run.get("seed_from") and not (BENCH / d).exists():
            prepare_seeded(run)
        if not (BENCH / d).exists() and status.get(name, {}).get("smoke") != "ok":
            free_gpu()
            if error := smoke(run):
                log(f"{name}: {error}")
                status[name] = {"state": f"failed: {error}"}
                save_status(status)
                continue
            status.setdefault(name, {})["smoke"] = "ok"
        session_start, session_done0 = time.time(), len(results_of(d)) if (BENCH / d).exists() else 0
        for attempt in (1, 2):
            if shutil.disk_usage(Path.home()).free / 1e9 < MIN_FREE_GB:
                status[name] = {"state": "stopped: disk almost full"}
                save_status(status)
                log("disk almost full, stopping")
                sys.exit(4)
            restore_partial(d, subset_of(run))
            try:
                free_gpu()
            except RuntimeError as e:
                log(f"{name}: {e}")
                time.sleep(120)
                continue

            def tick():
                s = summarize(d)
                made = s["done"] - session_done0
                eta = f", about {(total - s['done']) * (time.time() - session_start) / made / 60:.0f} min left" if made > 0 else ""
                log(f"{name}: {s['done']}/{total}" + (f"  pass1 {s['p1']:.0f}%  pass2 {s['p2']:.0f}%  {s['secs']:.0f}s/exercise" if s["done"] else "") + eta)
                status[name] = {**status.get(name, {}), "state": f"running (attempt {attempt})", "finished": s["done"], "total": total,
                                "updated": time.strftime("%F %T")}
                save_status(status)
                write_report(runs, status)

            log(f"{name}: start, attempt {attempt}")
            rc = docker_run(benchmark_cmd(run, d, subset_of(run)), f"aiderbench-{name}", RUN_TIMEOUT, LOGS / f"{name}.log", tick, deadline)
            n = len(results_of(d)) if (BENCH / d).exists() else 0
            log(f"{name}: container ended ({rc}), {n}/{total} exercises finished")
            if rc in ("stopped", "deadline") or n >= total:
                break
            time.sleep(60)
        n = len(results_of(d)) if (BENCH / d).exists() else 0
        state = "done" if n >= total else "paused (stopped by hand)" if STOP["why"] else \
            "paused (time limit)" if deadline and time.time() > deadline else "incomplete: failed twice"
        status[name] = {**status.get(name, {}), "state": state, "finished": n, "total": total, "updated": time.strftime("%F %T")}
        if n:
            s = summarize(d)
            log(f"{name}: {state}: {n}/{total}, pass1 {s['p1']:.0f}%, pass2 {s['p2']:.0f}%")
        save_status(status)
        write_report(runs, status)

    unload_all()
    save_status(status)
    write_report(runs, status)
    log("stopped by hand" if STOP["why"] else "time limit reached" if deadline and time.time() > deadline else "finished all selected runs")
    print(table(runs, status, markdown=False), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("status", cmd_status), ("check", cmd_check), ("start", cmd_start), ("run", cmd_run),
                     ("stop", cmd_stop), ("report", cmd_report), ("compare", cmd_compare), ("promote", cmd_promote), ("retry-timeouts", cmd_retry_timeouts)):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        if name == "compare":
            p.add_argument("a")
            p.add_argument("b")
        if name in ("status", "check", "start", "run"):
            p.add_argument("--only", help="comma list of run names")
            p.add_argument("--round", help="only runs with this round in matrix.toml")
        if name == "retry-timeouts":
            p.add_argument("--only")
            p.add_argument("--round")
            p.add_argument("--max", type=int, default=1, help="redo an exercise at most this many times")
        if name == "promote":
            p.add_argument("names", nargs="*", help="runs to promote; default: the best --top by pass-in-2-tries")
            p.add_argument("--top", type=int, default=2)
            p.add_argument("--repeats", type=int, default=1, help="extra full repeats of each (stage C)")
        if name in ("start", "run"):
            p.add_argument("--hours", type=float, help="stop by itself after this many hours")
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
