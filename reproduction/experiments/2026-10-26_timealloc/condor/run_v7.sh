#!/bin/sh
# One HTCondor job: run one DRS version on one instance with one seed. Arguments: VER INST SEED BUDGET [SCREEN_TL STAGE2_TL FOCUS_TL] (the last 3 are for smoke tests)
#   VER = v7 (v7-stage2: 30-s screening -> top 1/4 in new runs for 150 s -> rot1) | v6 (v6-rot1: 60-s screening -> rot1)
# The code is drs_code.tgz (only the needed parts of experiments/); highspy for the LP is unpacked from the wheel and loaded via PYTHONPATH (not installed in the node's python)
set -e
VER=$1; INST=$2; SEED=$3; BUDGET=$4; STL=$5; S2TL=$6; FTL=$7
PY=${PYTHON:-python3}   # set PYTHON to the Python of the cluster nodes
echo "host=$(hostname) user=$(id -un) pwd=$(pwd) ver=$VER inst=$INST seed=$SEED budget=$BUDGET"
tar xzf drs_code.tgz
mkdir -p pydeps results_v7 && unzip -q -o highspy-*.whl -d pydeps
export PYTHONPATH="$(pwd)/pydeps"
"$PY" -c "import sys, platform, ortools, numpy, highspy; print('python', sys.version.split()[0], platform.machine(), 'ortools', ortools.__version__, 'numpy', numpy.__version__, 'highspy ok')"
case "$INST" in
  real) IP=2026-09-29_system_pw/instances/real.json ;;
  *)    IP=2026-10-13_wc2030/instances/$INST.json ;;
esac
case "$VER" in
  v7) EXTRA="--screen-tl ${STL:-30} --stage2-frac 0.25 --stage2-tl ${S2TL:-150}" ;;
  v6) EXTRA="--screen-tl ${STL:-60}" ;;
  *)  echo "ERROR: VER must be v7 / v6" >&2; exit 2 ;;
esac
"$PY" 2026-10-26_timealloc/system10.py --instance "$IP" --budget "$BUDGET" --workers 12 --procs 6 --model group \
  --topk 100 --screen-frac 0.85 --gap 1 --min-screen 20 --max-tie 2 --rotate 1 --focus 5 --focus-tl "${FTL:-180}" --focus-mode restart \
  $EXTRA --seed-base $(( (SEED - 1) * 10000 )) --out "results_v7/${VER}_${INST}_s${SEED}.json"
echo "done $VER $INST s$SEED"
