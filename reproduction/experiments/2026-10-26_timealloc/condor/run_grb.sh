#!/bin/sh
# One HTCondor job: run the baseline (Gurobi version; solves the formulation of the prior work as MIQP, as in the official implementation) on one instance with one seed. Arguments: INST SEED BUDGET
#   The node's python has no gurobipy, so the wheel is unpacked and loaded via PYTHONPATH. License is WLS (gurobi.lic is sent as an input file and set via GRB_LICENSE_FILE; nodes must reach license.gurobi.com)
#   threads 12 (same as the 12 CP-SAT workers of run_v7.sh and run_base.sh)
set -e
INST=$1; SEED=$2; BUDGET=$3
PY=${PYTHON:-python3}   # set PYTHON to the Python of the cluster nodes
echo "host=$(hostname) user=$(id -un) pwd=$(pwd) baseline_grb inst=$INST seed=$SEED budget=$BUDGET"
tar xzf drs_code.tgz; tar xzf extra_code.tgz
mkdir -p pydeps results_grb && unzip -q -o gurobipy-*.whl -d pydeps
export PYTHONPATH="$(pwd)/pydeps"
export GRB_LICENSE_FILE="$(pwd)/gurobi.lic"
"$PY" -c "import sys, platform, gurobipy as g; print('python', sys.version.split()[0], platform.machine(), 'gurobipy', g.gurobi.version()); e = g.Env(); print('license ok'); e.dispose()"
case "$INST" in
  real) IP=2026-09-29_system_pw/instances/real.json ;;
  *)    IP=2026-10-13_wc2030/instances/$INST.json ;;
esac
cd 2026-10-13_wc2030 && "$PY" baseline_grb.py --instance "../$IP" --tl "$BUDGET" --threads 12 --seed "$SEED" --out "../results_grb/grb_${INST}_s${SEED}.json" --log "../results_grb/grb_${INST}_s${SEED}.grblog"
echo "done baseline_grb $INST s$SEED"
