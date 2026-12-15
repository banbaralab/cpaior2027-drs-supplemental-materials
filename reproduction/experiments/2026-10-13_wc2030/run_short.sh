#!/bin/zsh
# Run hypothetical 2030 with a short budget (default 900 seconds) for the baseline (the paper's formulation with CP-SAT) and the proposed method (DRS: LP ranking -> S configuration). Serial, 10 workers
#   nohup ./run_short.sh > results/short900/run.log 2>&1 &
cd "$(dirname "$0")"
PY=../../.venv/bin/python
T=${T:-900}
OUT=results/short${T}
mkdir -p $OUT
for inst in ${INSTS:-wc2030 wc2030_64}; do
  echo "=== $(date '+%F %T') baseline $inst"
  $PY baseline.py --instance instances/$inst.json --tl $T --workers 10 --seed 1 --out $OUT/baseline_$inst.json
  echo "=== $(date '+%F %T') system $inst"
  $PY system.py --instance instances/$inst.json --budget $T --workers 10 --procs 8 --no-class --rank lp \
      --topk 15 --screen-tl 30 --focus 3 --focus-keep 1 --focus-tl 120 --no-hint --out $OUT/system_v4_$inst.json
done
echo "=== $(date '+%F %T') done"
