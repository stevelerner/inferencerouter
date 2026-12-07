# eval: which change makes local qwen code better?

Runs only qwen, so it costs nothing. Each arm changes one thing from `baseline` (`implement.py`, thinking off,
no Shape line, no pattern file):

| Arm | Change |
|---|---|
| `agent` | A tool loop (`agent.py`) that can read, edit and re-run the check, up to 25 replies. A stand-in, not Zed. |
| `think` | `IMPLEMENT_THINK=low` |
| `shape` | A one-line Shape hint in the task |
| `pattern` | A file to copy the style of |
| `agent-think` | `agent` and `think` together |
| `best-of-3` | Up to three fresh attempts, keeping the first that passes the visible check |
| `full-test` | The visible test is `full_test.py`, which covers every stated requirement; held-out inputs differ |
| `think-full` | `think` and `full-test` together |
| `think-default` | Thinking at the model's own default level, not `low` |
| `think-full-default` | `think-default` and `full-test` together |
| `agent-default` | `agent` and `think-default` together |

`shape` and `pattern` need a hint or pattern file, which only the first tasks have; `run` refuses otherwise.

```sh
cd delegate/eval
python3 -m unittest test_eval test_summary    # the suite's own tests, no model
python3 run.py check                          # every task: base fails, gold passes
export LOCAL_BASE=http://<ollama-host>:11434 LOCAL_MODEL=qwen3.8:27b-mtp-q4_K_M
python3 run.py run -n 3                       # resumes; --arms, --tasks to narrow
python3 run.py report
```

Scores: **solid** passes the visible and held-out tests, **false pass** only the visible ones, **fail** neither.
Results append to `results.jsonl`; delete it to start over. Diffs and output stay in `/tmp/eval/`.
Qwen's code runs **unsandboxed**.

Tasks marked `"easy": true` in `task.json` run only when named with `--tasks`.

Add a task as `tasks/<id>/`: `task.json`, `repo/` (with one `test_*.py`), `gold/`, `hidden_test.py`. Held-out tests
may only check what the goal and constraints state.
Hard tasks also have `full_test.py`. `"unlisted": true` marks a task whose spec does not name the files to change
(`rename-setting` predates the mark): the delegation rule excludes those from `implement.py`, so judge the target
without them.

## One big spec against pieces (2026-12-07, `multi.py`)

How big a piece can qwen take? Three small projects (5-6 modules, ~150 lines) each get a feature that touches 4-6 files:
inventory reservations, to-do due dates, shop discount codes (`tasks-multi/`). Arm **big**: one `implement.py` run with the whole
spec and all three visible tests. Arm **split**: the same spec as three pieces run in order, each with its own test added to the
earlier ones, committed after each pass. Both `--rounds 3`, thinking `low`, temperature 0.2; graded by the visible tests plus a
held-out test. `multi.py check` validates the tasks (base fails, gold passes, each piece passes with the earlier gold).

| task | big: fully correct | split: fully correct | big median s / tokens | split median s / tokens |
|---|---|---|---|---|
| inventory | 3/3 | 3/3 | 20 / 8.0K | 23 / 12.9K |
| shop | 3/3 | 3/3 | 23 / 8.5K | 30 / 14.6K |
| todo | 2/3 | 1/3 | 24 / 8.3K | 31 / 13.6K |
| **all** | **8/9** | **7/9** | | |

- All 18 runs passed their visible tests; 17 in the first round, one big run in round 2.
- Splitting bought nothing and cost ~60% more tokens. A small-project feature with exact constraints goes as one task.
- The three misses (todo only) were bad inputs the spec forbade but the visible test did not try: trailing newline, full-width
  digits, a crash on an invalid `--today`. Put bad-input cases in the visible test.
- Limits: small, clean projects and Claude-quality specs with a complete visible test; one model (`qwen3.8:27b-mtp-q4_K_M`).
  Larger codebases, vaguer specs and edits to existing logic: see the complexity ladder below.

## Complexity ladder (2026-12-07, `multi.py` on `tasks-ladder/`)

Next step up from the table above: raise one thing at a time and see where qwen breaks. One big spec per task (no split
arm), 3 runs, `--rounds 3`, thinking `low`, temperature 0.2, visible tests plus a held-out test.
Run: `./run_ladder.sh TASK...` (sets `MULTI_TASKS=tasks-ladder MULTI_OUT=results-ladder`); `ladder_queue.sh` queues
batches on the GPU. `MULTI_TASKS=tasks-ladder python3 multi.py check` validates the tasks.

| rung | task | what changes | fully correct | median s / tokens | rounds used |
|---|---|---|---|---|---|
| 1 bigger repo | `r1-library-holds` | hold queue across 10 files of a 23-file, ~1,350-line library app | 3/3 | 90 / 57K | 2, 2, 1 |
| 1 bigger repo | `r1-library-categories` | categories and a junior tier across 11 files of the same app | 3/3 | 53 / 29K | 1, 1, 1 |
| 2 change existing | `r2-shop-money` | int cents to a Money type everywhere, shared error class | 3/3 | 43 / 12K | 1, 1, 1 |
| 2 change existing | `r2-inventory-sqlite` | JSON store to SQLite, movement history, JSON import | 3/3 | 32 / 10K | 1, 1, 1 |
| 3 loose spec | `r3-*-loose` | the three features above, ticket-style goal, no Constraints | 4/9 (exact spec: 8/9) | 25 / 9K | |
| 4 harder logic | `r4-todo-recur` | recurrence rule language (weekly cycles, month-end clamping) | 1/3 | 47 / 17K | 1, 2, 1 |
| 4 harder logic | `r4-shop-promos` | best combination of multibuy and bundle offers (optimum, not greedy) | 3/3 | 64 / 17K | 2, 1, 1 |
| 5 real work | `r5-implement-harden` | commit 07cd0c5 of this repo: harden `implement.py` (194 to 345 lines), 23 of its tests visible, 6 held out | 1/3 | 270 / 77K | 3, 3, 3 |

- 28 of 30 runs passed their visible tests; every rung-1 to rung-4 miss passed them and failed only held-out cases.
- Size and changing existing code were not limits. The spec text was: the loose-spec misses were behaviours the ticket did
  not spell out (fixed code capped at the subtotal, done tasks never marked overdue, bad `--today`).
- Rung 4 misses were spec cases without a visible test: `every ２ days` accepted (`\d`-style digits again) in 2 runs, and a
  monthly rule jumping a month when the start date is earlier in the month in 1.
- Rung 5: the two failures never got a reply applied ("no === FILE/EDIT === blocks found" in the last round, nothing
  written in any round); one used 103K completion tokens. Replies are not logged, so why is not confirmed.
- `test_case_variant_of_a_check_file_is_refused` is left out of the rung-5 tests: it fails on Linux even with the real commit.

## Comparing models (2026-12-05)

`matched.py` gives two models the same tasks at the same input size; `stress.py` tries long inputs, images and a
tool session. Both run on the Ollama box itself. qwen4 against qwen3.8:
[results](../../harnesses/evidence/qwen4-vs-qwen3.8-results.md). Rows are in `results-matched/`,
`results-qwen4bench/` and `results-stress/`.

## Round 1, partial: 615 of 900 runs (2026-11-29, about 7 of 10 repeats)

Without the two unlisted tasks; run counts differ by one between arms.

| arm | runs | solid | false pass | fail | median s |
|---|---|---|---|---|---|
| baseline | 90 | 38 | 49 | 3 | 6 |
| agent | 90 | 36 | 52 | 2 | 7 |
| think | 90 | 59 | 30 | 1 | 16 |
| agent-think | 89 | 61 | 28 | 0 | 21 |
| best-of-3 | 89 | 41 | 48 | 0 | 6 |
| full-test | 89 | 48 | 5 | 36 | 8 |

- Thinking is the large gain in solid runs. The agent loop and best-of-3 add little.
- A complete visible test turns false passes into visible failures (6% false pass). That arm ran with thinking off.
- `job-retries`, `json-migrate`, `money` and `sqlite-split` stay mostly unsolved in every arm.
- `signup`: `agent` 0/7 and `full-test` 0/7 are real misses (regex `$` accepting a trailing newline).
- Next arm: think and full-test together.

## Calibration of 15 hard tasks (2026-11-29, baseline, 5 runs per task)

Solid 30/75 (40%), false pass 41, fail 4; without the two unlisted tasks 30/65 (46%). Never solid: `job-retries`,
`json-migrate`, `money`, `sqlite-split`, and the unlisted two. Always solid: `env-parse`, `rate-limiter`,
`soft-delete`, `tenant-isolation`. Sampled held-out failures each broke a stated requirement. Rows are in
`results-calib.jsonl`.

## Results: thinking vs baseline (2026-11-29, 5 tasks, 20 runs per task and arm)

| arm | solid of 100 | false pass | fail | median s |
|---|---|---|---|---|
| baseline | 77 | 23 | 0 | 6 |
| think (`low`) | 89 | 11 | 0 | 11 |

| task | baseline | think |
|---|---|---|
| new-duration | 9/20 | 12/20 |
| rate-limiter | 17/20 | 19/20 |
| soft-delete | 20/20 | 20/20 |
| sqlite-migrate | 11/20 | 18/20 |
| tenant-isolation | 20/20 | 20/20 |

Think is not worse on any task and halves false passes (z about 2.3), so `implement.py` now defaults to
`IMPLEMENT_THINK=low`. The `baseline` arm still runs with thinking off. The earlier 1/5 vs 3/5 on `new-duration`
was noise. 11% false passes is still above the 5% target. Rows are in `results-think.jsonl`.

## Results (2026-11-29, harder tasks, 5 runs per task and arm)

| arm | solid of 30 | without `rename-setting`, of 25 | median s |
|---|---|---|---|
| baseline | 19 | 19 | 5 |
| agent | 26 | 22 | 6 |
| think | 21 | 21 | 12 |
| shape | 16 | 16 | 4 |
| pattern | 19 | 19 | 4 |

- **Agent loop:** the one clear effect. On `rename-setting`, where the spec does not list the files that need changing,
  it was solid 4/5; every other arm 0/5. That task is impossible one-shot by construction.
- **Elsewhere the arms are not separated.** 25 runs each cannot distinguish a gap of 3.
- **Think low:** 20/20 on the other four tasks against baseline's 16/20, but 1/5 against 3/5 on `new-duration`,
  at about twice the time. Worth a bigger run.
- **Shape:** its deficit is all `new-duration` (0/5), where the hint says "anchored regex" and may have steered
  qwen to `$`. A hint's wording can hurt. On the other four it tied baseline.

The earlier, easy-task run could not rank anything (baseline 11/12).
