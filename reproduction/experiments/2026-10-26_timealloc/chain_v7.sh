#!/bin/zsh
# v7-stage2 (two-stage screening): within LP 1% (20-100 schedules) -> all for 30 s -> top 1/4 by screening value in new runs for 150 s -> rot1 (top 5, keep 4 / swap 1, 180 s)
# Jobs are given as arguments inst:seed. Existing outputs are skipped. Stops on results/STOP
#   nohup caffeinate -i ./chain_v7.sh wc2030_64:2 wc2030_64:3 > results/chain_v7_$(hostname -s).log 2>&1 &
cd "$(dirname "$0")"; PY=../../.venv/bin/python; mkdir -p results
for job in "$@"; do
  parts=(${(s.:.)job}); inst=$parts[1]; s=$parts[2]
  if [[ $inst == real ]]; then ip=../2026-09-29_system_pw/instances/real.json; else ip=../2026-10-13_wc2030/instances/$inst.json; fi
  out=results/v7_${inst}_s$s.json
  [[ -f $out ]] && continue
  [[ -f results/STOP ]] && { echo "=== $(date '+%F %T') STOP"; break; }
  echo "=== $(date '+%F %T') v7-stage2 $inst s$s"
  $PY system10.py --instance $ip --budget 7200 --workers 10 --procs 8 --model group --topk 100 --screen-tl 30 --screen-frac 0.85 \
      --gap 1 --min-screen 20 --max-tie 2 --rotate 1 --focus 5 --focus-tl 180 --focus-mode restart --stage2-frac 0.25 --stage2-tl 150 \
      --seed-base $(( (s - 1) * 10000 )) --out $out > results/v7_${inst}_s$s.log 2>&1
  tail -1 results/v7_${inst}_s$s.log
done
echo "=== $(date '+%F %T') done"
