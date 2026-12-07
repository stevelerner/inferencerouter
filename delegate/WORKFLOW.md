# Working strategy: Claude plans and reviews, local Qwen builds

Goal: spend Claude tokens on judgment (design, specs, review, debugging), and let the local `qwen3.8:27b-mtp-q4_K_M` on a local GPU host (RTX 5090, ~118 tok/s) write most of the code.

## The rule
**Claude writes the spec and the test. Qwen writes the code until the test passes. Claude reads the diff.**
Output tokens are the expensive part; reading a 100-line diff costs far less than writing it. A passing test is the check, so Claude does not re-verify by hand.

## Who does what
| Claude | Qwen |
|---|---|
| Architecture, plans, task specs, acceptance tests | Implementation against a spec and a failing test |
| First-of-a-kind code that sets a pattern | Copies of that pattern: manifests, scripts, tests, fixtures |
| Stateful logic, data rebuilds, intricate formats | Boilerplate |
| Live debugging and design calls | Summarising logs and captures (`ask_local`) |
| Review, integration, commits, final docs voice | Docs first drafts, unit tests from a written case list |

Do **not** delegate: anything needing live iteration or interpretation, or with ambiguous requirements; migrations
that rewrite or rebuild stored data; stateful behaviour across modules (retries, ordering); intricate number or text
formats (the last three from `eval/`, interim results). Exception for the middle two: with every rule written as an
exact constraint and a test for each case, a JSON-to-SQLite move with history and a hold queue across 10 files passed
3/3 each (complexity ladder, 2026-12-07); without that, keep them.

## Mechanism
- `implement.py` writes code: task file in; worktree on branch `qwen/<task>` (or `--in-place`), test command run, failures fed back, diff out. Claude reviews that diff.
- `server.py` (`ask_local`) reads: Claude passes paths and gets a short answer.

## Task packet (what Claude writes, keep under ~1 page)
- **Goal** in two sentences.
- **Read:** explicit file paths (and one pattern file to imitate). No "explore the repo".
- **May change:** an allow-list of paths. Anything else in the diff fails the task.
- **Constraints:** a short `implement-rules.md` for Qwen distilled from CLAUDE.md and the project rules (and the project's own rules).
- **Done when:** one command (`pytest path`, `node --test`, `./scripts/test-all.sh --only ...`, `kubectl apply --dry-run=server`).

## Guardrails that come from your box
- **Context cliff:** Ollama silently truncates past `num_ctx` and drops the *front* (system prompt included). Keep packets well under 100K tokens and set `num_ctx` per request. Never let a prompt overflow.
- **Thinking:** `qwen3.8` is a thinking model. `implement.py` defaults to `low` (measured, `eval/README.md`). Use `think:false` for short answers; `low` or default for design-heavy tasks; never `high`/`max` in a loop (4x slower, no gain measured). On Ollama 0.40 there are only three real levels: `low`, `high` (= `medium`) and `xhigh` (= `max`).
- **Model:** re-checked 2026-12-07 against Qwen4 35B (stock and Unsloth), Qwen3-Coder-Next 80B and a Q8_0 of qwen3.8 ([`../navigator-setup/CODING-MODEL-SEARCH.md`](../navigator-setup/CODING-MODEL-SEARCH.md)): none coded better, all were slower. Stay on `qwen3.8:27b-mtp-q4_K_M`.
- **One GPU:** run one delegated job at a time. Parallel jobs fight over VRAM and the 196K window needs the card to itself.
- **Network:** the Ollama host (`LOCAL_BASE`) must be reachable from this machine; check with `curl $LOCAL_BASE/api/tags`.
- **Escalate:** if tests still fail after 2 rounds, the diff leaves the allow-list, or Qwen invents an API, Claude takes over the task. Log it.

## Success measure
Claude spends tokens mainly on specs, tests, review and debugging. If rework rate climbs (Claude rewriting Qwen's output), tighten specs or pull that task type back to Claude.

## Improvement loop (how the method gets better)
Every delegated task and every bench run ends with one entry in `IMPROVEMENTS.md`, only when something went wrong or surprised us:

| Symptom | Likely cause | Change to make |
|---|---|---|
| Qwen passes tests but diff is verbose or off-pattern | Spec said what, not how | Add a "Pattern" file to Read, or a style line to Constraints |
| Qwen needs 3 rounds | Test failure output unclear, or spec has two readings | Sharpen the failing assertion messages; state the formula in Constraints |
| Qwen edits outside the allow-list or invents an API | Missing context | Add the file to Read; add the rule to `implement-rules.md` |
| Claude hand-edits after delegate | Task too fiddly for the model | Mark the task kind "Claude" in the routing table; split it smaller |
| B costs the same as A | Task too small; fixed overhead dominates | Raise the routing threshold (see Routing rule) |
| Passes but a grade of 0-1 | Tests too weak | Add the missed case to the tests, re-run |

Cadence: after each batch of 3+ tasks, run `bench.py report`, read the log, change one thing (template, `implement-rules.md`, routing rule, num_ctx, model), and re-run the same task to see if it moved. One change at a time, so cause is clear.

## Routing rule (update from data)
Delegate only when ALL hold: a failing test or exact command written first defines done; every requirement is written as an exact constraint (signatures, formats, error cases); every file that needs changing can be named; and the visible test covers every stated requirement, including bad inputs. Cap at 2 rounds. Otherwise do it directly.

Size: a feature across many files (5-6 of a small project here; ~10 of a 23-file app in the Limits below) is fine as **one** task when the above holds; do not split it into pieces. Measured 2026-12-07 (`eval/multi.py`, 3 features of 5-6 files, 9 runs per arm): one big spec 8/9 fully correct against 7/9 for the same spec split into three pieces, and the split cost about 60% more tokens and 25% more time. Splitting only pays when a piece needs a decision you must make after seeing the previous one.

Limits (complexity ladder, 2026-12-07, `eval/multi.py` with `tasks-ladder/`, 3 runs per task, one big spec each; [results](../harnesses/evidence/multi-file-delegation-results.md)):
- **Repo size is not the limit** at the sizes tried: a 23-file, ~1,350-line app (~20K-token prompt), with features touching 9-10 files, passed 6/6.
- **Changing existing logic is fine with an exact spec**: a Money-type refactor through a whole project and a JSON-to-SQLite move passed 6/6, all first round.
- **The spec text is load-bearing**: the same features with a ticket-style spec (same visible tests, no exact constraints) dropped from 8/9 to 4/9 fully correct. Write the constraints out.
- **Harder logic (date rules, an optimiser)**: 4/6; the misses were spec cases the test did not try (full-width digits again, a month boundary).
- **One dense rewrite is where it broke**: a real commit from this repo (implement.py from 194 to 345 lines, about ten interacting behaviours, 23 visible tests) passed 1/3; the other two never produced an applicable reply in 3 rounds. Do work like that yourself, or delegate it one behaviour at a time (not measured).

Bad-input cases belong **in the visible test**, not only in the spec: in the same runs the only misses were date inputs the spec forbade but the test did not try (a trailing newline, full-width digits) and one CLI crash on an invalid option. Qwen implements what the test checks; a sentence in Constraints is not enough.

Data (2026-11, 13 runs, see `IMPROVEMENTS.md`): edits to existing logic across modules with fuzzy specs failed 6 of 6 (with exact constraints and a complete test, multi-file features passed; see Size above), and round 3 never rescued a task. Pilot: a small 2-file manifest task saved ~2% (fixed overhead dominates), a single-file logic task ~47%. Best savings are mechanical: boilerplate, docs tables, extra test cases, condensing long logs.

## Quality bar (every delegated change)
1. The task's check passes and the regression command passes (independent re-run).
2. Tests and check scripts untouched; only files in "May change" changed.
3. Claude reads the diff and grades it: 2 merge as is, 1 merge after small fixes, 0 rewrite. A grade 0 counts as a failure of the method for that task kind.
