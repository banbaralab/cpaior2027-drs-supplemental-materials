#!/bin/sh
# Run proposed v2 under the same conditions as the Gurobi baseline (run_grb.sh): the whole MacBook (M4, 10 cores) for one run,
# 2 hours per problem, serially. Gurobi used automatic threads (10), so the proposed method also uses 10 CP-SAT workers and 10 parallel ranking processes.
# Settings are the same as v2 on this Mac (run_local2.sh). Problems are the 4 that Gurobi finished (changeable via INSTS).
#   nohup ./run_sys_grbcond.sh > results/sys_grbcond/run.log 2>&1 &
# Stop: touch results/sys_grbcond/STOP (the current problem runs to the end; does not go on to the next)
# Resume: delete STOP and run the same command. Problems with a JSON are skipped.
# caffeinate prevents sleep (closing the lid makes it sleep, so keep it open).
cd "$(dirname "$0")"
PY=../../.venv/bin/python
OUT=results/sys_grbcond
BUDGET=${BUDGET:-7200}; WORKERS=${WORKERS:-10}
V2="--lagr-tl 5 --lagr-refine 60 --lagr-refine-tl 20 --topk 20 --screen-tl 90 --focus 5 --focus-keep 2 --focus-tl 300"
INSTS=${INSTS:-"real pw01_perm pw02_perm pw03_perm"}
mkdir -p $OUT
echo "=== start $(date '+%F %T') budget=$BUDGET workers=$WORKERS v2: $V2 ==="
for inst in $INSTS; do
  if [ -f $OUT/STOP ]; then echo "STOP found, exiting $(date '+%F %T')"; exit 0; fi
  f=$OUT/system_$inst.json
  if [ -f $f ]; then echo "done: $inst"; continue; fi
  echo "=== $inst start $(date '+%F %T') ==="
  caffeinate -i -s $PY system.py --instance instances/$inst.json --budget $BUDGET --workers $WORKERS --procs $WORKERS \
    $V2 --out $f > $OUT/system_$inst.log 2>&1
  echo "=== $inst end $(date '+%F %T') exit=$? ==="
  echo "    $(tail -1 $OUT/system_$inst.log)"
done
echo "all done $(date '+%F %T')"
