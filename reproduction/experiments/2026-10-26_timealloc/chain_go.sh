#!/bin/zsh
# idea 1f (two-stage screening): all for 30 s -> top K by screening value (1/4 of the screened count) in new runs for 150 s -> v6-rot1 focus. go, after the idea-4 pilot
#   nohup caffeinate -i ./chain_go.sh <PID to wait for> > results/chain_go.log 2>&1 &
cd "$(dirname "$0")"; PY=../../.venv/bin/python; mkdir -p results
if [[ -n $1 ]]; then while kill -0 $1 2> /dev/null; do sleep 30; done; fi
for job in wc2030_64:1:25 real:1:10; do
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
