#!/bin/zsh
# idea 2 (interleave): after every 15 screened schedules, dig the best not-yet-dug schedule for 180 s. Otherwise same as v6-rot (#42). home, 2 hours x 10 workers
#   nohup caffeinate -i ./chain_home.sh > results/chain_home.log 2>&1 &
cd "$(dirname "$0")"; PY=../../.venv/bin/python; mkdir -p results
for job in wc2030_64:1 real:1 wc2030_64:2; do
  parts=(${(s.:.)job}); inst=$parts[1]; s=$parts[2]
  if [[ $inst == real ]]; then ip=../2026-09-29_system_pw/instances/real.json; else ip=../2026-10-13_wc2030/instances/$inst.json; fi
  out=results/inter_${inst}_s$s.json
  [[ -f $out ]] && continue
  [[ -f results/STOP ]] && { echo "=== $(date '+%F %T') STOP"; break; }
  echo "=== $(date '+%F %T') inter15 $inst s$s"
  $PY system10.py --instance $ip --budget 7200 --workers 10 --procs 8 --model group --topk 100 --screen-tl 60 --screen-frac 0.9 \
      --gap 1 --min-screen 20 --max-tie 2 --rotate 1 --focus 5 --focus-tl 180 --focus-mode restart --interleave 15 \
      --seed-base $(( (s - 1) * 10000 )) --out $out > results/inter_${inst}_s$s.log 2>&1
  tail -1 results/inter_${inst}_s$s.log
done
echo "=== $(date '+%F %T') done"
