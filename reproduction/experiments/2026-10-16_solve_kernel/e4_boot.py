# -*- coding: utf-8 -*-
"""F4: compare ways of allocating the focus after screening (180 s x 24 runs) by bootstrap over measured 180-s runs (no solver is run).

  ../../.venv/bin/python e4_boot.py

Population: focus runs of the 3 wc2030 seeds of long7200 (180 s, no hint) + the 180-s runs of configuration A / table in e1 / e3 / e5 of this folder.
Sample with replacement from the empirical distribution of each day schedule. Policies (24 runs)
  P0 current: cycle through 7 day schedules = screening top 5 + LP top 2 (screening rank decided by one draw from each schedule's distribution)
  P1 halving: 12 candidate schedules x 1 run -> 2 runs each for the top 4 -> 2 runs each for the top 2 (12 + 8 + 4 = 24 in total)
  P2 12 runs each for LP top 2 (#75, #595)
  P3 24 runs for screening rank 1 (the schedule whose single draw is best)
Candidates are only the schedules that actually entered DRS's focus (LP order). Schedules with fewer than 3 runs are excluded.
Results go to results/e4.md.
"""
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
LONG = HERE / ".." / "2026-10-13_wc2030" / "results" / "long7200"
rng = np.random.default_rng(20261016)
N = 10000

pool = defaultdict(list); lp_rank = {}
for s in (1, 2, 3):
    d = json.load(open(LONG / f"system_v4_wc2030_s{s}.json"))
    for i, r in enumerate(d["ranking"]): lp_rank[r["pattern"]] = i + 1
    for r in d["runs"]:
        if r["stage"] != "screening" and r["objective"] is not None and r["seconds"] >= 170: pool[r["pattern"]].append(r["objective"])
extra = 0
for tag in ("e1", "e3", "e5"):
    f = HERE / "results" / f"{tag}.jsonl"
    if not f.exists(): continue
    for line in open(f):
        r = json.loads(line)
        if r.get("instance") == "wc2030" and r.get("config") == "A" and r.get("model", "table") == "table" and r["objective"] is not None \
                and r["pattern"] in pool:                                     # only schedules that entered DRS's focus (schedules outside screening such as #874 are not added)
            pool[r["pattern"]].append(r["objective"]); extra += 1
pool = {p: np.array(v) for p, v in pool.items() if len(v) >= 3}
cands = sorted(pool, key=lambda p: lp_rank.get(p, 10 ** 6))
lp2 = cands[:2]


def draw(p, k): return rng.choice(pool[p], size=k, replace=True)


def P0():
    first = {p: draw(p, 1)[0] for p in cands}
    focus = sorted(cands, key=lambda p: first[p])[:5]
    for p in lp2:
        if p not in focus: focus.append(p)
    best = min(first.values()); n = 0
    while n < 24:
        for p in focus:
            if n >= 24: break
            best = min(best, draw(p, 1)[0]); n += 1
    return best


def P1():
    v = {p: draw(p, 1)[0] for p in cands[:12]}
    top4 = sorted(v, key=v.get)[:4]
    for p in top4: v[p] = min(v[p], draw(p, 2).min())
    top2 = sorted(top4, key=v.get)[:2]
    for p in top2: v[p] = min(v[p], draw(p, 2).min())
    return min(v.values())


def P2(): return min(draw(p, 12).min() for p in lp2)


def P3():
    first = {p: draw(p, 1)[0] for p in cands}
    p = min(first, key=first.get)
    return min(first[p], draw(p, 23).min())


rows = []
for name, f in (("P0 current (cycle 7 schedules)", P0), ("P1 halving (12x1 -> 4x2 -> 2x2)", P1), ("P2 12 runs each for LP top 2", P2), ("P3 24 runs for screening rank 1", P3)):
    x = np.array([f() for _ in range(N)])
    rows.append((name, x.mean(), *np.percentile(x, [10, 50, 90]), (x <= 40400).mean()))

lines = ["# F4 allocation of the focus (10,000 bootstrap samples, 24 runs x 180 s)", "",
         f"Population: the {len(pool)} schedules that entered the focus and have at least 3 runs (LP order {', '.join(f'#{p}({len(pool[p])})' for p in cands)}). "
         f"Includes {extra} runs of configuration A from this folder. P0 and P3 use {len(cands)} candidates, P1 the LP top 12.", "",
         "| policy | mean | 10% | median | 90% | share <= 40,400 |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
lines += [f"| {n} | {m:,.1f} | {a:,.1f} | {b:,.1f} | {c:,.1f} | {q:.0%} |" for n, m, a, b, c, q in rows]
lines += ["", "Distribution per day schedule (180 s)", "", "| schedule | LP rank | runs | min | median | max |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
lines += [f"| #{p} | {lp_rank.get(p)} | {len(pool[p])} | {pool[p].min():,.1f} | {np.median(pool[p]):,.1f} | {pool[p].max():,.1f} |" for p in cands]
(HERE / "results" / "e4.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
