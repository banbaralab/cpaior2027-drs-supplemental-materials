#!/bin/zsh
# Long run to tighten the lower bound of #211: S (--sym all --sym-kl) + r1set encoding, upper bound 29,552.1 given as a hint. Runs until stopped
cd "$(dirname "$0")/../2026-09-24/cegar_test"
PY=../.venv/bin/python
source "${TELEGRAM_ENV:-/dev/null}"
send(){ curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null; }
until grep -q "all done" ../results/run_v2_top30.progress; do sleep 120; done
OUT=../results/bound_211_r1set_long; mkdir -p $OUT
echo "=== bound run start $(date '+%F %T') ==="
send "Start [long run to tighten the lower bound of #211: S + r1set, upper bound 29,552.1 hint, 10 workers, until stopped] ($(date '+%H:%M'))"
$PY -u v2.py --pattern 211 --sym all --sym-kl --enc r1set --hint ../data/best_211_29552.json --workers 10 --seed 300 --tl 2592000 --log --out $OUT --tag bound_211 > $OUT/run.log 2>&1
echo "=== bound run end $(date '+%F %T') ==="
send "Done [long lower-bound run for #211] ($(date '+%m/%d %H:%M'))
$(tail -1 $OUT/run.log)"
