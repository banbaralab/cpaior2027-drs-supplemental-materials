#!/bin/sh
# One HTCondor job (#53): passes over the LP 1% window. Arguments: TAG INST SEED BUDGET
#   TA = type-A (main): pass k gets 100k s per run (100, 200, 300, ... no upper limit)
#   TB = type-B (comparison): 100 s in every pass (same as A of #52)
set -e
TAG=$1; INST=$2; SEED=$3; BUDGET=$4
PY=${PYTHON:-python3}   # set PYTHON to the Python of the cluster nodes
echo "host=$(hostname) tag=$TAG inst=$INST seed=$SEED budget=$BUDGET"
tar xzf g_code.tgz
mkdir -p pydeps results_g && unzip -q -o highspy-*.whl -d pydeps
export PYTHONPATH="$(pwd)/pydeps"
"$PY" -c "import sys, platform, ortools, highspy; print(\"python\", sys.version.split()[0], platform.machine(), \"ortools\", ortools.__version__, \"highspy ok\")"
case "$INST" in
  real)    IP=2026-09-29_system_pw/instances/real.json ;;
  wc2030*) IP=2026-10-13_wc2030/instances/$INST.json ;;
esac
case "$TAG" in
  TA) ARGS="--roll-gap 1 --roll-tl1 100 --roll-grow 100" ;;
  TB) ARGS="--roll-gap 1 --roll-tl1 100 --roll-tl2 100" ;;
  *) echo "unknown tag $TAG"; exit 2 ;;
esac
"$PY" 2026-11-11_rollgrow/system14.py --instance "$IP" --budget "$BUDGET" --workers 12 --procs 6 --model group \
  --patience-w 0 --focus-cap 0 --focus-round 0 --rotate 0 --max-tie 0 \
  --seed-base $(( (SEED - 1) * 10000 )) --out "results_g/${TAG}_${INST}_s${SEED}.json" $ARGS
echo "done"
