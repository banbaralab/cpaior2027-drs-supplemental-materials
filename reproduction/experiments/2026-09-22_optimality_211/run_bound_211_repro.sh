#!/bin/zsh
# Reproduce the optimality proof of #211: same setup (S + r1set, hint 29,552.1) with another seed. At most 6 hours
cd "$(dirname "$0")/../2026-09-24/cegar_test"
PY=../.venv/bin/python
source "${TELEGRAM_ENV:-/dev/null}"
send(){ curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null; }
OUT=../results/bound_211_r1set_long; 
echo "=== repro start $(date '+%F %T') ==="
send "Start [reproduce the optimality proof of #211: same setup with seed 301, at most 6h] ($(date '+%H:%M'))"
$PY -u v2.py --pattern 211 --sym all --sym-kl --enc r1set --hint ../data/best_211_29552.json --workers 10 --seed 301 --tl 21600 --log --out $OUT --tag bound_211_seed301 > $OUT/run_seed301.log 2>&1
echo "=== repro end $(date '+%F %T') ==="
send "Done [reproduce the optimality proof of #211, seed 301] ($(date '+%m/%d %H:%M'))
$(tail -1 $OUT/run_seed301.log)"
