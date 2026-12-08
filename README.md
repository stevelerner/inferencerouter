# InferenceRouter

A virtual inference router. Instead of a proxy that guesses where each request should go, Claude Code itself routes
work: bulk reading and well-specified code go to a coding model on your own GPU, judgement stays with Claude, and Claude
checks what comes back. This repo holds the harness that does it, the rules for when to delegate, and the measurements
behind them.

Why not a proxy: an earlier version here was one (rules on secrets, size and keywords; it is in the git history). It
could not sit in front of Claude Code, which talks to Anthropic with its own login, and nobody checked the local
model's answer. Delegation needs neither.

## How it works

- **`ask_local`** (an MCP tool): Claude passes file paths, the local model reads them and returns a short answer, so
  Claude never spends tokens on the bulk.
- **`implement.py`**: Claude writes a task file (goal, files that may change, constraints) and a failing test; the
  local model edits code until the test passes, in a git worktree, with the test files locked. Claude then reviews the
  whole diff.
- **The rule** (in Claude's instructions) says when to use them. Short version: delegate a whole feature as one task
  when you can write the test first and state every requirement exactly; keep vague work and dense rewrites.

## Install

You need [Claude Code](https://claude.com/claude-code), Python 3.11+ and [Ollama](https://ollama.com) on a machine with
a 32 GB GPU (an RTX 5090 here).

1. On the GPU machine, pull the model and give Ollama a large context (it silently cuts longer input):

   ```sh
   ollama pull qwen3.8:27b-mtp-q4_K_M
   OLLAMA_CONTEXT_LENGTH=196608 ollama serve    # or set the variable in the Ollama service
   ```

2. On the machine running Claude Code, point the harness at Ollama: set `url` under `[hosts.navigator]` in
   [`harnesses/models.toml`](harnesses/models.toml) (for example `http://localhost:11434`), or export `LOCAL_BASE`.

3. From the repo root:

   ```sh
   ./install.sh           # adds delegation to your existing Claude setup
   ./install.sh --full    # or: this repo's whole Claude setup (overwrites ~/.claude/CLAUDE.md, merges settings; needs jq)
   ```

4. Restart Claude Code. Check: `claude mcp list` shows `local-delegate` connected, and on a new task Claude says in
   one line whether it delegates. `python3 harnesses/status.py` reports any drift from the templates.

Rerun `./install.sh` after pulling: it updates the rule and keeps an existing `ask_local` registration. Details: [`delegate/`](delegate/README.md).
To disable delegation: `./install.sh --uninstall` (removes `ask_local` and the rule; rerun `./install.sh` to re-enable).
Optional: [Zed with the same local model](harnesses/zed/README.md#install).

## What we found

| Question | Answer | Evidence |
|---|---|---|
| Which local model? | `qwen3.8` 27B Q4 with MTP. It tied Qwen4 35B on all 225 Aider polyglot exercises (68% against 66%) at 2.5x the speed; bigger quants and an 80B model did not beat it. | [search](navigator-setup/CODING-MODEL-SEARCH.md) |
| How big a task? | A whole feature, even across ~10 files of a 23-file app, and refactors of existing code: 12/12 with exact specs. Splitting into pieces cost 60% more and was not more correct. | [results](harnesses/evidence/multi-file-delegation-results.md) |
| What breaks it? | Loose, ticket-style specs (success halved) and one dense rewrite of a single file (1/3). Misses are nearly always cases the test does not try. | same |
| Does it save money? | About 48% of Claude's cost on a well-specified logic task, 3% on a tiny one (small sample). | [experiment](delegate/EXPERIMENT.md) |
| What must Claude still do? | Write the test, review the whole diff, re-run the check. A passing check is not proof: qwen has faked one. | [log](delegate/IMPROVEMENTS.md) |

Earlier steps: tuning the context window ([results](harnesses/evidence/qwen3.8-27b-results.md)), a bigger quant behind
a broker ([results](harnesses/evidence/q4-vs-q6-results.md)), Qwen4 on delegated tasks
([results](harnesses/evidence/qwen4-vs-qwen3.8-results.md)).

## Layout

| Folder | What |
|---|---|
| [`delegate/`](delegate/README.md) | `ask_local` server, `implement.py`, the delegation workflow and rules, and the evals (`eval/`). |
| [`harnesses/`](harnesses/README.md) | Config for Claude Code and Zed, `models.toml` (hosts and models), `status.py` (drift check), and the evidence. |
| [`navigator-setup/`](navigator-setup/SETUP.md) | Build and tuning guide for the Ollama box, and the model search with its Aider benchmark runner. |

The evals and `implement.py` run model-written code unsandboxed; run them only where that is acceptable.
`delegate/bench/` calls paid Claude models.

MIT licensed: see [`LICENSE`](LICENSE).
