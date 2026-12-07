# Finding the best coding model for navigator (closed 2026-12-07)

Goal: the best **quality** coding model, quantization and thinking level for one RTX 5090 (32 GB, power-capped to
475 W) and 62 GB RAM. Quality is the criterion; speed only breaks ties.

## Verdict: qwen3.8 stays

**`qwen3.8:27b-mtp-q4_K_M` wins, and nothing changes in `models.toml`.**
- On all 225 Aider exercises it tied Unsloth Qwen4 (68% against 66%, p = 0.60) at 2.5x the speed and a third of the tokens.
- It also led on the harder repo-fix test (37/40 against 32/40, not significant).
- Nothing else beat it: Qwen3.8 Q8_0 was not clearly better and about 13x slower; Coder-Next tied on Aider at 4x slower
  and cannot drive our tool-calling harness on this Ollama.
- Tests were stopped by decision of the user once the answer was clear.

## Results

**Aider polyglot, 77-exercise screen** (2026-12-06; pass within 2 tries):

| Run | 1st try | in 2 tries | s/exercise | tokens/exercise |
|---|---|---|---|---|
| Qwen4 35B-A3B Unsloth UD-Q4_K_M, `high` | 18% | 62% | 85 | 15,217 |
| qwen3.8 27B Q4_K_M, `high` | 22% | 58% | 34 | 5,073 |
| Qwen3-Coder-Next 80B-A3B UD-Q4_K_M, no thinking | 36% | 61% | 142 | 3,030 |

A three-way tie (paired sign tests p = 0.68 / 1.0 / 0.84; 77 exercises carry about +-10 points of noise).

**Aider polyglot, all 225 exercises** (the two finalists, picked by hand): qwen3.8 68% (25% first try, 37 s, 5.4K tokens)
against Unsloth Qwen4 66% (17%, 92 s, 16.6K). 123 solved by both, 31 only qwen3.8, 26 only Qwen4, 45 neither: p = 0.60, a tie.

**Repo-fix tests** (agent must find and fix every rule violation in a generated package; the visible test shows one):

| | v1: 8 modules, 5 broken (20 seeds) | v2: 12 modules, 7 broken, multi-bug units (40 seeds) |
|---|---|---|
| qwen3.8 | 8/20 | **37/40** |
| Unsloth Qwen4 `xhigh` | **19/20** (p = 0.003) | 32/40 (p = 0.18) |
| stock Qwen4 `xhigh` | | 14/23 (stopped) |

The two versions rank the models in opposite directions because **the models have different blind spots** (qwen3.8
missed v1's trailing-newline `seconds` bug 5 of 12 times; Qwen4 missed v2's `camel` 5 of 26) and each test samples only a
few bug types. Neither is a general ranking. Coder-Next failed v1 on malformed tool calls (Ollama's Qwen3-Coder parser
returned HTTP 500), not on its code.

## What we learned

- **Small tests mislead.** 77 exercises, 6 seeds or one repo-fix version each pointed somewhere different; only the
  225-exercise run and paired comparisons were stable. Never read a partial run (qwen3.8 was at 81% after 21 exercises).
- **Thinking pays on the second try.** Coder-Next (no thinking) leads on the first try; thinking models catch up after
  seeing the failing test.
- **Thinking levels on Ollama 0.40:** only `low`, `high` (= `medium`) and `xhigh` (= `max`) differ.
- **Sampling:** use the model's own sampling for comparisons (Aider's default temperature 0 is switched off).
- **Unsloth UD-Q4_K_M vs stock Q4_K_M:** same speed or better, no vision in the import; quality not separated.
- **More VRAM** would mainly help 80-120B models (fully on GPU instead of mostly CPU), not higher quants of a model that
  already fits. Test that first on a 96-128 GB box.

## Decision rules (fixed in advance)

1. Drop a model at the screen only if it is more than 10 points behind the best.
2. "Better" needs a paired sign test p < 0.05 (`orchestrate.py compare`) or a 5+ point lead over repeats; otherwise
   tied, and the faster one wins.
3. The winner must not trail on the repo-fix test; if tests disagree, report it.
4. Quality outranks speed.

## Rerun on a new model or box

- **Aider** (`aider-bench/`): `make_subset.py` builds the fixed subsets (77 = every 3rd exercise; `--every 1 --dest
  polyglot-full` for all 225), `matrix.toml` / `matrix.finalists.toml` list the runs, `orchestrate.py` runs them
  (`status`, `compare`, `check`, `start`, `stop`, `promote`, `retry-timeouts`; idempotent and resumable). Rows and reports
  in `aider-bench/results/`, logs in `~/aider-bench-logs/`.
- Aider needs a fresh checkout with `aider-test-timeout.patch` applied (Java/Gradle builds exceed the 3-minute test
  timeout). Exercises run in Docker with `--network host`, because the default bridge cannot reach the host's Ollama.
- **Repo-fix v2** as a cheap first screen: `aider-bench/stage_d2.sh` (edit the model list; results in
  `delegate/eval/results-repofix2/`). Keep its blind-spot problem in mind.
- Not set up: KL-divergence quant checks (`llama-perplexity`), an f16 KV-cache comparison for the winner.

Importing a sharded Unsloth GGUF: download the shards, `llama-gguf-split --merge`, then `ollama create` from a Modelfile
with `FROM <merged.gguf>`, the model's `RENDERER`/`PARSER` and the card's sampling (copy from the stock model's
`ollama show --modelfile`). Do not add a second `FROM` for the MTP file. Ollama keeps its own copy, so delete the
shards afterwards.

Earlier comparison on the delegation tasks: [`../harnesses/evidence/qwen4-vs-qwen3.8-results.md`](../harnesses/evidence/qwen4-vs-qwen3.8-results.md).
