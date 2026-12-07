# claude

Claude Code, `~/.claude/`. Instructions, subagents, settings that keep token use down, and delegation to local qwen.

| Here | Installs to |
|---|---|
| `CLAUDE.md.template` | `~/.claude/CLAUDE.md` |
| `agents/*.md` | `~/.claude/agents/` (Haiku `scout`, `runner`, `distill`) |
| `settings.fragment.json` | merge into `~/.claude/settings.json` |

## Quick setup

Needs Claude Code, `jq` and Python 3.11+. From the repo root:

```sh
./install.sh --full
```

It registers `ask_local`, renders `CLAUDE.md.template` into `~/.claude/CLAUDE.md` (overwriting it) with this repo's
path and the Ollama URL and model from [`../models.toml`](../models.toml) (or `LOCAL_BASE` / `LOCAL_MODEL`), copies the
agents, and merges the settings (the first original is kept as `~/.claude/settings.json.bak`). Without `--full` it only
adds delegation to your own setup. Restart Claude Code afterwards.

## Quick test

| Run | Expect |
|---|---|
| `python3 harnesses/status.py` | the `CLAUDE ...` entries match their templates and settings |
| `claude mcp list` | `local-delegate` connected; no Gmail, Calendar, Drive or Sheets |
| in a session: `/context` | memory file and agents listed |
| ask: "use scout to find where status.py checks templates" | a Haiku `scout` agent runs |
| ask: "use ask_local to summarize harnesses/evidence/qwen3.8-27b-results.md in 5 bullets" | the `local-delegate` tool runs (needs the Ollama host up) |
| any new task | Claude says in one line whether it delegates to qwen |

## Delegation to local qwen

The rule is the "Local Qwen" section of `CLAUDE.md.template`:

- Reading bulk material goes to `ask_local`.
- Code goes to [`implement.py`](../../delegate/README.md#implement-let-the-local-model-write-code-with-a-test-as-the-judge-implementpy)
  when a check can be written first, every requirement is an exact constraint, every file can be named and it is
  likely over 20 lines. A whole feature goes as one task, even across ~10 files; one dense rewrite of a single
  file stays with Claude.
- Claude reads the whole diff and re-runs the check: a PASS is not proof, and "Done when" runs qwen's code
  unsandboxed.

The template's `{{REPO}}`, `{{LOCAL_BASE}}` and `{{LOCAL_MODEL}}` are filled in at install time
([`../render.py`](../render.py)); `status.py` compares against the filled-in text.
[`CLAUDE.snippet.md`](../../delegate/CLAUDE.snippet.md) is not needed on top of it.

## What the settings do

- `model`, `effortLevel`: default to Sonnet at medium effort.
- `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`, `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`: no nested subagents, two at once.
- `deniedMcpServers`: do not load the Gmail, Calendar, Drive and Sheets connectors. To get one back, delete its line here and in `~/.claude/settings.json`.
- `BASH_MAX_OUTPUT_LENGTH` (characters, default 30000) and `MAX_MCP_OUTPUT_TOKENS` (tokens, default 25000):
  cap what one tool call can put into context. Raise them if output you need gets cut.
- `skillOverrides`: keeps rarely used skills (`find-skills`, Office files, Google Workspace, computer use) out of the
  model's list; typing `/<name>` still works. Delete a line in both files to get one back.

## Habits

- `/context` shows what is loaded. Check it after adding a connector, skill or MCP server.
- `/clear` between unrelated tasks.
- Pick the model at the start; switching mid-session loses the prompt cache.
- Give each active repo a short `CLAUDE.md`: layout, build and test commands.
