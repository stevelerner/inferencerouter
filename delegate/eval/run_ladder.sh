#!/bin/bash
# Complexity ladder: one-big-spec arm only, 3 reps, resumable. Usage: run_ladder.sh TASK [TASK ...]
# Three passes so a later pass redoes runs dropped for infrastructure errors (Ollama HTTP 500).
cd "$(dirname "$0")" || exit 1
export LOCAL_BASE=http://127.0.0.1:11434 LOCAL_MODEL=qwen3.8:27b-mtp-q4_K_M MULTI_TASKS=tasks-ladder MULTI_OUT=results-ladder
echo "$(date '+%F %T') run_ladder: $*"
for pass in 1 2 3; do python3 multi.py run -n 3 --arms big --tasks "$@"; done
echo "$(date '+%F %T') run_ladder: done $*"
