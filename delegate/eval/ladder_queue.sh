#!/bin/bash
# Queue ladder runs one after another (GPU is shared). Usage: ladder_queue.sh LOGNAME TASK [TASK ...]
cd "$(dirname "$0")" || exit 1
log=~/aider-bench-logs/$1.log; shift
exec 9>/tmp/ladder.lock
flock 9
./run_ladder.sh "$@" >> "$log" 2>&1
