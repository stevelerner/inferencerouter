#!/usr/bin/env python3
"""Which model should Claude delegate coding to? Same tasks, files, tests and input size for both.

    matched.py check     # padded tasks are still sound (no model)
    matched.py run       # resumes
    matched.py report

Runs implement.py with the complete test visible. The checks run model-written code UNSANDBOXED.
"""
import argparse, json, os, random, shutil, statistics, subprocess, sys, sysconfig, tempfile, time, urllib.request
from pathlib import Path

import run

HERE = Path(__file__).resolve().parent
OUT = HERE / "results-matched"
RESULTS = OUT / "results.jsonl"
BASE = "http://127.0.0.1:11434"
MODELS = {"qwen38": "qwen3.8:27b-mtp-q4_K_M", "qwen4": "qwen4:35b-a3b-q4_K_M",
          "qwen4u": "qwen4-unsloth:ud-q4_K_M"}   # qwen4u: Unsloth UD-Q4_K_M, merged and imported by hand (2026-12-06)
TASKS = ("booking env-parse job-retries json-migrate money new-duration rate-limiter signup soft-delete "
         "sqlite-migrate sqlite-split suspend-member tenant-isolation").split()
LARGE = 60_000                                   # approximate tokens of added reference files
# (model, input, level). qwen3.8 treats "high" as "medium" (same output on a fixed seed), so it has no high cell.
# Small input at low is not rerun: the main benchmark already has it.
CELLS = ([(m, "small", "medium") for m in MODELS] + [("qwen4", "small", "high"), ("qwen4u", "small", "low")]
         + [(m, "large", level) for m in MODELS for level in ("low", "medium")] + [("qwen4", "large", "high")])
# qwen4u has no high cells (stock qwen4 high was not better) and, unlike the others, a small/low cell of its own.


def prepare(tid, size, tmp):
    """The task as is, or with the same reference files added to the repo and the Read list for every model."""
    task = run.load(tid)
    if size == "small":
        return task
    copy = Path(tmp) / tid
    shutil.copytree(task["dir"], copy)
    (copy / "repo/ref").mkdir()
    files = sorted(Path(sysconfig.get_paths()["stdlib"]).glob("*.py"))
    random.Random(tid).shuffle(files)
    room, added = int(LARGE * 3.8), []
    for f in files:
        text = f.read_text(errors="replace")
        if len(text) > room:
            continue
        shutil.copy(f, copy / "repo/ref" / f.name)
        added.append(f"ref/{f.name}")
        room -= len(text)
        if room < 4000:
            break
    return {**task, "dir": copy, "read": list(task["read"]) + added}


def get(path, body=None):
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(BASE + path, data, {"content-type": "application/json"}), timeout=60) as r:
        return json.load(r)


def gpu_apps():
    return subprocess.run(["nvidia-smi", "--query-compute-apps=name", "--format=csv,noheader"],
                          capture_output=True, text=True).stdout.strip()


def switch_to_free_gpu(wait=180):
    """Unload every Ollama model, then wait for the GPU to empty. Unloading (or a run that was just killed and is
    still generating) can take a while, so poll instead of checking once; give up only after `wait` seconds."""
    for m in get("/api/ps").get("models", []):
        get("/api/generate", {"model": m["name"], "keep_alive": 0})
    deadline = time.time() + wait
    time.sleep(5)
    while (apps := gpu_apps()) and time.time() < deadline:
        time.sleep(5)
    if apps:
        sys.exit(f"GPU still in use after {wait}s, stopping: {apps}")


def rows(path=RESULTS):
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def cmd_run():
    OUT.mkdir(exist_ok=True)
    os.environ.update(LOCAL_BASE=BASE, IMPLEMENT_NUM_CTX="196608", IMPLEMENT_NUM_PREDICT="32000")
    done = {(r["task"], r["model_key"], r["input"], r["level"]) for r in rows()}
    # Two halves, alternating models, so a partial run covers both. All of a model's cells run together: fewer reloads.
    for half in (TASKS[::2], TASKS[1::2]):
        for key, model in MODELS.items():
            todo = [(t, s, l) for t in half for m, s, l in CELLS if m == key and (t, key, s, l) not in done]
            if not todo:
                continue
            switch_to_free_gpu()
            os.environ["LOCAL_MODEL"] = model
            for tid, size, level in todo:
                arm = f"{key}-{size}-{level}"
                run.ARMS[arm] = {"think": level, "full": True}
                with tempfile.TemporaryDirectory() as tmp:
                    result = run.attempt_once(prepare(tid, size, tmp), arm, f"{tid}-{arm}")
                log = [json.loads(l) for l in (Path(result["work"]) / "log.jsonl").read_text().splitlines()] \
                    if (Path(result["work"]) / "log.jsonl").exists() else [{}]
                row = {"task": tid, "model_key": key, "input": size, "level": level,
                       "prompt_tokens": log[-1].get("prompt_tokens"), "output_tokens": log[-1].get("completion_tokens"), **result}
                with RESULTS.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"{tid} {arm}: score={row['score']} {row['seconds']}s in={row['prompt_tokens']} "
                      f"out={row['output_tokens']} rounds={row['rounds']}", flush=True)
    switch_to_free_gpu()
    cmd_report()


def cmd_report():
    data = rows()
    for key in MODELS:                      # small input at low, from the main benchmark (no output cap there)
        for r in rows(HERE / f"results-qwen4bench/oneshot-{key}.jsonl"):
            if r["arm"] == "think-full" and r["rep"] <= 4:
                data.append({**r, "model_key": key, "input": "small", "level": "low", "prompt_tokens": None})
    print("| input | model | thinking | runs | solved | false pass | fail | median s | median input tok, 1-round runs |")
    print("|---|---|---|---|---|---|---|---|---|")
    for size in ("small", "large"):
        for key in MODELS:
            for level in ("low", "medium", "high"):
                rs = [r for r in data if (r["model_key"], r["input"], r["level"]) == (key, size, level)]
                if not rs:
                    continue
                n = [sum(r["score"] == s for r in rs) for s in (2, 1, 0)]
                tok = [r["prompt_tokens"] for r in rs if r.get("prompt_tokens") and r["rounds"] == 1]
                print(f"| {size} | {key} | {level} | {len(rs)} | {n[0]} ({100 * n[0] // len(rs)}%) | {n[1]} | {n[2]} "
                      f"| {statistics.median(r['seconds'] for r in rs):g} | {f'{statistics.median(tok):g}' if tok else '-'} |")


def cmd_check():
    bad = []
    for tid in TASKS:
        with tempfile.TemporaryDirectory() as tmp:
            task = prepare(tid, "large", tmp)
            repo = Path(tmp) / "work"
            run.make_repo(task, repo, full=True)
            base = run.grade(task, repo)
            shutil.copytree(task["dir"] / "gold", repo, dirs_exist_ok=True)
            gold = run.grade(task, repo)
            chars = sum(len((repo / p).read_text()) for p in task["read"] if (repo / p).is_file())
            print(f"{tid}: base={base} gold={gold} read files={len(task['read'])} chars={chars}")
            if (base, gold) != (0, 2) or chars // 3 > 87_000:
                bad.append(tid)
    print(f"cells: {len(CELLS)}, runs: {len(CELLS) * len(TASKS)}")
    sys.exit(f"BAD: {bad}" if bad else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "run", "report"])
    {"check": cmd_check, "run": cmd_run, "report": cmd_report}[ap.parse_args().cmd]()
