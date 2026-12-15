# -*- coding: utf-8 -*-
"""Draw the optimal schedule of 2026WC (29,552.1 miles) as a venue x day grid.

  python3 supplement/make_optimal_schedule.py

Reads reproduction/experiments/2026-09-24/data/best_211_29552.json (the optimal schedule, candidate #211)
and reproduction/experiments/2026-09-29_system_pw/instances/real.json, checks the total travel distance,
and writes supplement/optimal_schedule.tex (a tikzpicture used in supplement.tex) and
optimal_schedule_2026WC.png at the top of the repository (via a standalone LaTeX document; needs pdflatex and pdftoppm).
"""
import json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXP = ROOT / "reproduction" / "experiments"
sys.path.insert(0, str(EXP / "2026-10-13_wc2030"))
from wcg import Instance, TEAMS_OF, parse_key, cost  # noqa: E402

inst = Instance.load(EXP / "2026-09-29_system_pw" / "instances" / "real.json"); S = inst.S
best = json.loads((EXP / "2026-09-24" / "data" / "best_211_29552.json").read_text())
sol = {parse_key(k): int(v) for k, v in best["sol"].items()}
day = {}
for (g, r, i) in S.matches:
    day[(g, r, i)] = S.r1[g][i] if r == 1 else (best["d2"][g] if r == 2 else best["d3"][g])
total = cost(S, sol, inst.dist)
assert abs(total - 29552.1) < 0.05, total
assert len({(sol[m], day[m]) for m in S.matches}) == len(S.matches)      # one match per venue and day
host = set(inst.host)

COUNTRY = ["Mexico"] * 3 + ["Canada"] * 2 + ["United States"] * 11      # order of real.json
W, H, X0 = 0.78, 0.42, 2.7                                                 # cell width, cell height, width of the venue labels
COL = {1: "black!12", 2: "blue!22", 3: "orange!35"}
L = [r"\begin{tikzpicture}[font=\footnotesize]"]
nd = S.ndays
for d in range(1, nd + 1):
    x = X0 + (d - 0.5) * W
    L.append(rf"\node at ({x:.3f},0.62) {{{d}}};")
    L.append(rf"\node[font=\tiny,text=black!60] at ({x:.3f},0.27) {{6/{10 + d}}};")
L.append(rf"\node[anchor=east] at ({X0 - 0.1:.3f},0.62) {{day}};")
for lo, hi, name in ((1, 7, "round 1"), (8, 13, "round 2"), (14, 17, "round 3")):
    a, b = X0 + (lo - 1) * W + 0.05, X0 + hi * W - 0.05
    L.append(rf"\draw[decorate,decoration={{brace,amplitude=3pt}}] ({a:.3f},0.9) -- node[above=2pt] {{{name}}} ({b:.3f},0.9);")
for s, v in enumerate(inst.venues):
    y = -(s + 0.5) * H
    L.append(rf"\node[anchor=east] at ({X0 - 0.1:.3f},{y:.3f}) {{{v.replace('_', ' ')}}};")
for s in range(len(inst.venues) + 1):
    L.append(rf"\draw[black!20] ({X0:.3f},{-s * H:.3f}) -- ({X0 + nd * W:.3f},{-s * H:.3f});")
for d in range(nd + 1):
    L.append(rf"\draw[black!20] ({X0 + d * W:.3f},0) -- ({X0 + d * W:.3f},{-len(inst.venues) * H:.3f});")
for s in (3, 5):                                                            # borders between countries
    L.append(rf"\draw[black!70] ({0.05:.3f},{-s * H:.3f}) -- ({X0 + nd * W:.3f},{-s * H:.3f});")
for s0, s1, name in ((0, 3, "MEX"), (3, 5, "CAN"), (5, 16, "USA")):
    y = -(s0 + s1) / 2 * H
    L.append(rf"\node[rotate=90,font=\scriptsize,text=black!60] at (-0.05,{y:.3f}) {{{name}}};")
for m in S.matches:
    g, r, i = m; t1, t2 = TEAMS_OF[(r, i)]
    x, y = X0 + (day[m] - 1) * W, -sol[m] * H
    thick = ",line width=1.1pt" if m in host else ""
    L.append(rf"\draw[fill={COL[r]},draw=black!70{thick}] ({x + 0.04:.3f},{y - 0.04:.3f}) rectangle ({x + W - 0.04:.3f},{y - H + 0.04:.3f});")
    L.append(rf"\node[font=\scriptsize\sffamily] at ({x + W / 2:.3f},{y - H / 2:.3f}) {{{g}{t1}{t2}}};")
L.append(r"\end{tikzpicture}")
tex = "\n".join(L) + "\n"
(ROOT / "supplement" / "optimal_schedule.tex").write_text(tex)
print(f"total travel distance {total:,.1f} miles; wrote supplement/optimal_schedule.tex")

# PNG for README.md
doc = (r"\documentclass[border=8pt]{standalone}\usepackage[T1]{fontenc}\usepackage{lmodern}\usepackage{tikz}"
       r"\usetikzlibrary{decorations.pathreplacing}\begin{document}\begin{tabular}{@{}l@{}}"
       r"{\large\bfseries Optimal schedule of the 2026 FIFA World Cup group stage: 29,552.1 miles}\\[4pt]" + tex +
       r"\\[2pt]\parbox{16.2cm}{\footnotesize A12 is the match between teams 1 and 2 of group A (group labels of our instance file); "
       r"A1, B1, C1 are Mexico, Canada, and the United States. Gray, blue, and orange cells are the matches of rounds 1, 2, and 3; thick borders mark the host matches. Day 1 is 11 June 2026.}"
       r"\end{tabular}\end{document}")
with tempfile.TemporaryDirectory() as td:
    (Path(td) / "s.tex").write_text(doc)
    subprocess.run(["pdflatex", "-interaction=nonstopmode", "s.tex"], cwd=td, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["pdftoppm", "-png", "-r", "200", "-singlefile", "s.pdf", str(ROOT / "optimal_schedule_2026WC")], cwd=td, check=True)
print("wrote optimal_schedule_2026WC.png")
