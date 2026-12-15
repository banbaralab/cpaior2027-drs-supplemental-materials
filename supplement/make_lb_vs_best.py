"""Write supplement/data/lb_vs_best_2026wc.csv (LP lower bound and best value of every candidate of 2026WC)
and print the numbers quoted in the paper.

    python supplement/make_lb_vs_best.py
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = os.path.join(ROOT, "reproduction", "experiments")
best = {int(p): v["best"] for p, v in json.load(open(os.path.join(E, "2026-09-25_htcondor_sweep/results/best_of_5.json"))).items()}
ranking = json.load(open(os.path.join(E, "2026-11-11_rollgrow/results/condor/TA_real_s1.json")))["ranking"]
lb = {x["pattern"]: x["lp_lb"] for x in ranking}
P = sorted(lb)
assert set(P) == set(best)
lb_min = min(lb.values())
kept = {p for p in P if lb[p] <= 1.01 * lb_min}


def ranks(v):
    order = sorted(P, key=lambda p: v[p])
    r, i = {}, 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


a, b = ranks(lb), ranks(best)
n = len(P)
ma, mb = sum(a.values()) / n, sum(b.values()) / n
rho = sum((a[p] - ma) * (b[p] - mb) for p in P) / (sum((a[p] - ma) ** 2 for p in P) * sum((b[p] - mb) ** 2 for p in P)) ** 0.5
top10 = sorted(P, key=lambda p: best[p])[:10]
print(f"candidates {n}, kept {len(kept)}, Spearman {rho:.2f}")
print(f"best candidate #{top10[0]} kept: {top10[0] in kept}; kept among the 10 best: {sum(p in kept for p in top10)}")

out = os.path.join(ROOT, "supplement", "data", "lb_vs_best_2026wc.csv")
with open(out, "w") as f:
    f.write("pattern,lb,best,kept\n")
    for p in P:
        f.write(f"{p},{lb[p]},{best[p]},{int(p in kept)}\n")
print("wrote", out)
