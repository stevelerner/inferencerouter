# results.md — Qwen3.8-27B coding tuning, 2026-08-28

> Archived measurement. The scripts, raw runs and baseline it cites (`bench/`, `runs/`, `baseline.md`, etc.) were removed from this repo; last present at commit `13c4178`.

Measured on `navigator` (RTX 5090 32GB), Ollama 0.32.15,
`qwen3.8:27b-mtp-q4_K_M`. Baseline in `baseline.md`. Harness: `bench/`.

---

## 1. Context length — and a correction

Zed's `max_tokens` is sent straight through as Ollama's `num_ctx`, and a
per-request `num_ctx` **overrides** `OLLAMA_NUM_CTX` (verified: env 131072 +
request 65536 → server ran `-c 65536`). So the editor, not the server env, sets
the window.

**The as-found 196608 was not the bug. Sharing the card was.**

My first conclusion here was that 196608 was too large and 131072 was the fix —
that was measured while ComfyUI held ~500 MB on the same GPU. With the card
dedicated, 196608 loads **100% on GPU** and the picture reverses:

| num_ctx | placement | VRAM at load | headroom |
|---|---|---|---|
| 131072 | 100% GPU | 26998 MiB | 5609 MiB |
| 163840 | 100% GPU | 29206 MiB | 3401 MiB |
| **196608** | **100% GPU** | 31478 MiB | 1129 MiB |
| 229376 | 23% CPU / 77% GPU | — | spills |

A larger window costs VRAM, **not speed**. Same 128740-token prompt through
both windows:

| num_ctx | prompt tokens | gen tok/s | VRAM |
|---|---|---|---|
| 131072 | 128740 | **118.3** | 26998 MiB |
| 196608 | 128740 | **118.3** | 31478 MiB |

Identical. Throughput tracks *how much context you actually use*, not how large
the window is — at 190621 tokens the same config gives 109.4 tok/s, which is
attention scaling, not a penalty for the bigger window.

Full-window stress at 196608: **190621 prompt tokens, needle at position 0
kept, 100% GPU, VRAM stable at 31478 MiB, 109.4 tok/s.**

**Applied: `max_tokens: 196608`** in `~/.config/zed/settings.json` — i.e. back
to the original value, now that it is correct. 190K usable input at no speed
cost.

The real lesson is the one the plan states but I initially mis-attributed: **any
CPU offload on a dense 27B model is catastrophic** (~63 tok/s spilled vs ~120
resident). What causes the offload matters less than detecting it. Check
`ollama ps` for `100% GPU` after *any* change to the window or to what else
runs on the card.

**Caveat on 196608:** 1129 MiB of headroom is thin. Anything else that touches
the GPU — ComfyUI, a desktop session, a second model — will push it into spill
and cost ~45% of throughput. On a shared card, use 131072 instead; it gives up
60K of context for 4.5 GB of margin and no speed difference.

## 2. Reasoning effort

**The plan's premise is wrong on this build.** Two corrections:

- `reasoning_effort` is **silently ignored** — top-level *and* inside
  `options`. A bogus value returns 200 with normal output. Only `think` is
  validated (`invalid think value: ... must be "high", "medium", "low",
  "max", true, or false`).
- The default is **`medium`, not `xhigh`**. Unset ≡ `think=true` ≡
  `think=medium`, byte-identical at fixed seed on both a trivial and a hard
  prompt. The `xhigh` preamble string does exist in the Ollama binary, but it
  is not what this tag resolves to.

Hard prompt (async-replication race, seed 42):

| think | think tok | out tok | gen t/s | wall |
|---|---|---|---|---|
| low | 875 | 778 | 120.6 | **14.0s** |
| default / medium | 2561 | 586 | 120.4 | 26.3s |
| high | 11357 | 292 | 102.2 | 114.1s |
| max | 11805 | 206 | 102.1 | 118.3s |

5-task coding bench (`bench/bench.py`, medians):

| think | pass | think tok | total wall |
|---|---|---|---|
| low | 10/10 | 724 | 10.4s |
| default | 10/10 | 726 | 8.4s |
| high | 5/5 | 2020 | 19.5s |

Reading:

- **`high`/`max` are unusable in an agent loop** — 4.3× the wall clock for no
  measurable gain. This is the one unambiguous "don't".
- On easy tasks the model **self-regulates**: `low` and `medium` spend the
  same ~725 thinking tokens. The level only bites on genuinely hard prompts,
  where `low` saves 66%.
- **These bench tasks are too easy to discriminate on quality** — everything
  passed at every level. Treat the pass column as a smoke test, not evidence
  that `low` is safe on hard work. Honest answer: unproven.

## 3. Over-engineering — the rules file beats the effort dial

Deliberately unconstrained prompt ("a Python helper to read a CSV of orders
and total the revenue column"), scoring invented scope (`__main__`, demo
blocks, try/except, pandas):

| config | chars | lines | scope markers |
|---|---|---|---|
| no rules, `low` | 1234 | 47 | 3 — `__main__`, `except`, pandas |
| no rules, default | 2431 | 86 | 5 — adds demo block, try |
| **rules, `low`** | 647 | 29 | 1 — pandas |
| **rules, default** | **337** | **14** | **0** |

Unconstrained, the model writes 86 lines with a demo section and a pandas
dependency for something that needs `csv` and `sum`. The AGENTS.md rules block
cuts that to 14 lines and zero invented scope — an 86% reduction.

**The rules matter far more than the effort level for this failure mode**, and
note the direction: *with* rules, `medium` was tighter than `low` (14 lines vs
29). Lowering effort is not a substitute for telling it what not to do.

## 4. Already correct — no action

- **MTP is on by default.** Ollama auto-passes `--spec-type draft-mtp
  --spec-draft-n-max 4` for the `-mtp` tag. The plan's `-hfd Q4_0` draft-model
  recipe does not apply: MTP is in-weights, so no VRAM is spent on a draft
  model. Measured acceptance 0.38–0.86, tracking generation speed almost
  exactly — drafting misses during long reasoning stretches.
- **Flash attention is on** (`--flash-attn auto`).
- **Sampling already matches the model card's thinking profile** exactly
  (temp 1.0, top_p 0.95, top_k 20, min_p 0, presence 0, repeat 1.0). Zed does
  not override it.

## 5. Final configuration

Server (`/etc/systemd/system/ollama.service.d/override.conf`) — unchanged:

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0"
Environment="OLLAMA_KEEP_ALIVE=60m"
Environment="OLLAMA_NUM_CTX=196608"
Environment="OLLAMA_CONTEXT_LENGTH=196608"
```

Client (`~/.config/zed/settings.json`) — the one change that mattered:

```jsonc
{ "name": "qwen3.8:27b-mtp-q4_K_M", "max_tokens": 196608,
  "supports_tools": true, "supports_thinking": true,
  "supports_images": false, "keep_alive": "60m" }
```

Plus `AGENTS.md` at repo root.

## 6. What moved the needle

1. **Keeping the model 100% resident on GPU.** ~120 tok/s resident vs ~63 with
   even 8% on CPU. Everything else is second-order. Note the cause here was not
   the context setting — it was a ~500 MB image-generation service sharing the
   card. Detecting the spill matters more than knowing what caused it.
2. **AGENTS.md rules: 86% less output, zero invented scope.** Cheapest real
   quality change available.
3. **Avoiding `high`/`max` effort.** Not a speedup so much as a trap not to
   fall into: 4.3× wall clock for no measurable gain.

Did not move the needle: `reasoning_effort` (inert), MTP (already on), sampling
(already correct), `low` vs `medium` on easy tasks (self-regulating), and —
contrary to my first conclusion — **window size itself**, which costs VRAM but
not throughput at equal load.

**Where the local model still loses:** ~118 tok/s at 128K context is genuinely
good, and the 190K usable window is more than most sessions need. The honest
weakness is quality, not speed or capacity: the bench here is too easy to
separate `low` from `medium`, let alone this model from a hosted one, and the
one unconstrained prompt it faced produced a pandas dependency and a demo block
for a task needing `csv` and `sum`. Without AGENTS.md it invents scope
persistently. Treat the throughput numbers as settled and the quality question
as open.

## 7. Untested

- **KV cache quantization (`q8_0`)** — requires `sudo` on the box, not
  available in this session. At 196608 the model is already fully resident, so
  the payoff would be VRAM headroom (currently 1129 MiB), not more context.
  To try it: `sudo systemctl edit ollama`, add
  `Environment="OLLAMA_KV_CACHE_TYPE=q8_0"`, `daemon-reload`, restart.
- **Alternative quants** (Unsloth Dynamic V3.0, NVFP4) — multi-GB downloads to
  test a ~10% accuracy claim this bench cannot resolve. Needs a harder eval
  first.
- **Zed actually reading `AGENTS.md`** — partly closed. The *loading* path is
  confirmed against Zed 1.18 docs and `status.py`: `~/.config/zed/AGENTS.md` is
  personal instructions, loaded into every project; a project file overrides it
  on conflict, first match wins from `.rules` → `.cursorrules` →
  `.windsurfrules` → `.clinerules` → `.github/copilot-instructions.md` →
  `AGENT.md` → `AGENTS.md` → `CLAUDE.md` → `GEMINI.md`. Note ACP agent servers
  do *not* go through this loader.
  Still open: the 86% figure was measured by passing the block as a system
  prompt directly. It has not been re-measured end-to-end through Zed, and the
  installed template now carries loop-control rules that were never benched at
  all. Re-run §3 through Zed before citing the number for this path.
- **`think=low` as a default** — not wireable. Zed sends only
  `enable_thinking: true` (= medium), and `PARAMETER think low` is rejected
  (`unknown parameter 'think'`). Recommendation stands: leave it at medium.

---

## 8. Q6_K + MTP, 2026-09-12 — new default, replaces §1-7's model

**Update, 2026-09-13: reverted.** Benchmarked against §1-7's model
(`qwen3.8:27b-mtp-q4_K_M`) in `benchmarks/` (removed; see `evidence/q4-vs-q6-results.md`),
found no quality edge and was ~12-15% slower, so `qwen3.8:27b-mtp-q4_K_M` is
the default again. Rest of this section left as originally written, below.

Full setup and reproduction:
`../../../archive/q6-mtp-setup/README.md` (removed).
Summary of what's measured there (don't re-derive it here, this section is a
pointer plus the headline numbers):

- Served by a standalone llama.cpp server, not Ollama — `--spec-type
  draft-mtp`, `--ctx-size 196608`, q8_0 KV cache, flash attention, full GPU
  offload. Same 196608 context figure as the q4mtp config above; different
  serving path entirely.
- **Draft acceptance 76-81%** — real MTP engagement confirmed via the
  server's own draft-acceptance log line, not inferred from throughput.
- **~131-136 tok/s**, vs 180.7 tok/s for `qwen3.8:27b-mtp-q4_K_M` (§1-7's
  model) measured under the same fully-GPU-resident, no-CPU-offload
  condition, with the competing model unloaded from VRAM first for a fair
  comparison.
- **Untested: plain Q6_K (no MTP) standalone throughput.** The only
  Q6-without-MTP number on record is Ollama's `qwen3.8:27b-gguf-UD-Q6_K`
  competing for the same card via the broker, not an isolated measurement.
  Closing this gap, plus a real code-quality comparison (not just tok/s)
  across q6-plain / q6+MTP / q4+MTP, is the explicit job of
  `benchmarks/` (removed; see `evidence/q4-vs-q6-results.md`) — treat that as the
  answer once it exists, not this file.
- Two backends can't both be GPU-resident on a 32GB card — a standalone
  process outside Ollama's management doesn't get evicted by anything, and
  blocks *every* Ollama model, not just one. Fixed with a broker (proxy that
  evicts whichever backend the current request doesn't need); see
  `../../SETUP.md` (removed) §9.
