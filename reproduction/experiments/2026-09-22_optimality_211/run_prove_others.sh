#!/bin/zsh
# Prove that no other day schedule has a solution below 29,552.1: add the objective upper limit 29,552.2 (integer 295,522 <= best 295,523 - 1) to S + r1set;
# if it ends INFEASIBLE, "this schedule cannot beat the current record". Targets: top 30 of the sweep (excluding #211), at most 1 hour per schedule, in order
cd "$(dirname "$0")/../2026-09-24/cegar_test"
PY=../.venv/bin/python
source "${TELEGRAM_ENV:-/dev/null}"
send(){ curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null; }
OUT=../results/prove_others_ub29552; mkdir -p $OUT
PL=(402 74 249 143 307 99 293 51 199 310 144 147 21 314 363 308 139 353 409 110 291 9 210 198 415 7 248 145 22 46)
echo "=== prove start $(date '+%F %T') ==="
send "Start [proof for other schedules: S + r1set, show infeasibility with limit 29,552.2. Top 30 schedules (excluding #211) x at most 1h, in order] ($(date '+%H:%M'))"
n=0
for p in $PL; do
  grep -q "^p${p}:" $OUT/log.txt 2>/dev/null && continue
  line=$($PY -u v2.py --pattern $p --sym all --sym-kl --enc r1set --ub 29552.2 --workers 10 --seed 400 --tl 3600 --log --quiet --out $OUT --tag prove_p$p 2>&1 | grep ' best ')
  echo "p${p}: $line" >> $OUT/log.txt
  n=$((n+1))
  if (( n % 5 == 0 )); then send "Proof for other schedules, progress ($(date '+%m/%d %H:%M'))
$(tail -5 $OUT/log.txt | sed 's/prove_p[0-9]*: //')"; fi
done
echo "=== prove done $(date '+%F %T') ==="
send "Done [proof for other schedules, top 30] ($(date '+%m/%d %H:%M'))
INFEASIBLE (proved): $(grep -c INFEASIBLE $OUT/log.txt) / $(grep -c '^p' $OUT/log.txt)
$(grep -v INFEASIBLE $OUT/log.txt | sed 's/prove_p[0-9]*: //' | head -8)"
