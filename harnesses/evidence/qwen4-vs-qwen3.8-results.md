# Benchmark results: qwen4 35B-A3B vs qwen3.8 27B (2026-12-05)

## Summary

**Question (2026-12-05):** can `qwen4` run on `navigator`, and should Claude delegate coding to it instead of
`qwen3.8`?

**Decision: stay on `qwen3.8:27b-mtp-q4_K_M`, all in VRAM.** Nothing in the model setup changed.

| | |
|---|---|
| Does qwen4 run? | Yes, at the full 196608 context, after upgrading Ollama |
| Better at delegated coding? | No. Behind at `low`; not separable from qwen3.8 at `medium` and above |
| Faster? | Yes, most on long input: ~145K tokens read about 3 times faster |
| What helped most? | A visible test covering every requirement: far fewer false passes with either model |

Contents: [same input](#same-task-same-input-size-the-delegation-question) ·
[main benchmark](#main-benchmark-4-complete-rounds) · [other tests](#where-qwen4-might-do-better) ·
[speed](#speed-and-placement) · [limits](#limits) · [state of the box](#state-of-the-box) ·
[open items](#open-items) · [rerun](#rerun)

Measured on `navigator` (RTX 5090 32GB), Ollama 0.40.21, `num_ctx` 196608, ComfyUI stopped.
`qwen4` is `qwen4:35b-a3b-q4_K_M` (36 GB). Rows are in [`../../delegate/eval/`](../../delegate/eval/README.md).

Scores: **solid** passes the visible and held-out tests, **false pass** only the visible ones, **fail** neither.

## Same task, same input size (the delegation question)

`matched.py`: `implement.py`, 13 hard tasks, complete test visible, once per cell, output capped at 32,000 tokens.
"~60K" adds the same reference files to both models' input (about 57-58K prompt tokens).

| Input | Model | Thinking | Solid | False pass | Fail | Median s |
|---|---|---|---|---|---|---|
| small | qwen3.8 | `low` * | 46/52 (88%) | 1 | 5 | 16 |
| small | qwen3.8 | `medium` | 13/13 | 0 | 0 | 25 |
| small | qwen4 | `low` * | 35/52 (67%) | 7 | 10 | 9 |
| small | qwen4 | `medium` | 13/13 | 0 | 0 | 22 |
| small | qwen4 | `high` | 11/13 | 2 | 0 | 24 |
| ~60K | qwen3.8 | `low` | 12/13 | 0 | 1 | 51 |
| ~60K | qwen3.8 | `medium` | 12/13 | 0 | 1 | 59 |
| ~60K | qwen4 | `low` | 9/13 | 1 | 3 | 19 |
| ~60K | qwen4 | `medium` | 11/13 | 1 | 1 | 31 |
| ~60K | qwen4 | `high` | 12/13 | 1 | 0 | 42 |

\* From the earlier benchmark below: 4 repeats, no output cap.

- At `medium` and above the models are not separated; 13 single runs cannot rank a one-task gap.
- At `low`, qwen3.8 is clearly ahead on small input.
- Four of qwen4's five false passes here were `booking`. Both qwen3.8 fails were `job-retries` at ~60K.
- qwen3.8 has no `high` cell: on this Ollama, `high` produced the same output as `medium` (fixed seed).
- Nothing above ~60K was tested this way.

## Main benchmark (4 complete rounds)

`run_bench.sh`, stopped during round 5; partial rows are left out.

| Test | qwen3.8 solid | qwen4 solid |
|---|---|---|
| One shot, `low`, basic visible test | 37/52 | 25/52 |
| One shot, `low`, complete visible test | 46/52 | 35/52 |
| Tool loop (`agent.py`), `low` | 43/60 | 22/60 |
| One shot, own default (`medium` vs `high`), basic visible test | 34/52 | 35/52 |

- With the complete test, false passes were 1 (qwen3.8) and 7 (qwen4) of 52; with the basic test, 15 and 22.
- qwen3.8 at `medium` on the basic test (34/52) was no better than at `low` (37/52).
- One qwen4 run (`sqlite-migrate`, `low`, round 4) ran away: 194,647 completion tokens, 23 minutes, no usable reply.

## Where qwen4 might do better

`stress.py`, 5 runs per row, each model at its own default thinking.

| Test | qwen3.8 solved | qwen4 solved | qwen3.8 median s | qwen4 median s |
|---|---|---|---|---|
| Trace and spec questions, ~30K input | 10/10 | 10/10 | 26-28 | 13-17 |
| Trace and spec questions, ~100K | 10/10 | 9/10 | 63-65 | 22-32 |
| Trace and spec questions, ~170K | 10/10 | 10/10 | 104-111 | 40-49 |
| Four image tasks | 20/20 | 20/20 | 2-10 | 2-9 |
| Fix a small repo with tools | 1/5 | 5/5 | 11 | 10 |

The repo result is one new task template with a stand-in agent, and the failures were not inspected. The tool loop
in the main benchmark went the other way, so it carries little weight.

## Speed and placement

`bench_speed.py`, thinking off, varied Python source as input. qwen3.8 / qwen4:

| Prompt | Prefill tok/s | Decode tok/s | Total s |
|---|---|---|---|
| ~2k | 3190 / 5838 | 145 / 203 | 2.6 / 1.7 |
| ~15k | 3415 / 6971 | 133 / 187 | 6.5 / 3.6 |
| ~45k | 2958 / 6768 | 126 / 157 | 18.3 / 9.0 |
| ~145k | 2036 / 6156 | 75 / 101 | 76.2 / 26.7 |

VRAM after the run: 25.9 / 26.9 GB. qwen4 did not need the CPU/GPU split we expected: all layers sit on the GPU
and its 13.4 GB per-layer embedding table is memory-mapped in system RAM.

## Limits

These two quantised builds, this machine, our tasks. A later build or Ollama release could change the result.
Real agent work in Zed was not compared.

## State of the box

- Ollama was upgraded from 0.32.15 to 0.40.21. `override.conf` still applies.
- Roll back: `curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION=0.32.15 sh` (qwen4 will not run there).
  Do not touch the held NVIDIA or kernel packages.
- `qwen4:35b-a3b-q4_K_M` was still pulled at the time of writing. `ollama rm qwen4:35b-a3b-q4_K_M` frees 36 GB.
- It was not added to [`models.toml`](../models.toml) or Zed.

## Open items

- **`low` or `medium` for delegation:** unsettled, so `implement.py` stays at `low`. qwen3.8 `medium` was 13/13
  against 46/52 on small input, tied at ~60K, and slightly behind on the basic test (34/52 against 37/52). Settling
  it needs more repeats of both.
- **qwen3.8 rambling in Zed:** the Zed rules on `navigator` were re-synced from
  [`../zed/AGENTS.md.template`](../zed/AGENTS.md.template). Whether that is enough has not been measured.
- **Post-upgrade checks:** [SETUP.md §10](../../navigator-setup/SETUP.md#10-verification-after-a-rebuild) has not
  been run in full.
- **Not tested:** real agent work in Zed, and delegation inputs between ~60K and the 90K limit.
- **Claude cost savings:** not measured here; that needs the paid benchmark in `delegate/bench/`.
- One unit test fails on `navigator`: `test_case_variant_of_a_check_file_is_refused`. Probably Linux's
  case-sensitive filenames; not confirmed.

## Rerun

Worth it if a new qwen4 build or Ollama release appears, or waiting on very large inputs becomes a problem.
Run on `navigator` with ComfyUI stopped and the models otherwise idle. The tests run model-written code
**unsandboxed**.

```sh
python3 navigator-setup/bench_speed.py <model> 196608   # speed, a few minutes
cd delegate/eval
python3 matched.py check && python3 matched.py run      # same input comparison, about 95 minutes
python3 stress.py check && python3 stress.py run        # long input, images, repo fix
../../navigator-setup/run_bench.sh                      # main benchmark, several hours
```

All of them resume from their results folder (`results-matched/`, `results-stress/`, `results-qwen4bench/`); move
the folder aside for a fresh run. The model tags are set in `MODELS` in `matched.py` and `stress.py`, and in the model loop of `run_bench.sh`.

## Follow-up (2026-12-06): not the last word

The decision above stands, but the tests behind it were too easy and too tied to delegation. See
[`../../navigator-setup/CODING-MODEL-SEARCH.md`](../../navigator-setup/CODING-MODEL-SEARCH.md). In short:

- On this Ollama, `medium` and `high` are the same setting, and so are `xhigh` and `max`, so the cells above that
  differ only by those names (qwen4 `medium` against `high`) measure noise.
- `implement.py` forced `temperature 0.2`; the Qwen4 card recommends 1.0. With the model's own sampling, no tight
  output cap and a visible test, qwen3.8 `medium` and qwen4 `high` both solved 13/13 at ~60K input (29 of 65 planned runs).
- On the repo-fix test with `xhigh` (6 seeds), qwen3.8 solved 2/6, stock qwen4 4/6, Unsloth UD-Q4_K_M 5/6. The failures
  missed 1-2 of five broken modules; none stopped after the visible one. Earlier note "failures not inspected": now inspected.
- Unsloth UD-Q4_K_M (hand-imported, no vision) is as fast as the stock build. Whether it is better is not settled.
- Aider polyglot, 77 exercises, pass in 2 tries (2026-12-06): Qwen4 Unsloth high 62%, qwen3.8 high 58%,
  Qwen3-Coder-Next UD-Q4_K_M 61%. Paired sign tests p = 0.68 / 1.0 / 0.84: tied. Seconds per exercise 85 / 34 / 142.
  Rows: [`aider-bench/results/`](../../navigator-setup/aider-bench/results/).
- Aider polyglot, all 225 exercises (2026-12-07), pass in 2 tries: qwen3.8 68%, Unsloth qwen4 66%; 31 solved only by
  qwen3.8, 26 only by qwen4; p = 0.60, a tie. qwen3.8 37 s/exercise against 92 s. Repo-fix: v1 (20 seeds) Unsloth qwen4 19/20,
  qwen3.8 8/20; harder v2 (40 seeds) qwen3.8 37/40, Unsloth qwen4 32/40 (p = 0.18). The two repo-fix tests disagree because the
  models miss different specific bugs, so neither is a general ranking. Current pick on the written rules (tie goes to the
  faster model): **qwen3.8**.
