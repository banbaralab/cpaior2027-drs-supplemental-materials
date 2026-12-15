#!/bin/sh
# One HTCondor job (#58): solve an instance with relocated venues by one of the 3 methods. Arguments: KIND INST SEED BUDGET OUTDIR
#   Same as ../../2026-11-19_long16h/condor/run_l16.sh (the code is also the frozen version of #46 and #53).
#   The only difference is the instance files: uses inst/<name>.json in var_inst.tgz (real and var01-var50)
set -e
KIND=$1; INST=$2; SEED=$3; BUDGET=$4; OUT=$5
PY=${PYTHON:-python3}   # set PYTHON to the Python of the cluster nodes
echo "host=$(hostname) user=$(id -un) kind=$KIND inst=$INST seed=$SEED budget=$BUDGET out=$OUT"
mkdir -p "$OUT"
tar xzf var_inst.tgz
IP=inst/$INST.json
[ -f "$IP" ] || { echo "no instance $IP"; exit 2; }
case "$KIND" in
  grb)
    tar xzf drs_code.tgz; tar xzf extra_code.tgz
    mkdir -p pydeps && unzip -q -o gurobipy-*.whl -d pydeps
    export PYTHONPATH="$(pwd)/pydeps"
    export GRB_LICENSE_FILE="$(pwd)/gurobi.lic"
    "$PY" -c "import sys, platform, gurobipy as g; print('python', sys.version.split()[0], platform.machine(), 'gurobipy', g.gurobi.version()); e = g.Env(); print('license ok'); e.dispose()"
    cd 2026-10-13_wc2030 && "$PY" baseline_grb.py --instance "../$IP" --tl "$BUDGET" --threads 12 --seed "$SEED" \
      --out "../$OUT/grb_${INST}_s${SEED}.json" --log "../$OUT/grb_${INST}_s${SEED}.grblog"
    ;;
  cpsat)
    tar xzf drs_code.tgz; tar xzf base_code.tgz
    "$PY" -c "import sys, platform, ortools; print('python', sys.version.split()[0], platform.machine(), 'ortools', ortools.__version__)"
    "$PY" 2026-10-13_wc2030/baseline.py --instance "$IP" --tl "$BUDGET" --workers 12 --seed "$SEED" --out "$OUT/cpsat_${INST}_s${SEED}.json"
    ;;
  TA)
    tar xzf g_code.tgz
    mkdir -p pydeps && unzip -q -o highspy-*.whl -d pydeps
    export PYTHONPATH="$(pwd)/pydeps"
    "$PY" -c "import sys, platform, ortools, highspy; print('python', sys.version.split()[0], platform.machine(), 'ortools', ortools.__version__, 'highspy ok')"
    "$PY" 2026-11-11_rollgrow/system14.py --instance "$IP" --budget "$BUDGET" --workers 12 --procs 6 --model group \
      --patience-w 0 --focus-cap 0 --focus-round 0 --rotate 0 --max-tie 0 \
      --seed-base $(( (SEED - 1) * 10000 )) --out "$OUT/TA_${INST}_s${SEED}.json" \
      --roll-gap 1 --roll-tl1 100 --roll-grow 100
    ;;
  *) echo "unknown kind $KIND"; exit 2 ;;
esac
echo "done $KIND $INST s$SEED"
