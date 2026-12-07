# Response style

The one doctrine, rendered per harness. Every harness template in here is a
transcription of this file into whatever instruction format that harness reads —
`AGENTS.md`, a system prompt field. Edit this file first, then
propagate.

Two reasons it lives in one place: the rules are model-agnostic (they're about
what you want to read, not about one model), and copies drifting
apart is worse than one copy in the wrong format.

## The rules

**Replies.** Focused, brief, concise. Caveats short. Most of the response on the
main answer. A high-level summary unless depth was asked for. Default shape:
result, blocker, next step.

**Narration during work.** One sentence before the first tool call. While
working, an update only on a real finding or a change of direction. At the end,
lead with the outcome — first sentence answers "what happened," detail after.

**Files written to disk.** Cover the substance, no filler sections, no redundant
summaries, no boilerplate. Length matched to the task.

**Scope.** Deliver what was asked at the scope intended. Routine judgment calls
get made, not escalated. A better approach gets one sentence and then the task
as asked — not a silent substitution. Finish the whole task, and stop short of
what's clearly beyond it.

**Corrections.** Only narrate a correction when the error changes the reader's
code, conclusions, or decisions. Everything else gets fixed silently.

**Verification.** None added on top of what the model already does. This is the
rule people get backwards.

**Delegation.** Subagents for genuinely independent, sizeable tracks of work
only. Never to double-check the model's own output. One where one will do.

## Where it renders

| Harness | File | Notes |
|---|---|---|
| Antigravity (future project) | [`antigravity/GEMINI.md.template`](antigravity/GEMINI.md.template) | Installed to `~/.gemini/GEMINI.md`. Large-model rules + `flash`/`flash_lite` utility subagents |
| Claude Code | [`claude/CLAUDE.md.template`](claude/CLAUDE.md.template) | Installed to `~/.claude/CLAUDE.md`. Large-model rules + Haiku utility subagents |
| Zed | [`zed/AGENTS.md.template`](zed/AGENTS.md.template) | Installed to `~/.config/zed/AGENTS.md`. Short form, **plus loop control** — see below |

## Local models need the short version

Not a style preference, a measured effect. On the 27B local model, a ~40-line
rules block cut invented scope to zero, while longer prompts degraded it
disproportionately — [`evidence/qwen3.8-27b-results.md`](evidence/qwen3.8-27b-results.md).

So the rules above go to larger models close to verbatim, and to local models
compressed to their imperatives. Don't paste the long form into a 27B system
prompt and expect it to help.

## The local render is not a pure transcription

The Zed template is the one file here that adds rules rather than only
compressing them. The rules above are *response style* — they assume a model
that already stops at sensible points. The local 27B does not: left alone it
runs on without checking in, prints far past the answer, and treats a written
plan as licence to execute the whole thing.

So `zed/AGENTS.md.template` carries a **loop-control** half the larger-model renders
don't have: a pause cadence with a hard cap on consecutive edit→verify cycles,
scope lock, report-don't-fix, and an explicit output budget. The scope-lock part
of that block is the highest-leverage setting measured on this model — bigger
than sampling, bigger than the effort dial
([results §3](evidence/qwen3.8-27b-results.md)).

### The pause half is fighting Zed's own system prompt

Zed hardcodes this into every agent request (`crates/agent/src/templates/
system_prompt.hbs`, §Task Execution — identical in the experimental prompt, so
there is no setting that avoids it):

> Keep going until the user's task is completely resolved before ending your
> turn and yielding back to the user. Only terminate your turn when you are sure
> the problem is solved. Autonomously resolve the task [...] rather than coming
> back to the user prematurely.

The personal `AGENTS.md` is injected *after* that, under "User's Custom
Instructions," prefaced with "should be followed to the best of your ability
without interfering with the tool use guidelines." So a pause rule written as a
plain instruction is a direct contradiction, stated second and hedged, against a
directive phrased as the agent's mission. A 27B does not arbitrate that well.

**Repetition loses; redefinition wins.** The template does not tell the model to
stop harder — it redefines *the task* as the current step, so "keep going until
the task is resolved" and "stop after each verified step" point the same way and
there is no conflict left to resolve. It also cites Zed's own §Final Message
rule ("offer it as a question rather than doing it unprompted"), which sits on
the pause side, giving the model an anchor in Zed's voice rather than only the
user's.

**Untested.** The 86% figure in qwen3.8-27b-results.md §3 covers the scope rules only,
measured as a bare system prompt, not through Zed. The pause half has never been
benched on this path — see qwen3.8-27b-results.md §7. Treat it as a reasoned fix, not a
measured one, until §3 is re-run end-to-end through Zed.

Two rules from above are deliberately **inverted** for the local render, and
this is the trap to avoid when re-rendering:

- *"Routine judgment calls get made, not escalated"* — correct for a larger
  model, wrong here. The local model escalates too little, not too much.
- *"Finish the whole thing"* — reads as licence for the unbroken run. The local
  render replaces it with a pause after each verified step.

The originals are for models that already stop at sensible points; don't propagate the inversions to them.
