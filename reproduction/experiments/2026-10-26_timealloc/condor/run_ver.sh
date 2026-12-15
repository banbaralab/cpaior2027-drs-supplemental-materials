#!/bin/sh
# One HTCondor job: run an older DRS version v1-v5 on one instance with one seed (same-condition comparison of v1-v7, #45). Arguments: VER INST SEED BUDGET
#   v6-rot1 and v7-stage2 were obtained with run_v7.sh (#44). 12 workers, procs 6 and seed offsets as in run_v7.sh
#   v1-v4 use 2026-10-13_wc2030/system.py (2026-09-29_system_pw/system.py generalized to any tournament; table objective). Gap classes are not used (see note below)
#     v1: Lagrangian lower bound (within gap class) -> top 20 at 180 s x 2 passes (up to 4 passes in 4 hours: --seeds 4)
#     v2: same bound -> screen the top 20 at 90 s -> focus on 5 + the 2 best by lower bound at 300 s, with hint
#     v3: as v2 with screening 60 s, focus 4 + 2 at 180 s, no hint
#     v4: column-generation LP lower bound (no classes) -> screen the top 30 at 90 s -> focus 5 + 2 at 180 s, no hint (v4 of the paper, same as run_2h.sh)
#   v5 uses 2026-10-26_timealloc/system10.py (descendant of system5) with --gap 0 --max-tie 0 --rotate 0: group-level model, LP top 100 x 60 s -> focus 5 x 180 s
set -e
VER=$1; INST=$2; SEED=$3; BUDGET=$4
PY=${PYTHON:-python3}   # set PYTHON to the Python of the cluster nodes
echo "host=$(hostname) user=$(id -un) pwd=$(pwd) ver=$VER inst=$INST seed=$SEED budget=$BUDGET"
tar xzf drs_code.tgz; tar xzf extra_code.tgz
mkdir -p pydeps results_ver && unzip -q -o highspy-*.whl -d pydeps
export PYTHONPATH="$(pwd)/pydeps"
"$PY" -c "import sys, platform, ortools, numpy, highspy; print('python', sys.version.split()[0], platform.machine(), 'ortools', ortools.__version__, 'highspy ok')"
case "$INST" in
  real) IP=2026-09-29_system_pw/instances/real.json ;;
  *)    IP=2026-10-13_wc2030/instances/$INST.json ;;
esac
SB=$(( (SEED - 1) * 10000 ))
OUT=results_ver/${VER}_${INST}_s${SEED}.json
LAGR="--rank lagr --lagr-tl 10 --lagr-refine 60 --lagr-refine-tl 30"
# Gap classes (only schedules minimizing sum|gap1-gap2|) are not used (decided 10/28: drop all gap rules; it is a rule for 2026 and collapses 360 schedules to 2 on wc2030_64). v1-v3 also use no classes on all instances
LAGR="$LAGR --no-class"
case "$VER" in
  v1) cd 2026-10-13_wc2030 && "$PY" system.py --instance "../$IP" --budget "$BUDGET" --workers 12 --procs 6 $LAGR --topk 20 --screen-tl 0 --tl 180 --seeds 4 --seed-base $SB --out "../$OUT" ;;
  v2) cd 2026-10-13_wc2030 && "$PY" system.py --instance "../$IP" --budget "$BUDGET" --workers 12 --procs 6 $LAGR --topk 20 --screen-tl 90 --focus 5 --focus-keep 2 --focus-tl 300 --seed-base $SB --out "../$OUT" ;;
  v3) cd 2026-10-13_wc2030 && "$PY" system.py --instance "../$IP" --budget "$BUDGET" --workers 12 --procs 6 $LAGR --topk 20 --screen-tl 60 --focus 4 --focus-keep 2 --focus-tl 180 --no-hint --seed-base $SB --out "../$OUT" ;;
  v4) cd 2026-10-13_wc2030 && "$PY" system.py --instance "../$IP" --budget "$BUDGET" --workers 12 --procs 6 --no-class --rank lp --topk 30 --screen-tl 90 --focus 5 --focus-keep 2 --focus-tl 180 --no-hint --seed-base $SB --out "../$OUT" ;;
  v5) "$PY" 2026-10-26_timealloc/system10.py --instance "$IP" --budget "$BUDGET" --workers 12 --procs 6 --model group --topk 100 --screen-tl 60 --screen-frac 0.85 --focus 5 --focus-tl 180 --focus-mode restart --gap 0 --max-tie 0 --rotate 0 --seed-base $SB --out "$OUT" ;;
  *)  echo "ERROR: VER must be v1-v5" >&2; exit 2 ;;
esac
echo "done $VER $INST s$SEED"
