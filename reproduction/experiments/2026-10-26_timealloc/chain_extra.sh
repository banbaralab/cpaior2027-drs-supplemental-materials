#!/bin/zsh
# extra seeds for idea 1f (from 7:50, real s2 and s3 on 2 machines). Same settings as chain_go.sh; jobs are given as arguments inst:seed:K
#   nohup caffeinate -i ./chain_extra.sh real:2:10 > results/chain_extra_$(hostname -s).log 2>&1 &
cd "$(dirname "$0")"; PY=../../.venv/bin/python; mkdir -p results
for job in "$@"; do
  parts=(${(s.:.)job}); inst=$parts[1]; s=$parts[2]; K=$parts[3]
  if [[ $inst == real ]]; then ip=../2026-09-29_system_pw/instances/real.json; else ip=../2026-10-13_wc2030/instances/$inst.json; fi
  out=results/stage2_${inst}_s$s.json
  [[ -f $out ]] && continue
  [[ -f results/STOP ]] && { echo "=== $(date '+%F %T') STOP"; break; }
  echo "=== $(date '+%F %T') stage2 K=$K $inst s$s"
  $PY system10.py --instance $ip --budget 7200 --workers 10 --procs 8 --model group --topk 100 --screen-tl 30 --screen-frac 0.85 \
      --gap 1 --min-screen 20 --max-tie 2 --rotate 1 --focus 5 --focus-tl 180 --focus-mode restart --stage2 $K --stage2-tl 150 \
      --seed-base $(( (s - 1) * 10000 )) --out $out > results/stage2_${inst}_s$s.log 2>&1
  tail -1 results/stage2_${inst}_s$s.log
done
echo "=== $(date '+%F %T') done"
