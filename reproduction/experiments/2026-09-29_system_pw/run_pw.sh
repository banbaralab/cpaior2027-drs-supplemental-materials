#!/bin/sh
# One HTCondor job. Arguments: instance method budget workers seed
#   method = baseline : the paper's formulation with CP-SAT for budget seconds
#   method = system   : the proposed method (class -> Lagrangian lower bound -> top K solved with S, 180 s x seeds) for budget seconds
# Results go to results_pw/<method>_<instance>.json (collected with transfer_output_files = results_pw on the submit side)
set -e
INST=$1; METHOD=$2; BUDGET=$3; WORKERS=$4; SEED=$5
PY=""
for c in "${PYTHON:-$(command -v python3)}"; do   # set PYTHON to the Python with OR-Tools
  if [ -x "$c" ] && "$c" -c "import ortools, numpy" 2>/dev/null; then PY="$c"; break; fi
done
echo "host=$(hostname) user=$(id -un) pwd=$(pwd)"
echo "instance=$INST method=$METHOD budget=$BUDGET workers=$WORKERS seed=$SEED"
[ -n "$PY" ] || { echo "ERROR: no python with ortools+numpy found" >&2; exit 127; }
"$PY" -c "import sys, platform, ortools, numpy; print('python', sys.version.split()[0], platform.machine(), 'ortools', ortools.__version__, 'numpy', numpy.__version__)"
mkdir -p results_pw
SUF=""; [ "$SEED" != "1" ] && SUF="_s$SEED"          # seeds other than 1 get the seed in the result name (for multiple baseline seeds)
if [ "$METHOD" = "baseline" ]; then
  "$PY" baseline.py --instance "instances/$INST.json" --tl "$BUDGET" --workers "$WORKERS" --seed "$SEED" \
    --out "results_pw/baseline_${INST}${SUF}.json" --log "results_pw/baseline_${INST}${SUF}.cplog"
elif [ "$METHOD" = "system_v4" ]; then
  # v4 (9/29 evening): screening 90 s x top 20 -> focus 180 s, no hints (5+2 schedules). Fastest of the 4 versions on real; beats the baseline on pw01 3x faster
  "$PY" system.py --instance "instances/$INST.json" --budget "$BUDGET" --workers "$WORKERS" --procs "$WORKERS" \
    --lagr-tl 10 --lagr-refine 60 --lagr-refine-tl 30 --topk 20 --screen-tl 90 --focus 5 --focus-keep 2 --focus-tl 180 --no-hint \
    --out "results_pw/system_v4_${INST}${SUF}.json"
elif [ "$METHOD" = "system" ]; then
  # v2 (9/29 midday): two-stage ranking (all for 10 s -> top 60 for 30 s), screening 90 s x top 20 -> focus 300 s (the Mac mini is about 1/3 the speed of the MacBook)
  "$PY" system.py --instance "instances/$INST.json" --budget "$BUDGET" --workers "$WORKERS" --procs "$WORKERS" \
    --lagr-tl 10 --lagr-refine 60 --lagr-refine-tl 30 --topk 20 --screen-tl 90 --focus 5 --focus-keep 2 --focus-tl 300 \
    --out "results_pw/system_${INST}.json"
else
  echo "ERROR: method must be baseline / system / system_v4" >&2; exit 2
fi
echo "done $METHOD $INST"
