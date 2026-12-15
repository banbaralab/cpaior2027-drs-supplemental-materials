#!/bin/zsh
# Run the sample of the 562 unverified schedules stratified by LB_k (in the order of results/sample.csv) with S + r1set and limit 29,552.2, TL seconds each.
# INFEASIBLE = this schedule cannot beat the current record (proof). FEASIBLE means a new record, so it is sent to Telegram.
#   nohup ./run_sample.sh > results/run.log 2>&1 &     Environment variables: TL=600 SEED=400 WORKERS=10
cd "${0:A:h}"
PY=../../.venv/bin/python
V2=../2026-09-24/cegar_test/v2.py            # a copy; not edited, writes outside via --out
TL=${TL:-600}; SEED=${SEED:-400}; WORKERS=${WORKERS:-10}
OUT=results/runs; mkdir -p $OUT; LOG=$OUT/log.txt
send(){ [[ -f "${TELEGRAM_ENV:-/dev/null}" ]] || return; source "${TELEGRAM_ENV:-/dev/null}"
  curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null; }
PL=($(tail -n +2 results/sample.csv | cut -d, -f3))
echo "=== start $(date '+%F %T') pid=$$ TL=$TL SEED=$SEED n=${#PL} ==="
for p in $PL; do
  grep -q "^p${p}:" $LOG 2>/dev/null && continue
  line=$($PY -u $V2 --pattern $p --sym all --sym-kl --enc r1set --ub 29552.2 --workers $WORKERS --seed $SEED --tl $TL --log --quiet --out $OUT --tag prove_p$p 2>&1 | grep ' best ')
  echo "p${p}: $line  [$(date '+%H:%M:%S')]" >> $LOG
  if [[ $line == *FEASIBLE* && $line != *INFEASIBLE* ]]; then
    send "Possible new record: solution <= 29,552.2 for schedule #${p} ($line). Check $OUT/prove_p${p}.json with verify.py"
  fi
done
echo "=== done $(date '+%F %T') ==="
