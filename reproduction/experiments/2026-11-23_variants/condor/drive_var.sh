#!/bin/sh
# #58: driver running on the cluster (started by submit_var.sh). Smoke test (60 s x 3 runs) -> if it passes, submit the 153 main runs. Progress in submit.log
#   If the smoke test gets held or does not finish within 15 min, stop without submitting the main runs
cd ~/sat_worker/var || exit 1
chmod +x run_var.sh
rm -rf results_smoke
out=$(condor_submit var_smoke.sub) || { echo "failed to submit the smoke test"; exit 1; }
echo "$out"
cid=$(echo "$out" | sed -n 's/.*cluster \([0-9]*\)\..*/\1/p')
[ -n "$cid" ] || { echo "cannot read the cluster number"; exit 1; }
echo "$(date '+%F %T') waiting for the smoke test (cluster $cid)"
i=0
while :; do
  n=$(ls results_smoke/*.json 2>/dev/null | wc -l)
  st=$(condor_q "$cid" -af JobStatus)
  if echo "$st" | grep -q '^5$'; then
    echo "$(date '+%F %T') smoke test held. Main runs not submitted"; condor_q "$cid" -af kind_s inst_s HoldReason; tail -5 log/smoke_*.err; exit 1
  fi
  [ "$n" -ge 3 ] && [ -z "$st" ] && break
  i=$((i + 1))
  if [ "$i" -gt 90 ]; then echo "$(date '+%F %T') not finished after 15 min. Main runs not submitted"; condor_q "$cid"; exit 1; fi
  sleep 10
done
echo "$(date '+%F %T') all 3 smoke-test runs finished"
/usr/bin/python3 - <<'PY'
import json, glob
for f in sorted(glob.glob("results_smoke/*.json")):
    d = json.load(open(f))
    print(" ", f, "miles", d.get("miles") or (d.get("best") or {}).get("miles"), "verified", d.get("verified"))
PY
condor_submit var_grb.sub && condor_submit var_cp.sub && echo "$(date '+%F %T') main runs submitted (Gurobi 51 runs + CP-SAT/DRS 102 runs)"
