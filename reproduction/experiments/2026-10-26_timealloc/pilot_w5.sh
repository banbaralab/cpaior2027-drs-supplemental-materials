#!/bin/zsh
# pilot for idea 4: on the same day schedule and 180 s, compare "10 workers x 1 run" with "5 workers x 2 runs at once" (uses run.py; resumable)
cd "$(dirname "$0")"; PY=../../.venv/bin/python; RUN=../2026-10-17_allocation/run.py; mkdir -p results
for s in 1 2 3 4 5; do
  for job in "wc2030_64 154" "wc2030_64 147" "real ../2026-09-29_system_pw/instances/real.json 211" "real ../2026-09-29_system_pw/instances/real.json 109"; do
    parts=(${=job}); name=$parts[1]
    if [[ $name == real ]]; then inst=$parts[2]; p=$parts[3]; else inst=$name; p=$parts[2]; fi
    echo "=== $(date '+%T') $name #$p seed $s"
    $PY $RUN --tag w10_$name --inst $inst --patterns $p --seeds $s --tl 180 --workers 10 --outdir results 2>&1 | grep -v "^w10\|^done"
    $PY $RUN --tag w5a_$name --inst $inst --patterns $p --seeds $s --tl 180 --workers 5 --outdir results 2>&1 | grep -v "^w5a\|^done" &
    $PY $RUN --tag w5b_$name --inst $inst --patterns $p --seeds $((s + 50)) --tl 180 --workers 5 --outdir results 2>&1 | grep -v "^w5b\|^done" &
    wait
  done
done
echo "=== $(date '+%T') done"
