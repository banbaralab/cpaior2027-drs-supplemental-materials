#!/bin/sh
# On this Mac (M4, 10 cores), run the baseline and the proposed method at the same time for each instance (5 workers each, BUDGET seconds each).
# This gets results without waiting for the cluster (12 workers) to become free. Both get the same resources at the same time, so the comparison is fair.
#   cd experiments/2026-09-29_system_pw && nohup ./run_local.sh > results/local/run.log 2>&1 &
# Finished runs (results/local/<method>_<inst>.json exists) are skipped, so after stopping, rerunning continues where it left off.
cd "$(dirname "$0")"
PY=../../.venv/bin/python
BUDGET=${BUDGET:-7200}; WORKERS=${WORKERS:-5}; LAGR=${LAGR:-15}
OUT=results/local; mkdir -p $OUT
INSTS=${INSTS:-"real pw01_perm pw02_perm pw03_perm pw04_rand pw05_rand pw06_rand pw07_rand pw08_host pw09_host pw10_host"}
echo "=== start $(date '+%F %T') budget=$BUDGET workers=$WORKERS lagr=$LAGR ==="
for i in $INSTS; do
  b=$OUT/baseline_$i.json; s=$OUT/system_$i.json
  if [ -f "$b" ] && [ -f "$s" ]; then echo "skip $i"; continue; fi
  echo "--- $i $(date '+%T')"
  if [ ! -f "$b" ]; then
    $PY baseline.py --instance instances/$i.json --tl $BUDGET --workers $WORKERS --seed 1 --out $b > $OUT/baseline_$i.log 2>&1 &
    PB=$!
  fi
  if [ ! -f "$s" ]; then
    $PY system.py --instance instances/$i.json --budget $BUDGET --topk 20 --tl 180 --seeds 2 --workers $WORKERS \
      --lagr-tl $LAGR --procs $WORKERS --out $s > $OUT/system_$i.log 2>&1 &
    PS=$!
  fi
  wait
  echo "    baseline: $(tail -1 $OUT/baseline_$i.log 2>/dev/null)"
  echo "    system:   $(tail -1 $OUT/system_$i.log 2>/dev/null)"
done
echo "=== done $(date '+%F %T') ==="
