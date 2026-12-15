# -*- coding: utf-8 -*-
"""Is there a clue for deciding the allocation dynamically? Distribution of the rank correlation (Spearman) between 2 seeds when the first m schedules of the screening set (LP top) are solved with 2 seeds x 30 s.
   If the distributions separate between 2026 and 64 teams, the type can be identified in the first few minutes."""
import random, itertools, numpy as np
from sim_alloc import load_2026, load_64, screening_set
def spearman(x, y):
    rx = np.argsort(np.argsort(x)); ry = np.argsort(np.argsort(y)); return float(np.corrcoef(rx, ry)[0, 1])

for name, loader in (("2026", load_2026), ("wc2030_64", load_64)):
    runs, lb, t0, target, sigma = loader(); top = screening_set(lb)
    nseed = min(len(runs[p]) for p in top)
    for m in (10, 20, 40):
        rhos = []
        for a, b in itertools.combinations(range(nseed), 2):
            for start in range(0, max(1, len(top) - m + 1), max(1, m // 2)):
                ps = top[start:start + m]
                if len(ps) < m: continue
                xa = [runs[p][a].at(30) for p in ps]; xb = [runs[p][b].at(30) for p in ps]
                rhos.append(spearman(xa, xb))
        rhos = np.array(rhos)
        print(f"{name} first {m} x 2 seeds x 30 s: rho median {np.median(rhos):+.2f}  10-90% {np.percentile(rhos,10):+.2f} to {np.percentile(rhos,90):+.2f}  (n={len(rhos)})")
    # improvement rate of the same run from 30 s to 60 s (does it differ by type?)
    imp = [(runs[p][i].at(30) - runs[p][i].at(60)) / runs[p][i].at(30) for p in top for i in range(nseed) if np.isfinite(runs[p][i].at(30))]
    print(f"{name} improvement 30->60 s median {100*np.median(imp):.1f}%  90% {100*np.percentile(imp,90):.1f}%")
    imp2 = [(runs[p][i].at(60) - runs[p][i].at(180)) / runs[p][i].at(60) for p in top for i in range(nseed)]
    print(f"{name} improvement 60->180 s median {100*np.median(imp2):.1f}%  90% {100*np.percentile(imp2,90):.1f}%")
