#!/bin/bash
# Install local-model delegation for Claude Code. Safe to rerun.
#
#   ./install.sh          add delegation to your existing Claude setup:
#                         the ask_local MCP tool + the "Local Qwen" rule in ~/.claude/CLAUDE.md (added or updated)
#   ./install.sh --full   this repo's whole Claude setup: overwrites ~/.claude/CLAUDE.md and same-named agents,
#                         merges settings (needs jq; ~/.claude/settings.json.bak keeps the first original)
#   ./install.sh --uninstall   disable delegation: removes the ask_local MCP registration and the "Local Qwen"
#                         rule from ~/.claude/CLAUDE.md. Does not undo the rest of --full. Rerun ./install.sh to re-enable.
#
# The Ollama URL and model come from harnesses/models.toml; override with LOCAL_BASE / LOCAL_MODEL.
set -euo pipefail
cd "$(dirname "$0")"
REPO=$PWD
FULL=0
case "${1:-}" in
  "") ;;
  --full) FULL=1 ;;
  --uninstall)
    if command -v claude >/dev/null && claude mcp get local-delegate >/dev/null 2>&1; then
      claude mcp remove local-delegate -s user
      echo "ask_local: unregistered"
    else
      echo "ask_local: not registered"
    fi
    python3 - <<'EOF'
from pathlib import Path
target = Path.home() / ".claude" / "CLAUDE.md"
lines = target.read_text().splitlines(keepends=True) if target.exists() else []
start = next((i for i, l in enumerate(lines) if l.startswith("### Local Qwen")), None)
if start is None:
    print("rule: not in ~/.claude/CLAUDE.md")
else:
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    before, after = "".join(lines[:start]), "".join(lines[end:])
    if not after:  # the section was last: drop the blank lines install.sh put before it
        before = before.rstrip("\n") + "\n" if before.strip() else ""
    target.write_text(before + after)
    print("rule: removed from ~/.claude/CLAUDE.md")
EOF
    echo "Done. Restart Claude Code. Rerun ./install.sh to re-enable."
    exit 0 ;;
  *) sed -n '2,11p' "$0"; exit 2 ;;
esac

command -v claude >/dev/null || { echo "Claude Code (claude) is not installed"; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || { echo "needs Python 3.11+"; exit 1; }
eval "$(python3 harnesses/render.py --env)"
echo "Ollama: $LOCAL_BASE   model: $LOCAL_MODEL"
if curl -sf "$LOCAL_BASE/api/tags" | grep -q "\"$LOCAL_MODEL\""; then
  echo "  ok: Ollama is up and serves the model"
else
  echo "  WARNING: $LOCAL_BASE does not answer or does not serve $LOCAL_MODEL (installing anyway)"
fi

# 1. ask_local and implement.py reach the model through this MCP registration
if claude mcp get local-delegate >/dev/null 2>&1; then
  echo "ask_local: already registered (to change it: claude mcp remove local-delegate, then rerun)"
else
  claude mcp add local-delegate --scope user -e LOCAL_BASE="$LOCAL_BASE" -e LOCAL_MODEL="$LOCAL_MODEL" \
    -- python3 "$REPO/delegate/server.py"
  echo "ask_local: registered"
fi

mkdir -p ~/.claude
TEMPLATE=harnesses/claude/CLAUDE.md.template
if [ "$FULL" = 1 ]; then
  command -v jq >/dev/null || { echo "--full needs jq"; exit 1; }
  # 2. instructions and subagents
  python3 harnesses/render.py "$TEMPLATE" > ~/.claude/CLAUDE.md
  mkdir -p ~/.claude/agents && cp harnesses/claude/agents/*.md ~/.claude/agents/
  # 3. settings: merge (fragment wins on shared keys, deny lists are combined)
  [ -f ~/.claude/settings.json ] || echo '{}' > ~/.claude/settings.json
  [ -f ~/.claude/settings.json.bak ] || cp ~/.claude/settings.json ~/.claude/settings.json.bak
  jq -s '(.[0] * .[1]) + {deniedMcpServers: (map(.deniedMcpServers // []) | add | unique)}' \
    ~/.claude/settings.json harnesses/claude/settings.fragment.json > ~/.claude/settings.json.new \
    && mv ~/.claude/settings.json.new ~/.claude/settings.json
  echo "instructions, agents and settings: installed"
else
  # 2. the rule: replace an existing "### Local Qwen" section (up to the next "## " heading), or append one
  python3 harnesses/render.py "$TEMPLATE" --from "### Local Qwen" --to "## " > ~/.claude/.local-qwen.new
  python3 - <<'EOF'
from pathlib import Path
home = Path.home() / ".claude"
target, new = home / "CLAUDE.md", (home / ".local-qwen.new").read_text()
lines = target.read_text().splitlines(keepends=True) if target.exists() else []
start = next((i for i, l in enumerate(lines) if l.startswith("### Local Qwen")), None)
if start is None:
    text = "".join(lines) + ("\n" if lines else "") + new
    print("rule: appended to ~/.claude/CLAUDE.md")
else:
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    text = "".join(lines[:start]) + new + "".join(lines[end:])
    print("rule: updated in ~/.claude/CLAUDE.md")
target.write_text(text)
(home / ".local-qwen.new").unlink()
EOF
fi

echo "Done. Restart Claude Code, then run: claude mcp list   (local-delegate should be connected)"
