# -*- coding: utf-8 -*-
"""Sort the unverified day schedules in decreasing order of LB_k (column-generation LP lower bound) = easiest to close first, and write results/todo.csv.

Already proved (excluded):
  - #211 (optimality proved, ../2026-09-22_optimality_211/)
  - the 27 of the top 30 schedules that returned INFEASIBLE (prove_others_*/log.txt in the same folder)
  - the 31 of the 47 sampled schedules that returned INFEASIBLE (../2026-09-24_lb_vs_proof/results/runs/log.txt)
"""
import csv, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LB = {}
audit = json.loads((HERE / "../2026-09-08_venue_cuts/audit.json").read_text())
# per_pattern.csv has LB_k for each schedule
pp = HERE / "../2026-08-25_twostep/colgen/per_pattern.csv"
for r in csv.DictReader(pp.open()):
    LB[int(r["pattern"])] = float(r["LB"])

done = {211}
for log in [HERE / "../2026-09-22_optimality_211/results/prove_others_ub29552/log.txt",
            HERE / "../2026-09-22_optimality_211/results/prove_others_round2/log.txt",
            HERE / "../2026-09-24_lb_vs_proof/results/runs/log.txt"]:
    if not log.exists():
        continue
    for line in log.read_text().splitlines():
        m = re.match(r"p(\d+):", line)
        if m and "INFEASIBLE" in line:
            done.add(int(m.group(1)))

todo = sorted((p for p in LB if p not in done), key=lambda p: -LB[p])   # decreasing LB_k
out = HERE / "results"; out.mkdir(exist_ok=True)
with (out / "todo.csv").open("w") as f:
    w = csv.writer(f); w.writerow(["pattern", "lb_k"])
    for p in todo:
        w.writerow([p, round(LB[p], 1)])
print(f"Excluded {len(done)} proved -> {len(todo)} unverified written to results/todo.csv in decreasing LB_k")
print("First 10:", [(p, round(LB[p])) for p in todo[:10]])
print("Last 5:", [(p, round(LB[p])) for p in todo[-5:]])
