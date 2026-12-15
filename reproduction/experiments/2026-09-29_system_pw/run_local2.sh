#!/bin/sh
# For v2: on this Mac, run the baseline (if missing) and proposed v2 at the same time for each instance (WORKERS workers each, BUDGET seconds each).
#   cd experiments/2026-09-29_system_pw && nohup ./run_local2.sh > results/local_v2/run.log 2>&1 &
# Baseline goes to results/local/baseline_<inst>.json (shared with v1; not started if another process is running it); proposed v2 goes to results/local_v2/system_<inst>.json
cd "$(dirname "$0")"
PY=../../.venv/bin/python
BUDGET=${BUDGET:-7200}; WORKERS=${WORKERS:-5}
V2="--lagr-tl 5 --lagr-refine 60 --lagr-refine-tl 20 --topk 20 --screen-tl 90 --focus 5 --focus-keep 2 --focus-tl 300"
OUTB=results/local; OUTS=results/local_v2; mkdir -p $OUTB $OUTS
INSTS=${INSTS:-"real pw01_perm pw02_perm pw03_perm pw04_rand pw05_rand pw06_rand pw07_rand pw08_host pw09_host pw10_host"}
echo "=== start $(date '+%F %T') budget=$BUDGET workers=$WORKERS v2: $V2 ==="
for i in $INSTS; do
  b=$OUTB/baseline_$i.json; s=$OUTS/system_$i.json
  if [ -f "$b" ] && [ -f "$s" ]; then echo "skip $i"; continue; fi
  echo "--- $i $(date '+%T')"
  if [ ! -f "$b" ] && ! pgrep -f "baseline.py --instance instances/$i.json" >/dev/null; then
    $PY baseline.py --instance instances/$i.json --tl $BUDGET --workers $WORKERS --seed 1 --out $b > $OUTB/baseline_$i.log 2>&1 &
  fi
  if [ ! -f "$s" ]; then
    $PY system.py --instance instances/$i.json --budget $BUDGET --workers $WORKERS --procs $WORKERS $V2 --out $s > $OUTS/system_$i.log 2>&1 &
  fi
  wait
  echo "    baseline: $(tail -1 $OUTB/baseline_$i.log 2>/dev/null)"
  echo "    system v2: $(tail -1 $OUTS/system_$i.log 2>/dev/null)"
done
echo "=== done $(date '+%F %T') ==="
