# antigravity

> **Future project.** The current focus is Claude. This config is kept as a starting point; it is untested and
> `status.py` does not check it.

Antigravity as Zed's external agent (`antigravity-acp`), `~/.gemini/`. The `agy` CLI is not used. Response style, cheap-tier
utility subagents (`flash` / `flash_lite`), and optional local Qwen delegation.

| Here | Installs to |
|---|---|
| `GEMINI.md.template` | `~/.gemini/GEMINI.md` |
| `mcp_config.fragment.json` | merge into `~/.gemini/config/mcp_config.json` (optional) |

## Quick setup

First add the agent in Zed: command palette → `zed: acp registry` → install Antigravity, then sign in
from a new agent thread. `~/.config/zed/settings.json` then has `agent_servers.antigravity-acp`.

Run from the repo root. Overwrites `~/.gemini/GEMINI.md`.

```sh
mkdir -p ~/.gemini
cp harnesses/antigravity/GEMINI.md.template ~/.gemini/GEMINI.md
```

### Optional: local Qwen delegation (`ask_local`)

Requires `jq`, Python 3, `navigator` reachable, and [`delegate/server.py`](../../delegate/server.py).
Skip this if you don't want the ~250 tok/turn `ask_local` tool schema overhead on every
session.

```sh
mkdir -p ~/.gemini/config
[ -s ~/.gemini/config/mcp_config.json ] || echo '{"mcpServers":{}}' > ~/.gemini/config/mcp_config.json
[ -f ~/.gemini/config/mcp_config.json.bak ] || cp ~/.gemini/config/mcp_config.json ~/.gemini/config/mcp_config.json.bak
jq -s --arg srv "$PWD/delegate/server.py" \
  '(.[0] * .[1]) | .mcpServers["local-delegate"].args = [$srv]' \
  ~/.gemini/config/mcp_config.json harnesses/antigravity/mcp_config.fragment.json \
  > ~/.gemini/config/mcp_config.json.new \
  && mv ~/.gemini/config/mcp_config.json.new ~/.gemini/config/mcp_config.json
```

Start a new Antigravity thread in Zed afterwards.

## Notes

- **Large-model rules, not Zed loop control:** `GEMINI.md.template` renders
  `../style.md` (same family as `claude/CLAUDE.md.template`). Do not copy
  `zed/AGENTS.md.template`'s 3-cycle pause cap here.
- **Explicit `flash` / `flash_lite` authorization:** Antigravity's default prompt forbids
  switching subagents away from `inherit` without user authorization. `GEMINI.md.template`
  grants that authorization specifically for `scout`, `runner`, and `distill`.
- **Workspace access:** Antigravity's ACP pre-tool hook restricts file writes to active
  workspaces and `~/.gemini/antigravity-acp`, `~/.gemini/config/skills`, etc. — so
  installing to `~/.gemini/GEMINI.md` and `~/.gemini/config/mcp_config.json` is run
  manually from your shell, matching the rest of `harnesses/`.
