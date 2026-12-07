# Delegating multi-file features to qwen3.8: one spec or pieces? (2026-12-07)

**Question:** how big a piece of work can local `qwen3.8:27b-mtp-q4_K_M` take through `implement.py`, and does splitting a
feature into pieces help?

**Answer:** a feature touching 5-6 files of a small project worked as one task (8 of 9 runs fully correct). Splitting it
into three sequential pieces was no better (7 of 9) and cost about 60% more tokens. What decided correctness was the
visible test: every miss was a bad input that the spec forbade but the test did not try.

| | one big spec | three pieces |
|---|---|---|
| fully correct (visible + held-out tests) | 8/9 | 7/9 |
| visible tests pass | 9/9 | 9/9 |
| median tokens | ~8K | ~13-15K |
| median seconds | ~22 | ~30 |

Setup: `delegate/eval/multi.py`, tasks in `delegate/eval/tasks-multi/` (inventory reservations, to-do due dates, shop
discount codes), 3 runs per task and arm, `--rounds 3`, thinking `low`, temperature 0.2, on `navigator` (RTX 5090).
Details and the per-task table: [`../../delegate/eval/README.md`](../../delegate/eval/README.md#one-big-spec-against-pieces-2026-12-07-multipy).

What changed: the routing rule in [`../../delegate/WORKFLOW.md`](../../delegate/WORKFLOW.md) and the Claude template no longer cap
delegation at 2 files; they require exact constraints, nameable files and a visible test that includes the bad inputs.

The model choice behind this is in
[`../../navigator-setup/CODING-MODEL-SEARCH.md`](../../navigator-setup/CODING-MODEL-SEARCH.md).

## Follow-up: where does it break? (complexity ladder, same day)

One thing raised at a time, one big spec per task, 3 runs each (30 runs). Fully correct = visible and held-out tests pass.

| Raised | Tasks | Fully correct |
|---|---|---|
| Repo size: 23 files, ~1,350 lines (~20K-token prompt), feature across 9-11 files | hold queue; categories and a junior tier | **6/6** |
| Change existing logic across a project | Money-type refactor; JSON to SQLite with history | **6/6** (all first round) |
| Loose spec: ticket-style goal, same visible tests, no exact constraints | the three features above | **4/9** (exact: 8/9) |
| Harder logic | recurrence rules; best-offer optimiser | **4/6** |
| Real work: a past commit of this repo, `implement.py` 194 to 345 lines, ~10 interacting behaviours | one task | **1/3** |

- **Size and editing existing code were not the limits.** Writing the constraints out was: drop them and half the runs
  miss behaviour the ticket only implied.
- **Untested spec cases still slip**: full-width digits accepted again, a month-boundary bug. Every rung-1 to rung-4 miss
  passed its visible tests.
- **The break point is one dense rewrite**: two of three runs on the real commit never produced an applicable reply in
  three rounds. Do such work yourself, or one behaviour at a time (untested).
- Limits: 3 runs per task, one model, specs and tests written by Claude for the occasion (except rung 5, a real commit and
  its real tests). Details: [`../../delegate/eval/README.md`](../../delegate/eval/README.md#complexity-ladder-2026-12-07-multipy-on-tasks-ladder).
