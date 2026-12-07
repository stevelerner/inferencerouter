#!/usr/bin/env python3
"""How good is each model at its best? Quality, not delegation: top thinking levels, model's own sampling, no tight caps.

    quality.py check               # which cells would run (no model)
    quality.py run [--reps 3] [--sizes large,small]    # resumes; one full repetition at a time, so a partial run is balanced
    quality.py report

Differences from matched.py (delegation):
- thinking: each model at its highest distinct levels. On this Ollama, medium == high and xhigh == max (same output on a
  fixed seed), so only high and xhigh are run; qwen3.8 has just medium.
- sampling: the model's own settings (IMPLEMENT_TEMPERATURE=default) instead of temperature 0.2.
- output cap 100,000 tokens and 90 minutes per run, so long thinking is not scored as a failure.
- repeats, because one run of 13 tasks cannot rank a one-task gap.
Runs implement.py with the complete test visible. The checks run model-written code UNSANDBOXED.
"""
import os
os.environ.setdefault("EVAL_RUN_TIMEOUT", "5400")          # must be set before run.py is imported

import argparse, json, statistics, sys, tempfile
from pathlib import Path

import matched, run

OUT = matched.HERE / "results-quality"
RESULTS = OUT / "results.jsonl"
# (model key, thinking level)
CELLS = [("qwen38", "medium"), ("qwen4", "high"), ("qwen4", "xhigh"), ("qwen4u", "high"), ("qwen4u", "xhigh")]


def cmd_check(args):
    sizes = args.sizes.split(",")
    for size in sizes:
        print(f"{size}: {len(CELLS)} cells x {len(matched.TASKS)} tasks x {args.reps} reps = "
              f"{len(CELLS) * len(matched.TASKS) * args.reps} runs")
    for key, level in CELLS:
        print(f"  {key:7} {level:7} {matched.MODELS[key]}")


def cmd_run(args):
    OUT.mkdir(exist_ok=True)
    os.environ.update(LOCAL_BASE=matched.BASE, IMPLEMENT_NUM_CTX="196608", IMPLEMENT_NUM_PREDICT="100000",
                      IMPLEMENT_TEMPERATURE="default")
    done = {(r["task"], r["model_key"], r["input"], r["level"], r["rep"]) for r in matched.rows(RESULTS)}
    for rep in range(1, args.reps + 1):
        for size in args.sizes.split(","):
            for key in matched.MODELS:                       # all of one model's cells together: fewer reloads
                todo = [(t, level) for level in dict.fromkeys(l for k, l in CELLS if k == key)
                        for t in matched.TASKS if (t, key, size, level, rep) not in done]
                if not todo:
                    continue
                matched.switch_to_free_gpu()
                os.environ["LOCAL_MODEL"] = matched.MODELS[key]
                for tid, level in todo:
                    arm = f"q-{key}-{size}-{level}-r{rep}"
                    run.ARMS[arm] = {"think": level, "full": True}
                    with tempfile.TemporaryDirectory() as tmp:
                        result = run.attempt_once(matched.prepare(tid, size, tmp), arm, f"{tid}-{arm}")
                    logf = Path(result["work"]) / "log.jsonl"
                    log = [json.loads(l) for l in logf.read_text().splitlines()] if logf.exists() else [{}]
                    row = {"task": tid, "model_key": key, "input": size, "level": level, "rep": rep,
                           "prompt_tokens": log[-1].get("prompt_tokens"),
                           "output_tokens": log[-1].get("completion_tokens"), **result}
                    with RESULTS.open("a") as f:
                        f.write(json.dumps(row) + "\n")
                    print(f"r{rep} {tid} {key}-{size}-{level}: score={row['score']} {row['seconds']}s "
                          f"out={row['output_tokens']} rounds={row['rounds']} timeout={row['timeout']}", flush=True)
    matched.switch_to_free_gpu()
    cmd_report(args)


def cmd_report(args):
    data = matched.rows(RESULTS)
    print("| input | model | thinking | runs | solid | false pass | fail | median s | median out tok | timeouts |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for size in ("small", "large"):
        for key, level in CELLS:
            rs = [r for r in data if (r["input"], r["model_key"], r["level"]) == (size, key, level)]
            if not rs:
                continue
            n = [sum(r["score"] == s for r in rs) for s in (2, 1, 0)]
            out = [r["output_tokens"] for r in rs if r.get("output_tokens")]
            print(f"| {size} | {key} | {level} | {len(rs)} | {n[0]} ({100 * n[0] // len(rs)}%) | {n[1]} | {n[2]} "
                  f"| {statistics.median(r['seconds'] for r in rs):g} | {statistics.median(out) if out else '-':g} "
                  f"| {sum(bool(r['timeout']) for r in rs)} |")
    print("\nSolid runs per task (rows: task; columns: model-level):")
    cols = [f"{k}-{l}" for k, l in CELLS]
    for size in ("small", "large"):
        if not any(r["input"] == size for r in data):
            continue
        print(f"\n{size}\n| task | " + " | ".join(cols) + " |\n|---|" + "---|" * len(cols))
        for tid in matched.TASKS:
            cells = []
            for k, l in CELLS:
                rs = [r for r in data if (r["task"], r["input"], r["model_key"], r["level"]) == (tid, size, k, l)]
                cells.append(f"{sum(r['score'] == 2 for r in rs)}/{len(rs)}" if rs else "-")
            print(f"| {tid} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "run", "report"])
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--sizes", default="large")
    a = ap.parse_args()
    {"check": cmd_check, "run": cmd_run, "report": cmd_report}[a.cmd](a)
