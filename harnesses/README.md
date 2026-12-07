# harnesses

Config for each tool I drive models from, plus one source of truth they're all
checked against.

| | |
|---|---|
| [`models.toml`](models.toml) | Which hosts and models exist, and which harness targets what. Edit this first. |
| [`status.py`](status.py) | Read-only drift report: what each harness *actually* points at vs. what it should. |
| [`style.md`](style.md) | The response-style doctrine. One copy, rendered per harness. |
| [`evidence/`](evidence/) | The measurements the rules and default model rest on. |
| [`claude/`](claude/) | Claude Code — `~/.claude/`. Instructions (including delegation to local qwen), subagents and token-saving settings. |
| [`zed/`](zed/) | Zed — `~/.config/zed/`. Local qwen, steered by the rules template. |
| [`antigravity/`](antigravity/) | **Future project, untested.** Antigravity in Zed (`antigravity-acp`) — `~/.gemini/`. Instructions, `flash`/`flash_lite` subagents, optional local Qwen MCP. |

`status.py` never writes a config. Each harness directory holds fragments and templates,
installed by the commands in its README, and `status.py` tells you when they have gone stale.
Merging fragments (not replacing files) is deliberate: these files accumulate settings that have nothing to do
with model routing, and a generator that owns the whole file would eat them.

## Check state

```sh
python3 status.py
```

Exits non-zero on drift, so it works in a loop. It probes the Ollama hosts,
scans the Zed config for hosts and model tags, diffs the installed instruction files
(`~/.config/zed/AGENTS.md`, `~/.claude/CLAUDE.md`) and Claude agents against
their templates, and checks the Claude settings. It does not
check Claude Code's MCP registration (use `claude mcp get local-delegate`) or other Zed settings.

## Layout

```
models.toml    source of truth — hosts, models, per-harness targets
status.py      drift report (read-only)
style.md       shared response-style rules
<harness>/
  README.md              what this harness is, how it's wired, how to install
  *.fragment.json        config to merge into the live file
  *.template             instruction files to copy whole
```

## How the pieces relate

Local qwen is served from navigator by plain Ollama; this directory is only about the *clients*. Why that
default and why the rules are shaped this way is in [`evidence/`](evidence/).

```
navigator  Ollama serves qwen3.8:27b-mtp-q4_K_M on the LAN
  ├─ Zed agent                      the main model
  ├─ ask_local (../delegate)        reads bulk material for Claude Code
  └─ implement.py (../delegate)     writes code against a test for Claude Code
```
