#!/bin/bash
# Repo-fix v2 (harder: 12 modules, 7 broken, multi-bug units), 40 seeds, on the finalists. Rerun on new candidates by editing the list.
# One model per invocation (one load each); resumable. Results: ../../delegate/eval/results-repofix2/results.jsonl
cd "$(dirname "$0")/../../delegate/eval" || exit 1
export STRESS_TEMPERATURE=default STRESS_MAX_OUTPUT=60000 STRESS_TIMEOUT=3600
for spec in \
  "qwen4u=qwen4-unsloth:ud-q4_K_M@xhigh" \
  "q4stock-xhigh=qwen4:35b-a3b-q4_K_M@xhigh" \
  "qwen38=qwen3.8:27b-mtp-q4_K_M@true"; do
  echo "$(date '+%F %T') repofix2: $spec"
  STRESS_MODELS="$spec" python3 repofix2.py run -n 40 > /dev/null 2>&1
done
python3 repofix2.py report > results-repofix2/report.txt
echo "$(date '+%F %T') repofix2 done, results-repofix2/report.txt"
