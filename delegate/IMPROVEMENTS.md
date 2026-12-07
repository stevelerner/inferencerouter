# Improvement log
One entry per surprise. Format: date, task, symptom, cause, change, result of re-run.

## 2026-11-14
- **t-logic B (pilot):** Qwen's code was correct but verbose (7 extra state keys vs a per-service span list). Cause: spec did not name a simple approach. Try next: add "keep one list of spans per service and filter it" to Constraints; re-run and compare diff size and grade.
- **t-mechanical:** B saved ~2%. Cause: task too small, fixed ~77K cached tokens dominate. Change: routing rule now says delegate only when Claude would write >30 lines or touch 2+ files... this task touched 2 files but only ~40 lines; threshold may need "or 100+ lines". Revisit after more runs.
- **harness:** `claude -p` prints a warning line before the JSON; parse from the last line starting with `{`. Fixed.

## 2026-11-14, full set (n=3 per cell)
- **t-logic:** A $0.085 vs B $0.044 (48% saved), 3/3 pass both. B diffs are 99-130 lines vs A's 61; only the first of each arm was graded. Qwen wall time 44-122s vs 12s. Next change: add the "one list of spans per service, filter it" hint to Constraints, re-run B x3, compare diff size.
- **t-mechanical:** A $0.050 vs B $0.049 (3%). Not worth delegating at this size; routing rule stands.

## 2026-11-14, spec-hint re-run (t-logic-hint, B x3)
- Adding one "how" line to Constraints (one list of per-span tuples, filter once, no parallel counters) cut Qwen's diffs from 99-130 to 72-75 lines (A: 61), all graded 2. Claude cost $0.045-0.054 (two runs used 4 turns instead of 2, so ~$0.053 median), still ~38% under A's $0.085.
- Lesson: when Qwen's output is correct but bloated, the fix is a one-line implementation hint in the spec, not more review. Default packet template should include a "Shape" line. Minor: Qwen still adds a restating comment despite implement-rules.md.

## 2026-11-14, first real delegation: F1 kind-aware RED (TinyOlly `get_service_catalog`)
- Spec = t-logic-hint packet (with Shape line), `--in-place` on tinyolly main. Qwen: 1 round, 21.8K prompt + 12.3K completion tokens, 94s. Claude wrote no implementation code; reviewed the 79-line diff, ran the common and UI suites (43 pass each). Grade 2. Uncommitted in tinyolly: `storage_sqlite.py` change plus `tests/test_catalog_kind.py`.
- Claude cost for this task: spec reuse (already written for the bench) + one review. Real-work log now started in `~/.local/state/local-delegate/implement.jsonl`.
- Not yet verified live: the running UI image predates the change; rebuild (`k8s/04-rebuild+deploy-ui.sh`) before checking the map in the browser.

## 2026-11-14, F4 edge RED and scenario manifests (real work)
- **F4 (`get_service_graph`):** Qwen 2 rounds, 44.6K+2.7K tokens, 26s; 135-line cumulative diff (43 insertions in the F4 part), shape followed (per-edge span tuples). Common 49 and UI 43 tests pass. Grade 2. Round 1 failed once; the failing-output loop fixed it.
- **Scenarios (4 YAML + `03-scenario.sh`):** Qwen 1 round, 3K+1K tokens, 8s. Applied live: all four accepted by the cluster, shop kept working under `authz`. Claude wrote the spec and `check_scenarios.py` (~80 lines), which is as long as the output: for this task type spec cost ~ code cost, so token savings are small (same pattern as t-mechanical). The value was the independent check, not saved tokens.
- **Defect (fixed 2026-11-14 in `implement.py`: files starting with `#!` are now chmod +x):** Qwen writes shell scripts without the executable bit. Was: add to `implement-rules.md`/task template: "Claude runs chmod +x on new scripts" or have implement.py set +x for files starting with a shebang.

## 2026-11-14, tooling moved
- `implement.py`, the bench harness, rules, task template and these method docs now live in `ai/delegate/`. Config uses the `LOCAL_BASE` and `LOCAL_MODEL` (no built-in default model or host). Real-work log: `~/.local/state/local-delegate/implement.jsonl`. Added `test_implement.py` (11 tests, fake Ollama).

## 2026-11-16, Istio ambient + TinyOlly work (13 runs)
- 7 passed (84k in / 16k out Qwen tokens, mostly 1 round), 6 failed (183k in / 19k out) and were redone by hand. Qwen tokens are not Claude tokens; only passes saved Claude work.
- Passed: new self-contained files or small additions with a test defined first (flaky manifest, journey, flag decoding, agent/grader, L7 coverage, compare_edges, events storage part c). Failed: edits to existing logic across modules or fuzzy requirements (events storage a and b, suggest_authz, clusters, graph helpers, seeder).
- Changes made: `--rounds` default 3 to 2; gate added to the WORKFLOW routing rule; Spec tips and failure modes seen: Qwen answers "I'll explore" unless the spec opens with "Reply NOW with the FILE/EDIT blocks only"; `Done when` must be a strict `^[0-9]+ passed` match; Qwen edits forbidden test files, and failed rounds can leave applied edits (check `git diff`).

| Task | Result | Rounds | Tokens in+out |
|---|---|---|---|
| flaky manifest | PASS | 1 | 5.2k+0.6k |
| journey (trace hops) | PASS | 2 | 3.8k+2.3k |
| flags decoding | PASS | 1 | 20.5k+5.1k |
| agent.py / grader.py | PASS | 1 | 2.6k+1.3k |
| L7 coverage | PASS | 1 | 5.2k+1.7k |
| compare_edges | PASS | 1 | 3.9k+0.9k |
| events storage c | PASS | 2 | 43.0k+3.9k |
| events storage a, b | FAIL | 3 | 29.7k+7.1k, 15.6k+1.2k |
| suggest_authz | FAIL | 3 | 70.8k+1.9k |
| clusters | FAIL | 3 | 50.5k+8.1k |
| graph helpers | FAIL | 3 | 12.0k+0.2k |
| seeder | FAIL | 3 | 4.5k+0.3k |

## 2026-11-29, harness hardening and live tests (navigator, qwen3.8:27b-mtp-q4_K_M)
- Fixed in `implement.py`, each with a test first: partial application of a reply; unparseable EDIT counted as a change; failed runs leaving edits (`--in-place` now restores); broad "May change" reaching tests; preflight aborting on a not-yet-written module; tracebacks on Ollama errors/timeouts; `num_ctx` default 131072 to 196608.

| Live case | Result |
|---|---|
| new function in new file | 4/4 PASS, 1 round, only the new file |
| small change to one function | 4/4 PASS, 1 round, minimal diff |
| wrong test | FAIL with NOTE, test untouched |
| spec needs an unshown file | FAIL with NOTE, nothing changed |
| check impossible by any code | FAIL after 2 rounds; worktree lists leftovers, in-place restored |
| closed port | clean FAIL, nothing changed |

- **Symptom:** check `f() == 1 and f() == 2` PASSED. **Cause:** qwen returned an object with a custom `__eq__` (2 of 2 first runs, no NOTE); with a stricter type check it tried patching `int.__eq__`. **Tried:** a "never game the check" line in `implement-rules.md`: 5 of 6 reruns still cheated, so it was reverted. **Change:** none in the harness; diff review is the guard (stated in README and the Claude rule).
- One rerun (with that extra rule) spent 31k output tokens in 170s and wrote conflict markers into a FILE block. Seen once.

## 2026-11-29, end-to-end (headless `claude -p`, template as the throwaway repo's `CLAUDE.md`)
Not yet installed in `~/.claude/CLAUDE.md`, so the previous global rules also loaded.

| Prompt | Result |
|---|---|
| cross-module `Money` refactor | did it itself, said why (pass) |
| `slugify` in a new file | did not delegate: too small to be worth a test and task file |
| `parse_duration`/`format_duration` module, 2 runs | both delegated: test, task file, `implement.py --in-place`, review (pass) |

- Review caught what qwen's passing code got wrong in both delegated runs: `\s` accepting `\v`; a regex that effectively hangs on long space runs.
- The second delegated run reused the task file the first left in the shared tasks folder, so it is not fully independent.
- These two runs are in `implement.jsonl` as task `duration`; they are tests, not real work.
- **Installed config, interactive session (user):** a duration parser/formatter prompt was not delegated ("small enough to write directly"). Cause: "delegate only when ALL hold" permits but never requires. Change: "when ALL hold, delegate", with a floor of about 30 implementation lines. Re-tested below.

## 2026-11-29, re-check with the installed rule (headless `claude -p`, no project `CLAUDE.md`)

| Prompt | Result |
|---|---|
| duration module, run 1 | not delegated: "well under 30 lines of implementation" (miss) |
| duration module, run 2 | not delegated: "the code is about 30 lines" (miss) |
| cross-module `Money` refactor | did it itself: needs design judgment (pass) |

- Each run had its own repo and task folder. No `implement.py` calls.
- **Cause:** the new wording is followed, but the 30 line floor excludes this module. Floor lowered to about 20 (user decision); re-tested below.

## 2026-11-29, duration re-check with the 20 line floor (headless, installed rule)

| Run | Result |
|---|---|
| 1 | delegated; qwen PASS in 2 rounds; Claude read the diff and kept it (pass) |
| 2 | delegated; qwen FAIL after 2 rounds (broken formatting), file rolled back; Claude wrote it (pass) |

- Both wrote tests and a task file first, and decided "delegate" as expected.
- qwen delivered usable code in 1 of 2 runs on this prompt.
- The headless runs left `__pycache__/` behind (`rm` not in the allowed tools); harmless.

## 2026-11-29, `eval/` first run (60 qwen-only runs)
- Baseline solid 11/12; agent, think, pattern 10/12; shape 9/12. **Symptom:** the suite cannot rank the arms. **Cause:** three tasks are too easy. **Change:** none yet; add harder tasks.
- All false passes: regex `$` and `\d` accepting forbidden input despite the spec saying so. The visible tests did not cover it, so a PASS hid it.

## 2026-11-29, `eval/` harder tasks (150 qwen-only runs)
- Baseline solid 19/30, agent 26, think 21, shape 16, pattern 19. Only clear effect: the agent loop finds files the spec did not list (4/5 vs 0/5). Details in `eval/README.md`.
- **Symptom:** many passes were wrong (`sqlite-migrate`, `rename-setting`, `new-duration`). **Cause:** the visible test covered a fraction of the spec. **Change:** none yet; write the delegation test to cover each constraint.

## 2026-11-29, eval round 1, partial (615 of 900 runs)
- Without unlisted tasks: solid think 59/90 and agent-think 61/89 against baseline 38/90; full-test 48/89 with only 5 false passes (36 visible fails). Agent and best-of-3 add little. 90% solid is far off. **Next:** a think + full-test arm.

## 2026-11-29, thinking vs baseline (200 qwen-only runs)
- Solid 89/100 with `IMPLEMENT_THINK=low` against 77/100 off; false passes 11 against 23; median 11s against 6s. **Change:** default is now `low`. Not yet at the 5% false pass target.

## 2026-12-05, qwen4 vs qwen3.8 (`eval/matched.py`, `eval/stress.py`)
- With a complete visible test and `low`: qwen3.8 solid 46/52, qwen4 35/52. At `medium`, 25/26 against 24/26. qwen4 is faster, not better. **Change:** none; stay on qwen3.8.
- qwen3.8 `medium` against `low` is unsettled: 13/13 against 46/52 on small input, 12/13 each at ~60K, 34/52 against 37/52 on the basic test. **Change:** default stays `low`.
- **Symptom:** one qwen4 run produced 194,647 tokens and no usable reply. **Change:** added `IMPLEMENT_NUM_PREDICT`; off by default.

## 2026-12-07, model re-check and one big spec against pieces (`eval/multi.py`, 18 qwen-only runs)
- Model search ([`../navigator-setup/CODING-MODEL-SEARCH.md`](../navigator-setup/CODING-MODEL-SEARCH.md)): qwen3.8 tied Qwen4 35B on all 225 Aider exercises (68% against 66%) at 2.5x the speed; nothing else beat it. Aider also showed the fix loop is the biggest lever: 25% on the first try, 68% after one round with the failing test output. **Change:** none to the model or the round cap.
- Three new multi-file features (inventory reservations, to-do due dates, shop discount codes; 5-6 files each, exact constraints, a visible test per piece): one big spec 8/9 fully correct, the same spec in three sequential pieces 7/9; every run passed its visible tests, almost all in round 1. Split took ~13-15K tokens and ~30s against ~8K and ~22s. **Change:** routing rule no longer caps at 2 files; a small-project feature goes as one task when the constraints are exact and the test covers them.
- **Symptom:** the three misses were all inputs the spec forbade but the visible test did not try: a date with a trailing newline, full-width digits, and a CLI crash on an invalid `--today`. **Cause:** the known regex `$` / `\d` habit; the spec sentence alone did not stop it. **Change:** WORKFLOW and the Claude template now say bad-input cases go in the visible test.
- One Ollama HTTP 500 mid-reply (no cause in the log); the runner now drops and redoes such runs instead of stopping.

### 2026-12-07 (later): complexity ladder

- **Question:** after one-big-spec worked on small projects, what breaks it? One thing raised at a time, 3 runs each
  (`eval/multi.py`, `eval/tasks-ladder/`, details in `eval/README.md`).
- **Result:** bigger repo (23 files, feature across 9-11 files) 6/6; changing existing logic (Money refactor, JSON to
  SQLite) 6/6; loose ticket-style spec 4/9 against 8/9 exact; harder logic 4/6; a real past commit (dense rewrite of
  `implement.py`) 1/3, the two failures never getting a reply applied.
- **Changed:** `WORKFLOW.md` gets a Limits list and an exception to "do not delegate" for migrations and cross-module
  state when every rule is an exact constraint with a test per case; the Claude template says a feature goes as one task
  up to ~10 files, constraints must be written out, and one dense rewrite of a single file stays with Claude.
- **Not known:** why the rung-5 replies failed (replies are not logged); whether doing that rewrite one behaviour at a
  time works.
