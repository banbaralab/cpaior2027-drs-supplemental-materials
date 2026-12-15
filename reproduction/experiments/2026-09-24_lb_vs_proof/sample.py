# -*- coding: utf-8 -*-
"""Select a sample of the 562 unverified schedules stratified by the rank of the LP lower bound LB_k (results/sample.csv).
Pass 1 takes 24 evenly spaced in LB_k order, pass 2 the 24 in between. The 31 proved (#211 and the top 30) are excluded."""
import json, csv
from pathlib import Path
here = Path(__file__).resolve().parent
audit = json.load(open(here / "../2026-09-08_venue_cuts/audit.json"))
rows = sorted(audit["patterns"]["rows"], key=lambda r: r["lb"])
rank = {r["pattern"]: i + 1 for i, r in enumerate(rows)}          # LB_k rank among 593 (1 = smallest)
lb = {r["pattern"]: r["lb"] for r in rows}
proven = [211] + [int(x) for x in "402 74 249 143 307 99 293 51 199 310 144 147 21 314 363 308 139 353 409 110 291 9 210 198 415 7 248 145 22 46".split()]
rest = [r["pattern"] for r in rows if r["pattern"] not in proven]   # 562 schedules, increasing LB_k
n = len(rest); K = 24
idx1 = [int((i + 0.5) * n / K) for i in range(K)]
idx2 = [int((i + 1.0) * n / K) for i in range(K)]
idx2 = [i for i in idx2 if i < n and i not in idx1]
out = here / "results/sample.csv"; out.parent.mkdir(exist_ok=True)
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["order", "pass", "pattern", "lb", "lb_rank593", "rest_idx"])
    o = 0
    for ps, idxs in ((1, idx1), (2, idx2)):
        for i in idxs:
            o += 1; p = rest[i]; w.writerow([o, ps, p, round(lb[p], 1), rank[p], i + 1])
print(f"rest={n} sample={o} -> {out}")
