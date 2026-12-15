#!/bin/sh
# One HTCondor job: run the baseline (the existing model solved directly by CP-SAT) on one instance with one seed. Arguments: INST SEED BUDGET
#   Same nodes and same number of workers (12) as the 4-hour DRS comparison (run_v7.sh). The model is 2026-10-13_wc2030/baseline.py (identical to the original formulation for 2026)
set -e
INST=$1; SEED=$2; BUDGET=$3
PY=${PYTHON:-python3}   # set PYTHON to the Python of the cluster nodes
echo "host=$(hostname) user=$(id -un) pwd=$(pwd) baseline inst=$INST seed=$SEED budget=$BUDGET"
tar xzf drs_code.tgz; tar xzf base_code.tgz   # base_code.tgz = 2026-10-13_wc2030/baseline.py (not in drs_code.tgz)
mkdir -p results_base
"$PY" -c "import sys, platform, ortools; print('python', sys.version.split()[0], platform.machine(), 'ortools', ortools.__version__)"
case "$INST" in
  real) IP=2026-09-29_system_pw/instances/real.json ;;
  *)    IP=2026-10-13_wc2030/instances/$INST.json ;;
esac
"$PY" 2026-10-13_wc2030/baseline.py --instance "$IP" --tl "$BUDGET" --workers 12 --seed "$SEED" --out "results_base/base_${INST}_s${SEED}.json"
echo "done baseline $INST s$SEED"
