# Plan: what is left to test about delegation to local qwen

Updated 2026-12-07. Results: [`eval/README.md`](eval/README.md), notes: [`IMPROVEMENTS.md`](IMPROVEMENTS.md),
rules: [`WORKFLOW.md`](WORKFLOW.md).

## Where we are
- Model: `qwen3.8:27b-mtp-q4_K_M`, thinking `low` (re-checked against every other candidate, see
  [`../navigator-setup/CODING-MODEL-SEARCH.md`](../navigator-setup/CODING-MODEL-SEARCH.md)).
- With exact constraints and a complete visible test, qwen takes whole features as one task: 12/12 on a 23-file app and
  on refactors of existing code; splitting does not help. A ticket-style spec halves success. One dense real rewrite
  passed 1/3 (complexity ladder, 2026-12-07).
- Misses are nearly always spec cases the visible test does not try (non-ASCII digits, trailing newlines, edge dates).

## Next
1. **Diagnose the rung-5 failures.** Log qwen's replies in `implement.py` (they are not kept), rerun
   `r5-implement-harden`, and see why two runs never produced an applicable reply. Then try it one behaviour at a time.
2. **Fix the digit habit.** Add one line to `implement-rules.md` (validate with `fullmatch` and `[0-9]`, never `\d` or
   `$`), rerun `r4-todo-recur` and `r3-todo-loose`.
3. **Measure what it saves Claude** (paid; estimate and a yes first). End to end on delegable tasks, with and without
   delegation, counting the test, review and rework. Writing a complete test may cost as much as the code: this is the
   step most likely to say "don't delegate".
4. **Real use.** Grade each real qwen diff 0-2 (`WORKFLOW.md`); stop and rethink after two 0s in a row.

## Keep in mind
- A PASS is not proof. "Done when" and the evals run qwen's code unsandboxed.
- The eval tasks were written by Claude; real work may differ.
- Navigator: 196608 context. Don't run `bench/` (paid). Ignore Antigravity.
