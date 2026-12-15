#!/bin/sh
# Run the baseline (Gurobi version) on 11 instances x 2 hours, serially on this Mac (the license is for this Mac only).
#   nohup ./run_grb.sh > results/grb/run.log 2>&1 &
# Stop: touch results/grb/STOP (cuts off the current instance, writes the JSON, and does not go on to the next)
# Resume: rm results/grb/STOP, then the same command. Finished instances (status other than RUNNING) are skipped.
#       Cut-off ones (INTERRUPTED) are skipped too, so delete their JSON to redo them.
# caffeinate prevents sleep (closing the lid makes it sleep, so keep it open).
cd "$(dirname "$0")"
PY=../../.venv/bin/python
OUT=results/grb
TL=${TL:-7200}
mkdir -p $OUT
for inst in real pw01_perm pw02_perm pw03_perm pw04_rand pw05_rand pw06_rand pw07_rand pw08_host pw09_host pw10_host; do
  if [ -f $OUT/STOP ]; then echo "STOP found, exiting $(date '+%F %T')"; exit 0; fi
  f=$OUT/baseline_grb_$inst.json
  if [ -f $f ] && ! grep -q '"status": "RUNNING"' $f; then echo "done: $inst"; continue; fi
  echo "=== $inst start $(date '+%F %T') ==="
  caffeinate -i -s $PY baseline_grb.py --instance instances/$inst.json --tl $TL --out $f --log $OUT/baseline_grb_$inst.log
  echo "=== $inst end $(date '+%F %T') exit=$? ==="
done
echo "all done $(date '+%F %T')"
