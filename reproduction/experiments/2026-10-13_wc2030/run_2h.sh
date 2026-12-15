#!/bin/zsh
# Run hypothetical 2030 with a 2-hour budget (default 7200 seconds) for the baseline (the paper's formulation with CP-SAT) and the proposed method (DRS: LP ranking -> S configuration).
# Instance x seed pairs in priority order, serially, 10 workers. One pair = baseline 2 hours -> proposed 2 hours.
# Pairs that would not finish by the deadline (default 2026-10-15 09:00) are not started. Placing results/long7200/STOP stops from the next pair.
#   nohup ./run_2h.sh > results/long7200/run.log 2>&1 &
# The proposed method's settings are the same as the 2-hour comparison on past tournaments (../2026-10-04_past_cups/), except topk 20 -> 30 (the conclusion of that README: to catch #110 of 2014)
cd "$(dirname "$0")"
PY=../../.venv/bin/python
T=${T:-7200}
OUT=results/long${T}
DEADLINE=${DEADLINE:-"2026-10-15 09:00:00"}
mkdir -p $OUT
dl=$(date -j -f "%Y-%m-%d %H:%M:%S" "$DEADLINE" +%s)
JOBS=(wc2030:1 wc2030_64:1 wc2030:2 wc2030_64:2 wc2030:3 wc2030_64:3 wc2030_18:1)
for job in $JOBS; do
  inst=${job%%:*}; s=${job##*:}
  if [[ -f $OUT/STOP ]]; then echo "=== $(date '+%F %T') STOP found, stopping"; break; fi
  now=$(date +%s); need=$(( 2 * T + 600 ))
  if (( now + need > dl )); then echo "=== $(date '+%F %T') $inst s$s would not finish by the deadline $DEADLINE, not starting"; break; fi
  if [[ -f $OUT/baseline_${inst}_s$s.json ]]; then
    echo "=== skip baseline $inst s$s (done)"
  else
    echo "=== $(date '+%F %T') baseline $inst s$s"
    $PY baseline.py --instance instances/$inst.json --tl $T --workers 10 --seed $s --out $OUT/baseline_${inst}_s$s.json
  fi
  if [[ -f $OUT/system_v4_${inst}_s$s.json ]]; then
    echo "=== skip system $inst s$s (done)"
  else
    echo "=== $(date '+%F %T') system $inst s$s"
    $PY system.py --instance instances/$inst.json --budget $T --workers 10 --procs 8 --no-class --rank lp \
        --topk 30 --screen-tl 90 --focus 5 --focus-keep 2 --focus-tl 180 --no-hint --seed-base $(( (s - 1) * 10000 )) \
        --out $OUT/system_v4_${inst}_s$s.json
  fi
done
echo "=== $(date '+%F %T') done"
