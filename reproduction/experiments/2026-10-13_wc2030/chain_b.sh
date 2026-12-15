#!/bin/zsh
# Continuation of run_short.sh (the wc2030 baseline): DRS (wc2030) -> LP ranking for the 64-team and 18-venue versions -> short comparison on the 64-team version -> ranking experiment with short-run CP-SAT lower bounds
#   nohup ./chain_b.sh > results/chain_b.log 2>&1 &
# (the first run at 10/13 21:28 crashed DRS because of the highspy -> ortools import order, so lp_lb.py was fixed and the chain was rebuilt from DRS)
cd "$(dirname "$0")"
PY=../../.venv/bin/python
PC=../2026-10-04_past_cups
T=${T:-900}
OUT=results/short${T}
if [[ -n "$WAIT_PID" ]]; then
  while kill -0 $WAIT_PID 2>/dev/null; do sleep 30; done
fi
echo "=== $(date '+%F %T') system wc2030"
$PY system.py --instance instances/wc2030.json --budget $T --workers 10 --procs 8 --no-class --rank lp \
    --topk 15 --screen-tl 30 --focus 3 --focus-keep 1 --focus-tl 120 --no-hint --out $OUT/system_v4_wc2030.json >> $OUT/run.log 2>&1
echo "=== $(date '+%F %T') LP ranking wc2030_64 / wc2030_18"
$PY lp_lb.py --instance instances/wc2030_64.json --patterns all --procs 8 --out results/rank/lp_wc2030_64.json > results/rank/lp_wc2030_64.log 2>&1
$PY lp_lb.py --instance instances/wc2030_18.json --patterns all --procs 8 --out results/rank/lp_wc2030_18.json > results/rank/lp_wc2030_18.log 2>&1
echo "=== $(date '+%F %T') short run wc2030_64"
INSTS=wc2030_64 ./run_short.sh > $OUT/run_64.log 2>&1
echo "=== $(date '+%F %T') CP-SAT 10 s bound ranking (r1set, 1 worker, 8 procs): wc2014, wc2018, real"
$PY bound_rank.py --instance $PC/instances/wc2014.json --tl 10 --procs 8 --out results/rank/cp10_wc2014.json > results/rank/cp10_wc2014.log 2>&1
$PY bound_rank.py --instance $PC/instances/wc2018.json --tl 10 --procs 8 --out results/rank/cp10_wc2018.json > results/rank/cp10_wc2018.log 2>&1
$PY bound_rank.py --instance ../2026-09-29_system_pw/instances/real.json --tl 10 --procs 8 --out results/rank/cp10_real.json > results/rank/cp10_real.log 2>&1
echo "=== $(date '+%F %T') done"
