#!/bin/sh
# One job of the proof that "29,552.1 cannot be beaten". Arguments: pattern tl workers phase
# Solve S + r1set with the objective upper limit 29,552.2. INFEASIBLE = this schedule has no solution below 29,552.1 (proof).
# FEASIBLE = a solution below 29,552.1 was found (new record, needs checking). UNKNOWN = undecided within the time limit (go to the next phase)
set -e
PAT=$1; TL=$2; WORKERS=$3; PH=$4
TAG="ph${PH}_p${PAT}"
PY=""
for c in "${PYTHON:-$(command -v python3)}"; do   # set PYTHON to the Python with OR-Tools
  if [ -x "$c" ] && "$c" -c "import ortools" 2>/dev/null; then PY="$c"; break; fi
done
echo "host=$(hostname) pattern=$PAT tl=$TL workers=$WORKERS phase=$PH"
[ -n "$PY" ] || { echo "ERROR: python not found" >&2; exit 127; }
mkdir -p results_prove
cd cegar_test
"$PY" v2.py --pattern "$PAT" --sym all --sym-kl --enc r1set --ub 29552.2 \
  --workers "$WORKERS" --seed 700 --tl "$TL" --quiet --out ../results_prove --tag "$TAG"
echo "done $TAG"
