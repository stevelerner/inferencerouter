#!/usr/bin/env python3
"""Fixed, balanced subset of the Aider polyglot exercises: make_subset.py [--every 3]

benchmark.py shuffles the exercises with an unseeded random.shuffle, so --num-tests would give every model a different
subset. This copies every Nth exercise of each language (sorted by name) into tmp.benchmarks/polyglot-subset instead,
and every model then runs exactly the same exercises.
    make_subset.py                                   # the 77-exercise screen (polyglot-subset)
    make_subset.py --every 1 --dest polyglot-full    # all 225, for stage B
"""
import argparse, os, shutil
from pathlib import Path

AIDER = Path(os.environ.get("AIDER_SRC", Path.home() / "bench/aider-src"))
SRC = AIDER / "tmp.benchmarks/polyglot-benchmark"

ap = argparse.ArgumentParser()
ap.add_argument("--every", type=int, default=3, help="every Nth exercise of each language; 1 = all 225")
ap.add_argument("--dest", default="polyglot-subset", help="folder name under tmp.benchmarks (polyglot-full for all)")
ap.add_argument("--force", action="store_true", help="replace an existing folder (never while a run uses it)")
args = ap.parse_args()
every, DST = args.every, AIDER / "tmp.benchmarks" / args.dest
if DST.exists():
    if not args.force:
        raise SystemExit(f"{DST} exists; runs may be using it. Use --force to replace it.")
    shutil.rmtree(DST)
total = 0
for lang in sorted(p for p in SRC.iterdir() if (p / "exercises/practice").is_dir()):
    exercises = sorted(d for d in (lang / "exercises/practice").iterdir() if d.is_dir())
    chosen = exercises[::every]
    for d in chosen:
        shutil.copytree(d, DST / lang.name / "exercises/practice" / d.name)
    print(f"{lang.name:12} {len(chosen):3} of {len(exercises)}")
    total += len(chosen)
print(f"total {total} -> {DST}")
