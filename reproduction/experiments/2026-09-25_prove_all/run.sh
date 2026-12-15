#!/bin/zsh
# Impose "objective <= 29,552.2" on every unverified schedule and prove "29,552.1 cannot be beaten" by showing INFEASIBLE.
# Phased: all with TL1 s -> those not closed with TL2 s -> TL3 s. Order is decreasing LB_k (column-generation LP lower bound) = easiest to close first.
# If stopped, rerunning resumes (tags already in log.txt are skipped).
#
#   cd experiments/2026-09-25_prove_all && nohup ./run.sh > results/run.log 2>&1 &
#   Environment variables: TL1=120 TL2=300 TL3=600 WORKERS=10 NOTIFY=1
cd "${0:A:h}"
PY=../../.venv/bin/python
V2=../2026-09-24/cegar_test/v2.py
TL1=${TL1:-120}; TL2=${TL2:-300}; TL3=${TL3:-600}; WORKERS=${WORKERS:-10}; NOTIFY=${NOTIFY:-1}
OUT=results; LOG=$OUT/log.txt; mkdir -p $OUT

send(){
  [[ $NOTIFY == 1 && -f "${TELEGRAM_ENV:-/dev/null}" ]] || return
  source "${TELEGRAM_ENV:-/dev/null}"
  curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null
}

[[ -f $OUT/todo.csv ]] || $PY make_todo.py
echo "=== start $(date '+%F %T') TL=($TL1 $TL2 $TL3) workers=$WORKERS ==="
send "Start [global optimality proof: limit 29,552.2 on $(tail -n +2 $OUT/todo.csv | wc -l | tr -d ' ') unverified schedules, phased ${TL1}->${TL2}->${TL3} s] ($(date '+%m/%d %H:%M'))"

run_phase(){   # run_phase <phase> <tl> <pattern list...>
  local ph=$1 tl=$2; shift 2
  local k=0 n=$#
  for p in $@; do
    k=$((k+1)); tag=ph${ph}_p${p}
    grep -q "^${tag}:" $LOG 2>/dev/null && continue
    line=$($PY -u $V2 --pattern $p --sym all --sym-kl --enc r1set --ub 29552.2 \
           --workers $WORKERS --seed 700 --tl $tl --quiet --out $OUT/runs --tag $tag 2>&1 | grep ' best ')
    echo "${tag}: ${line:-ERROR}  [$(date '+%H:%M:%S')]" >> $LOG
    if [[ $line == *"FEASIBLE"* && $line != *"INFEASIBLE"* ]]; then
      send "* Possible new record: solution below 29,552.1 for #${p} ($(date '+%H:%M')). Needs checking"
    fi
    if (( k % 50 == 0 )); then
      send "Proof pass ${ph} ${k}/${n} ($(date '+%m/%d %H:%M')) proved $(grep -c INFEASIBLE $LOG)"
    fi
  done
}

PL=($(tail -n +2 $OUT/todo.csv | cut -d, -f1))
run_phase 1 $TL1 $PL
REST=($(for p in $PL; do grep -q "^ph1_p${p}: .*INFEASIBLE" $LOG || echo $p; done))
send "Pass 1 done (${TL1} s): proved $(grep -c 'ph1.*INFEASIBLE' $LOG), remaining ${#REST} ($(date '+%m/%d %H:%M'))"
run_phase 2 $TL2 $REST
REST2=($(for p in $REST; do grep -q "^ph2_p${p}: .*INFEASIBLE" $LOG || echo $p; done))
send "Pass 2 done (${TL2} s): remaining ${#REST2} ($(date '+%m/%d %H:%M'))"
run_phase 3 $TL3 $REST2
REST3=($(for p in $REST2; do grep -q "^ph3_p${p}: .*INFEASIBLE" $LOG || echo $p; done))
echo "=== done $(date '+%F %T') ==="
send "Done [global optimality proof] ($(date '+%m/%d %H:%M'))
Proved $(grep -c INFEASIBLE $LOG), still open ${#REST3}
Still open: ${REST3[1,20]}"
