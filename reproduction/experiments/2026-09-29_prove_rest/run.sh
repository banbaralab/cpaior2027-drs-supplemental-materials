#!/bin/zsh
# Run the 170 remaining open schedules (not closed even with 600 s in the all-schedule proof), in decreasing order of the lower bound at 600 s, TL seconds each.
# Impose the limit 29,552.2 and aim for INFEASIBLE. FEASIBLE means a possible new record -> Telegram.
# If stopped, rerunning resumes (tags already in log.txt are skipped).
#   cd experiments/2026-09-29_prove_rest && nohup ./run.sh > results/run.log 2>&1 &
#   Environment variables: TL=3600 WORKERS=10 NOTIFY=1
cd "${0:A:h}"
PY=../../.venv/bin/python
V2=../2026-09-24/cegar_test/v2.py
TL=${TL:-3600}; WORKERS=${WORKERS:-10}; NOTIFY=${NOTIFY:-1}
OUT=results; LOG=$OUT/log.txt; mkdir -p $OUT/runs

send(){
  [[ $NOTIFY == 1 && -f "${TELEGRAM_ENV:-/dev/null}" ]] || return
  source "${TELEGRAM_ENV:-/dev/null}"
  curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null
}

n=$(tail -n +2 $OUT/todo.csv | wc -l | tr -d ' ')
echo "=== start $(date '+%F %T') TL=$TL workers=$WORKERS n=$n ==="
send "Start [proof of the ${n} remaining open schedules, ${TL} s each, in decreasing lower bound] ($(date '+%m/%d %H:%M'))"
k=0
for p in $(tail -n +2 $OUT/todo.csv | cut -d, -f1); do
  k=$((k+1)); tag=rest_p${p}
  grep -q "^${tag}:" $LOG 2>/dev/null && continue
  line=$($PY -u $V2 --pattern $p --sym all --sym-kl --enc r1set --ub 29552.2 \
         --workers $WORKERS --seed 800 --tl $TL --quiet --out $OUT/runs --tag $tag 2>&1 | grep ' best ')
  echo "${tag}: ${line:-ERROR}  [$(date '+%H:%M:%S')]" >> $LOG
  if [[ $line == *"FEASIBLE"* && $line != *"INFEASIBLE"* ]]; then
    send "* Possible new record: solution below 29,552.1 for #${p} ($(date '+%H:%M')). Needs checking"
  fi
  if (( k % 10 == 0 )); then
    send "Proof of remaining open ${k}/${n} ($(date '+%m/%d %H:%M')) proved $(grep -c INFEASIBLE $LOG)"
  fi
done
echo "=== done $(date '+%F %T') ==="
send "Finished [proof of remaining open]: proved $(grep -c INFEASIBLE $LOG) / ${n} ($(date '+%m/%d %H:%M'))"
