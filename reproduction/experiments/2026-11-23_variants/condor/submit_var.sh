#!/bin/sh
# #58: send the files to ~/sat_worker/var/ on the cluster and start the driver (drive_var.sh) (run from a local Mac; returns immediately)
#   The driver submits the smoke test (60 s x 3 runs) -> if it passes, the main runs (Gurobi 51 runs + CP-SAT/DRS 102 runs, 30 min each)
#   progress: ssh sagittarius 'cat ~/sat_worker/var/submit.log; condor_q -allusers'
set -e
cd "$(dirname "$0")"
ssh sagittarius 'mkdir -p ~/sat_worker/var/log'
scp -q run_var.sh drive_var.sh var_smoke.sub var_grb.sub var_cp.sub jobs_inst.txt jobs_cp.txt var_inst.tgz sagittarius:sat_worker/var/
ssh sagittarius 'cd ~/sat_worker/var && nohup sh drive_var.sh > submit.log 2>&1 < /dev/null & echo "#58 driver started (progress in ~/sat_worker/var/submit.log)"'
