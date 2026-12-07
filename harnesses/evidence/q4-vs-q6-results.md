# Benchmark results: q6-plain vs q6+MTP vs q4+MTP

> Archived measurement. The scripts, raw runs and baseline it cites (`bench/`, `runs/`, `baseline.md`, etc.) were removed from this repo; last present at commit `13c4178`. "Current" and "previous default" in the tables are as of the run; Q4+MTP is the default again.

Raw evidence per generation in `runs/`. Columns: tests passed, compile warnings, judge score (correctness/idiomatic/error_handling/efficiency, 1-5 each), thinking/output chars, tok/s, wall-clock.


## c -- bsearch_fix

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 3/3 | 0 | 2/2/1/4 | 1272/644 | 142.9 | 4.23s |
| q6-plain | 3/3 | 0 | 3/3/2/4 | 0/810 | 12.0 | 107.83s |
| q4+MTP (previous default) | 3/3 | 0 | 2/3/1/3 | 0/644 | 151.7 | 3.65s |

## c -- csv_revenue

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 1/1 | 0 | 2/3/1/4 | 1771/426 | 130.6 | 4.84s |
| q6-plain | 1/1 | 0 | 3/3/3/4 | 0/1466 | 11.2 | 775.04s |
| q4+MTP (previous default) | 1/1 | 0 | 3/3/2/4 | 0/678 | 153.5 | 5.05s |

## c -- lru

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 1/1 | 0 | 4/3/2/4 | 7490/3349 | 141.0 | 26.09s |
| q6-plain | ERROR: timed out at 1800s (q6-plain/Ollama is ~9-11 tok/s here); no |  |  |  |  |  |  |  |
| q4+MTP (previous default) | 1/1 | 0 | 3/4/2/4 | 0/3485 | 168.3 | 19.05s |

## java -- bsearch_fix

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 3/3 | 0 | 3/2/1/4 | 825/769 | 153.6 | 3.01s |
| q6-plain | 3/3 | 0 | 4/3/2/4 | 0/1202 | 11.9 | 288.21s |
| q4+MTP (previous default) | 3/3 | 0 | 3/2/1/3 | 0/769 | 159.3 | 2.99s |

## java -- csv_revenue

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 1/1 | 0 | 2/3/1/4 | 1921/758 | 137.2 | 4.7s |
| q6-plain | 1/1 | 0 | 3/3/2/4 | 0/1361 | 12.0 | 258.66s |
| q4+MTP (previous default) | 1/1 | 0 | 3/3/2/4 | 0/707 | 161.6 | 3.61s |

## java -- lru

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 1/1 | 0 | 4/3/1/5 | 9328/2168 | 149.9 | 21.86s |
| q6-plain | ERROR: timed out (300s, pre-fix); rerun killed before completing, o |  |  |  |  |  |  |  |
| q4+MTP (previous default) | 1/1 | 0 | 3/3/2/4 | 0/1245 | 151.6 | 8.51s |

## python -- bsearch_fix

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 3/3 | 0 | 3/3/1/4 | 643/406 | 127.4 | 2.57s |
| q6-plain | 3/3 | 0 | 2/3/1/4 | 0/406 | 12.0 | 89.04s |
| q4+MTP (previous default) | 3/3 | 0 | 2/3/1/4 | 0/406 | 151.3 | 2.4s |

## python -- csv_revenue

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 1/1 | 0 | 2/3/1/3 | 878/147 | 119.4 | 2.44s |
| q6-plain | 1/1 | 0 | 3/4/2/4 | 0/319, scope: __main__, def main( | 12.1 | 82.51s |
| q4+MTP (previous default) | 1/1 | 0 | 2/3/1/4 | 0/221, scope: __main__, def main( | 146.9 | 2.19s |

## python -- lru

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 1/1 | 0 | 4/4/2/4 | 4591/1050 | 92.5 | 15.94s |
| q6-plain | 1/1 | 0 | 4/4/2/5 | 0/1089 | 11.8 | 274.72s |
| q4+MTP (previous default) | 1/1 | 0 | 4/3/2/4 | 0/1094 | 101.5 | 12.45s |

## rust -- bsearch_fix

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 3/3 | 0 | 2/2/1/3 | 921/765 | 154.8 | 3.68s |
| q6-plain | 3/3 | 0 | 4/2/1/4 | 0/831 | 12.0 | 117.65s |
| q4+MTP (previous default) | 3/3 | 0 | 3/2/1/4 | 0/814 | 147.8 | 3.07s |

## rust -- csv_revenue

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 1/1 | 0 | 3/3/3/4 | 1571/687 | 139.7 | 4.56s |
| q6-plain | 1/1 | 0 | 3/4/3/4 | 0/589 | 12.0 | 71.16s |
| q4+MTP (previous default) | 1/1 | 0 | 3/3/3/4 | 0/637 | 160.4 | 3.82s |

## rust -- lru

| model | tests | warnings | judge (c/i/e/f) | think/out chars | tok/s | wall |
|---|---|---|---|---|---|---|
| q6+MTP (current default) | 0/1 | 0 | n/a (skipped -- does not compile) | 8143/2019 | 137.8 | 18.98s |
| q6-plain | 0/1 | 0 | n/a (skipped -- does not compile) | 0/3452 | 10.9 | 868.94s |
| q4+MTP (previous default) | 1/1 | 0 | 3/2/2/2 | 0/2148 | 167.3 | 15.03s |

## Verdict

**Decision rule from PLAN.md:** if q6+MTP isn't measurably better than q4mtp on
real code, the switch wasn't worth the added complexity (broker, non-Ollama
serving path). On this suite: **it isn't. q4+MTP should be the default, not
q6+MTP.**

- **Speed:** q4+MTP averaged ~152 tok/s across the 12 cells that completed
  clean vs. q6+MTP's ~136 tok/s -- q4+MTP is ~12% *faster*, not slower. MTP
  (speculative decoding) is what drives throughput on this hardware; the
  extra bits in Q6 don't buy speed and cost some.
- **Correctness (fixed tests):** q4+MTP passed all 20/20 fixed test cases.
  q6+MTP failed 1 (`rust/lru` didn't compile -- `.trim()` called on a
  `Result` instead of the unwrapped `String`). Small sample, but there's no
  case here where q6+MTP got something right that q4+MTP got wrong.
- **Judge rubric (correctness/idiomatic/error_handling/efficiency, 1-5):** no
  consistent gap either direction -- scores cluster 2-4 for both, differences
  are within ±1 point noise from a single judge call per generation.
  `error_handling` is the weak dimension across *all three* configs (mostly
  1-2): none of them add input validation unless asked, regardless of
  quantization.
- **q6-plain (Ollama, no MTP) is the real finding:** ~11.8 tok/s measured
  standalone, 10-13x slower than either MTP config, confirming this plan's
  opening suspicion ("plain Q6's standalone throughput is also unmeasured").
  2 of its 12 cells (`c/lru`, `java/lru`) timed out and were not
  re-attempted -- see caveats below.

**Bottom line:** Q6 was adopted on the strength of "should be higher
quality," never measured against q4mtp on real code until this run. Measured
now: it isn't higher quality on this suite, and it's slower. The one thing
q6+MTP has going for it that this suite doesn't capture is a real quality
edge on harder/longer tasks than these three -- worth being honest that a
3-task-per-language suite this small can't rule that out. But on what was
actually measured, q4+MTP wins on both axes this plan set out to compare.

## Addendum: harder-task rematch (q6+MTP vs q4+MTP only)

The 3-task suite above saturated (near-perfect pass rates for both), which
can't distinguish "no quality difference" from "task too easy to show one."
Ran a single denser task instead -- a stack-based mini-interpreter with 18
edge cases (arithmetic, control flow, 4 distinct error conditions) -- 3 reps
per model, budgeted and capped at ~5 min/model. See `hard_task.py`,
`run_hard.py`, `results_hard.json`.

| model | reps | avg wall | thinking | judge (c/i/e/f) |
|---|---|---|---|---|
| q6+MTP | 18/18, 18/18, 18/18 | ~21s | 7-12k chars | 3/3/4/2 |
| q4+MTP | 18/18, 18/18, 18/18 | ~18.5s | 0 (not surfaced) | 3/3/4/3 |

**Still no quality gap.** Both models passed all 18 edge cases on all 3
reps -- perfect correctness tie. Judge scores matched on 3/4 dimensions;
the one they didn't tie on (efficiency), q6+MTP scored *lower*, despite
visibly "thinking" 7-12k characters per generation to reach the same
answer q4+MTP reached with no visible reasoning at all. q4+MTP was still
~15% faster wall-clock. This doesn't rule out a real gap on tasks that push
closer to a 27B model's actual capability ceiling (much longer context,
harder multi-file reasoning) -- it does rule out a gap on anything in the
size/difficulty range testable in a few minutes.

### Caveats (read before trusting the numbers above)

- **Thinking-token accounting is backend-inconsistent, not model-inconsistent.**
  Only q6+MTP (the standalone llama.cpp path, run with
  `--reasoning-preserve`) ever returned non-empty `reasoning_content`. Both
  Ollama-fronted configs (q6-plain, q4+MTP) returned **zero** reasoning
  content on every single cell via the broker's `/v1/chat/completions`
  passthrough, despite `qwen3.8:27b-mtp-q4_K_M`'s own model card advertising
  a `thinking` capability. This means the "efficiency" metric (thinking vs.
  output token split, PLAN.md Phase 4) is not a fair three-way comparison as
  measured -- it reflects what each transport surfaces, not what each model
  actually thought. Would need Ollama's native `/api/chat` (which does
  expose it, the harness client was removed) run in parallel to fix,
  not attempted here.
- **q6-plain's 2 untested cells (`c/lru`, `java/lru`) were not re-attempted**
  after a second timeout, to stay inside a reasonable time budget --
  marked `error` in `results.json`/`runs/`, not silently dropped.
- **First call per model includes cold-start/model-load time** in
  wall-clock (`python/lru` for each model was the first cell run) -- the
  plan's batch-by-model ordering keeps this to 1 of 12 cells per model, but
  it's not stripped out of the tok/s numbers above.
- **`model_broker.py`'s default proxy timeout (300s) was too short** for
  q6-plain's real throughput and had to be widened to 1800s mid-run (see git
  history) -- deployed and still live on navigator; not itself a finding
  about the models, but explains why the original run had 4 unexplained
  empty-error rows before the fix.
