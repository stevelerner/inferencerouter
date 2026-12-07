#!/usr/bin/env bash
# Coding benchmark, qwen3.8 vs qwen4. Results: harnesses/evidence/qwen4-vs-qwen3.8-results.md. Resumes if interrupted. Local models only.
# Runs model-written code UNSANDBOXED.
set -euo pipefail
cd "$(dirname "$0")/../delegate/eval"

export LOCAL_BASE=http://127.0.0.1:11434 IMPLEMENT_NUM_CTX=196608
OUT=results-qwen4bench
ROUNDS=${ROUNDS:-5}
HARD="booking env-parse job-retries json-migrate money new-duration rate-limiter signup soft-delete
      sqlite-migrate sqlite-split suspend-member tenant-isolation"
UNLISTED="rename-setting user-not-found"       # the spec does not name the files, so only the agent loop gets them
STAGES="oneshot agent default"

stage_args() {
  case $1 in
    oneshot) echo --arms think think-full --tasks $HARD ;;
    agent)   echo --arms agent-think --tasks $HARD $UNLISTED ;;
    default) echo --arms think-default --tasks $HARD ;;
  esac
}

unload() { ollama ps | awk 'NR>1 {print $1}' | while read -r m; do ollama stop "$m" >/dev/null 2>&1; done; sleep 5; }

gpu_must_be_free() {
  local apps
  apps=$(nvidia-smi --query-compute-apps=name,used_memory --format=csv,noheader)
  [ -z "$apps" ] || { echo "GPU is in use, stopping: $apps" >&2; exit 1; }
}

mkdir -p "$OUT"
ollama --version | tee -a "$OUT/session.log"
python3 run.py check
for n in $(seq 1 "$ROUNDS"); do
  for stage in $STAGES; do
    for pair in qwen38=qwen3.8:27b-mtp-q4_K_M qwen4=qwen4:35b-a3b-q4_K_M; do
      unload; gpu_must_be_free
      echo "== round $n, $stage, ${pair%%=*}  $(date '+%F %T')" | tee -a "$OUT/session.log"
      LOCAL_MODEL=${pair#*=} python3 run.py run -n "$n" $(stage_args "$stage") --results "$OUT/$stage-${pair%%=*}.jsonl"
      ollama ps | tee -a "$OUT/session.log"
    done
  done
done
unload
for stage in $STAGES; do
  for m in qwen38 qwen4; do
    [ -f "$OUT/$stage-$m.jsonl" ] || continue
    echo; echo "== $stage $m"
    python3 run.py report $(stage_args "$stage" | sed 's/.*--tasks/--tasks/') --results "$OUT/$stage-$m.jsonl"
  done
done 2>&1 | tee "$OUT/report.txt"
