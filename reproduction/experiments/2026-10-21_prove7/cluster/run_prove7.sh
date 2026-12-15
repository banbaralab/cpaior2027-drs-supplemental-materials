#!/bin/sh
# One run of the proof that #7 "cannot beat 29,552.1". Arguments: tl workers seed
# A copy of run_prove.sh (all-schedule proof) with the same S + r1set + limit 29,552.2, but with a configurable seed
set -e
TL=$1; WORKERS=$2; SEED=$3
TAG="ph5_p7_s${SEED}"
PY=""
for c in "${PYTHON:-$(command -v python3)}"; do   # set PYTHON to the Python with OR-Tools
  if [ -x "$c" ] && "$c" -c "import ortools" 2>/dev/null; then PY="$c"; break; fi
done
echo "host=$(hostname) pattern=7 tl=$TL workers=$WORKERS seed=$SEED"
[ -n "$PY" ] || { echo "ERROR: python not found" >&2; exit 127; }
mkdir -p results_prove
cd cegar_test
"$PY" v2.py --pattern 7 --sym all --sym-kl --enc r1set --ub 29552.2 \
  --workers "$WORKERS" --seed "$SEED" --tl "$TL" --quiet --out ../results_prove --tag "$TAG"
echo "done $TAG"
