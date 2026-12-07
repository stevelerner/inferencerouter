# inferencerouter

A virtual inference router: Claude Code routes work to a local model (qwen on Ollama) by delegation, not through a proxy. No build step.

- `harnesses/`: per-tool config (`claude/`, `zed/`; `antigravity/` is a future project, don't test it). `models.toml` is the source of truth for hosts and models.
- Install: `./install.sh` (delegation) or `./install.sh --full`; templates use `{{REPO}}`/`{{LOCAL_BASE}}`/`{{LOCAL_MODEL}}`, filled by `harnesses/render.py`. Check drift: `python3 harnesses/status.py` (read-only).
- `harnesses/evidence/`: measurements behind the rules. `navigator-setup/`: the Ollama box.
- `delegate/bench/` calls paid Claude models (`bench.py run`); don't run it unasked.
- `delegate/`: the `ask_local` MCP server and local-model implement loop. Tests: `cd delegate && python3 -m unittest test_server test_stats test_implement`.
- `README.md` tells the story so far; add a row when something is learned.
