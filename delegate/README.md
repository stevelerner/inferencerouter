# Delegate: let one model hand easy work to another

Two ways for your main agent (Claude Code, or Claude inside Zed) to hand work to a model on your own hardware:

| Tool | Does | Writes files |
|---|---|---|
| `ask_local` (MCP tool, `server.py`) | Reads bulk material and returns a short answer. | No |
| [`implement.py`](#implement-let-the-local-model-write-code-with-a-test-as-the-judge-implementpy) (command line) | Writes code until a check passes. | Yes, only those the task allows |

With `ask_local` the agent passes **file paths**, and the server reads the files and gives them to the local
model, so the agent never spends tokens reading them.

```
Agent (Claude)  ──ask_local(task, paths)──▶  server.py  ──reads files──▶  local model (Ollama, free)
      ▲                                          │
      └──────────── short answer (+ NOTE:) ◀─────┘          every call is logged → report.py / console.py
```

## Install (Claude Code)

You need Python 3 (standard library only), Claude Code, and [Ollama](https://ollama.com) with a model.

**1. Get the model**, on the machine that will run it (17 GB). Give Ollama a large context, or it silently cuts input:

```bash
ollama pull qwen3.8:27b-mtp-q4_K_M
OLLAMA_CONTEXT_LENGTH=196608 ollama serve      # if Ollama already runs as a service, set the variable there
```

**2. Install**, from the repo root. Set the Ollama address in [`../harnesses/models.toml`](../harnesses/models.toml)
(the `url` of the current host) or export `LOCAL_BASE` and `LOCAL_MODEL` first. Safe to rerun:

```bash
./install.sh
```

It checks that Ollama serves the model, registers the `ask_local` tool, and adds the "Local Qwen" rule (with your
paths filled in) to `~/.claude/CLAUDE.md`, or updates it if it is there. To change the address later:
`claude mcp remove local-delegate`, then rerun.

**To disable delegation:** `./install.sh --uninstall`, then restart Claude Code. It removes the `ask_local`
registration and the "Local Qwen" rule; rerun `./install.sh` to re-enable. It does not undo the rest of `--full`
(CLAUDE.md, agents, settings; `~/.claude/settings.json.bak` holds the original settings).

**3. Restart Claude Code and check:**

| Check | Expect |
|---|---|
| `claude mcp list` | `local-delegate` connected |
| ask: "use ask_local to summarize delegate/README.md in 5 bullets" | the tool runs, answer in seconds |
| any new task | Claude says in one line whether it delegates |
| `python3 delegate/eval/run.py run -n 1 --arms think --tasks new-duration --results /tmp/smoke.jsonl` (with the two variables exported; delete the file to rerun) | `score=2` or `score=1`: `implement.py` reaches the model and gets code back |

For the whole Claude setup of this repo (global instructions, subagents, settings), run `./install.sh --full`
instead; it overwrites `~/.claude/CLAUDE.md`.

### Other agents

- **`ask_local` only** (no code writing): paste [`CLAUDE.snippet.md`](CLAUDE.snippet.md) into the agent's rules
  instead of the rule above.
- **Zed:** merge [`zed.fragment.json`](zed.fragment.json) into `~/.config/zed/settings.json` (it is JSONC), editing
  the path and model. In the agent panel settings, look for a green dot beside `local-delegate`. If Zed's Claude
  agent does not show the tool, register it with the `claude mcp add` command above.
- Any MCP client that can launch a stdio server works. Only Ollama's native `/api/chat` is supported.

## See what it saved

These cover `ask_local` calls only. `implement.py` has its own log (below).

```bash
python3 report.py                 # totals in the terminal;  --days 7 for a week
python3 console.py                # live page at http://localhost:8001  (--port, --host)
```

For a dollar estimate set your real Claude prices (per million tokens) before running either:
`CLAUDE_IN_PER_MTOK=3 CLAUDE_OUT_PER_MTOK=15`. Figures are estimates: they assume the agent would otherwise have
read the same material once, and they exclude the tool definition the agent carries each turn (~250 tokens).
The console has no login; keep it on `127.0.0.1` unless you trust your network.

## Configuration

Set these in the MCP server's environment (the `-e` flags of `claude mcp add`, or `env` in `zed.fragment.json`).

| Variable | Default | Meaning |
|---|---|---|
| `LOCAL_BASE` | `http://127.0.0.1:11434` | Ollama address. A trailing `/v1` is ignored. |
| `LOCAL_MODEL` | none, **required** | Model tag to use. |
| `DELEGATE_LOG` | `~/.local/state/local-delegate/calls.jsonl` | Where calls are recorded. |
| `DELEGATE_TIMEOUT` | `300` | Seconds to wait for the model. |

The tool takes `task`, optional `paths` and `text`, `max_tokens` (default 700, max 4000) and `think`.
Line numbers are added to files so the model can answer "which lines" questions.

## Safety

For `ask_local`; `implement.py` risks are listed in [its section](#implement-let-the-local-model-write-code-with-a-test-as-the-judge-implementpy).

- Read-only. Paths under `.ssh`, `.gnupg`, `.aws`, `.kube`, `.docker`, `.env*`, private keys, `.pem`/`.key` files and common credential files
  (`.netrc`, `.git-credentials`, `.npmrc`, `~/.claude.json`, gcloud and gh config) are refused. It is a deny list, not a guarantee.
- Files over 256 KB, binary files, and material over ~120k tokens (about 360 KB of text) are refused with a clear error.
- If Ollama is down or `LOCAL_MODEL` is unset, the tool returns an error and the agent does the job itself.
- The model's answer is untrusted text. The agent is told to check it; do not let it drive destructive actions.

## Limits (measured, not hoped)

- **It is not free of overhead.** The tool definition costs the agent about 250 tokens per turn while enabled.
  It pays off for real bulk work (large files, logs, diffs), not small files.
- **Context size comes from the Ollama server.** `ask_local` does not set it, and Ollama silently truncates what
  does not fit. Run the server with a large `OLLAMA_CONTEXT_LENGTH` (navigator: 196608).
- **The local model is weaker.** It summarized and reformatted well, and answered a "which lines mention X"
  question exactly, but it listed duplicates when asked for "distinct" values. Give it mechanical, easily
  checked jobs.
- **Asking it to abstain backfires.** An "answer only if confident" rule made the test model refuse whenever a
  document contained any contradiction. It now always answers and adds a `NOTE:` line for gaps or ambiguity.
- The agent may forget to delegate or delegate too much. The rule file is a nudge, not a guarantee. The log
  and console show whether it is actually being used.
- Calls run one at a time. The first call after the model has been idle loads it into memory (a few seconds).

## Files

| File | Purpose |
|---|---|
| `server.py` | The MCP server and the `ask_local` tool. |
| `CLAUDE.snippet.md` | The rule that tells the agent when to delegate. |
| `zed.fragment.json` | Zed registration. |
| `stats.py`, `report.py`, `console.py`, `console.html` | Log reading, terminal report, live console. |
| `implement.py`, `implement-rules.md`, `TASK-TEMPLATE.md` | The implement loop, the worker's rules and the task format. |
| `test_server.py`, `test_stats.py`, `test_implement.py` | Tests, using a fake Ollama. |
| `WORKFLOW.md`, `EXPERIMENT.md`, `IMPROVEMENTS.md`, `bench/` | Method, measurements and log. |
| [`eval/`](eval/README.md) | Free qwen-only suite comparing ways of getting better code from it. |

## Test

```bash
cd delegate    # from the repo root
python3 -m unittest test_server test_stats test_implement -v
```

## Implement: let the local model write code, with a test as the judge (`implement.py`)

`server.py` reads and answers; `implement.py` writes. You give it a task file (goal, files to read, the files it may change,
a one-line shape hint, and a shell command that exits 0 when done). It asks the local model for edits, applies them only to
the allowed files, runs your command, and runs at most 2 rounds in total (`--rounds`), feeding the failure back between them. It never commits.

When to use it: a failing test or exact command written first, every requirement written as an exact constraint,
every file that changes named, and about 20+ lines of implementation. Otherwise write it yourself.
The check must cover every stated requirement, including bad inputs. A whole feature goes as one task, even across
~10 files of a ~1,400-line project; do not split it ([ladder](eval/README.md#complexity-ladder-2026-12-07-multipy-on-tasks-ladder)).
Keep yourself: one dense rewrite of a single file with many interacting behaviours (1/3 on a real commit), and
intricate number or text formats. Migrations that rewrite stored data and stateful behaviour across modules
(retries, ordering) only with every rule as an exact constraint and a test per case (then 3/3; otherwise the model
mostly failed them, [eval](eval/README.md)).
It thinks at `low` by default.

```bash
export LOCAL_BASE=http://localhost:11434 LOCAL_MODEL=<your-model>
python3 implement.py path/to/TASK.md --repo . --in-place     # or omit --in-place to work in a git worktree (--cleanup removes it)
```

Behavior:

- A reply applies fully or not at all.
- Under a glob in "May change", tests, check scripts, build config and files named by "Done when" are refused.
  Naming a file exactly in "May change" allows it. `.git` is never writable.
- On failure, `--in-place` restores what the run changed (not your edits; a file changed by someone else meanwhile is
  left and listed). A worktree run keeps its changes there and lists them. The diff file keeps the attempt either way.
- Ollama errors and check timeouts end in a logged FAIL.

Watch for:

- The worktree is cut from `HEAD`: an uncommitted test or input is not in it.
- `LOCAL_BASE`/`LOCAL_MODEL` set for the MCP server are not set in your shell.
- A run can take over 10 minutes: run it in the background.
- "Done when" runs the model's code **unsandboxed** on your machine.
- **A PASS is not proof.** The model has faked an unsatisfiable check (custom `__eq__`). Read the diff.

- Task format: [`TASK-TEMPLATE.md`](TASK-TEMPLATE.md). Rules the worker follows: [`implement-rules.md`](implement-rules.md).
- Log: `~/.local/state/local-delegate/implement.jsonl` (rounds, tokens, seconds). Optional: `IMPLEMENT_NUM_CTX` (default 196608), `IMPLEMENT_MAX_PROMPT_TOKENS` (90000), `IMPLEMENT_CHECK_TIMEOUT` (600 seconds), `IMPLEMENT_THINK` (low), `IMPLEMENT_NUM_PREDICT` (-1, no output cap), `IMPLEMENT_LOG` (moves the log).
- How we use it with Claude, the routing rule and the improvement loop: [`WORKFLOW.md`](WORKFLOW.md).
- Measured savings (Claude alone vs Claude + local model, same tasks): [`EXPERIMENT.md`](EXPERIMENT.md), harness in [`bench/`](bench/), running notes in [`IMPROVEMENTS.md`](IMPROVEMENTS.md).
