#!/bin/zsh
# Retry the 12 schedules not closed within 1 hour with a 3-hour limit (S + r1set, limit 29,552.2)
cd "$(dirname "$0")/../2026-09-24/cegar_test"
PY=../.venv/bin/python
source "${TELEGRAM_ENV:-/dev/null}"
send(){ curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null; }
OUT=../results/prove_others_round2; mkdir -p $OUT
PL=(7 21 74 249 51 144 147 199 363 99 210 46)   # not closed in 1h (in increasing order of lower bound)
echo "=== round2 start $(date '+%F %T') ==="
send "Start [proof pass 2: the 12 schedules not closed in 1 hour, with a 3-hour limit] ($(date '+%H:%M'))"
for p in $PL; do
  grep -q "^p${p}:" $OUT/log.txt 2>/dev/null && continue
  line=$($PY -u v2.py --pattern $p --sym all --sym-kl --enc r1set --ub 29552.2 --workers 10 --seed 401 --tl 10800 --log --quiet --out $OUT --tag prove2_p$p 2>&1 | grep ' best ')
  echo "p${p}: $line" >> $OUT/log.txt
  send "Pass 2 #${p}: $(echo $line | sed 's/prove2_p[0-9]*: //')"
done
echo "=== round2 done $(date '+%F %T') ==="
send "Done [proof pass 2] ($(date '+%m/%d %H:%M'))
INFEASIBLE: $(grep -c INFEASIBLE $OUT/log.txt) / $(grep -c '^p' $OUT/log.txt)"
