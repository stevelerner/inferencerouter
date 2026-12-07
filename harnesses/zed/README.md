# zed

`~/.config/zed/settings.json`. The qwen coding harness: local qwen as the primary agent model, steered by a rules
file.

## Wiring

| Provider | Points at | Used for |
|---|---|---|
| `ollama` | `192.168.68.71:11434`, Ollama directly, `qwen3.8:27b-mtp-q4_K_M` | default agent model |

The model is served straight from Ollama on navigator — no
broker in front of it. (A broker + a second, standalone llama.cpp server briefly sat in front of
this to run Q6_K+MTP; benchmarked against this plain config in
[`../evidence/q4-vs-q6-results.md`](../evidence/q4-vs-q6-results.md), found no quality
edge and was slower, and was retired (removed from this repo; last present at commit `13c4178`).)

## Install

Quick version (run from the `ai` repo root; step 2 is by hand because Zed's settings are JSONC):

1. On navigator: `ollama pull qwen3.8:27b-mtp-q4_K_M`.
2. In Zed's `settings.json`: merge [`settings.fragment.json`](settings.fragment.json) into `language_models`, and add
   the `agent` block below.
3. Rules: `mkdir -p ~/.config/zed && cp harnesses/zed/AGENTS.md.template ~/.config/zed/AGENTS.md`
4. Check: `python3 harnesses/status.py` shows the `ZED ...` entries matching.

Details:

Merge [`settings.fragment.json`](settings.fragment.json) into the
`language_models` block by hand. It's a fragment of JSONC — trailing commas
and comments intact, because that's what Zed accepts and what the live file
already uses. Don't run it through a strict JSON parser.

Also set the default model and turn the waiting notifications on:
```json
"agent": {
  "default_model": {
    "provider": "ollama",
    "model": "qwen3.8:27b-mtp-q4_K_M",
    "enable_thinking": true
  },
  "notify_when_agent_waiting": "primary_screen",
  "play_sound_when_agent_done": "always"
}
```

The notification settings are not cosmetic here. `AGENTS.md.template` asks the
model to stop and report at every step boundary, and Zed fires this
notification when the agent yields its turn — so it is the signal that a pause
happened. With `"never"` a pause is indistinguishable
from the model still working, which defeats the cadence the rules exist to
create.

The `max_tokens: 196608` figure is not arbitrary: it's the measured usable input
ceiling for this model family at this context configuration. See
[`../evidence/qwen3.8-27b-results.md`](../evidence/qwen3.8-27b-results.md).
Setting it higher risks the same model going non-resident / OOM as documented
there.

## Instructions

Copy [`AGENTS.md.template`](AGENTS.md.template) to `~/.config/zed/AGENTS.md`.
That's Zed's *personal* instructions file — it applies to every project you
open.

It is for Zed's own agent (Antigravity is a [future project](../antigravity/README.md)).

It holds the compressed form of [`../style.md`](../style.md), not the full text:
a 27B model degrades on long instruction blocks, so this template stays around
40 lines on purpose. Don't paste the long form in.

Per-project instructions override it on conflict. Zed takes the first match at
the project root, in this order:

```
.rules  .cursorrules  .windsurfrules  .clinerules
.github/copilot-instructions.md  AGENT.md  AGENTS.md  CLAUDE.md  GEMINI.md
```

Only the first is read — a repo with both `AGENTS.md` and `CLAUDE.md` gets the
former and silently ignores the latter.

One thing to know: `~/.config/zed/AGENTS.md` is a copy, not a symlink into this repo — the repo
lives on an external volume, and a dangling link would leave Zed with no
personal instructions and no error. `status.py` reports the drift instead.

## Verify

```sh
python3 ../status.py
```
