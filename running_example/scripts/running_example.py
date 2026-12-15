"""Running example: a small WC-TDMP instance with four groups and six venues.

    python3 scripts/running_example.py --solve   # data/running_example.json (needs OR-Tools and SciPy, about a minute)
    python3 scripts/running_example.py           # data/running_example.json -> figures/generated/running-example{,-candidates}.tex

The instance follows the structure of 2026WC on a small scale:
  * groups A-D of four teams; team A1 is the host team and plays all its matches at s1;
  * round-r pairings: round 1 = 1-2, 3-4; round 2 = 1-3, 2-4; round 3 = 1-4, 2-3;
  * D1 = {1,2,3}, D2 = {5,...,8}, D3 = {9,...,12}; round-1 days anchored: A on 1, B on 2, C and D on 3;
  * each day of rounds 2 and 3 hosts the two matches of exactly one group;
  * each venue hosts 3 to 5 matches;
  * each venue hosts at most one match in any two consecutive days;
  * rounds 2 and 3 are played 3-5 days after the previous round;
  * the host team plays on days 1, 5 and 9 (so group A has d2 = 5, d3 = 9);
  * the distance is the Euclidean distance on the grid, rounded to an integer.
Groups C and D have no host team and the same round-1 day, so they are exchangeable.

--solve enumerates the candidate day schedules, merges exchangeable ones, and for each
candidate computes the LP bound of Sect. 5.3 (column generation, exact pricing by
enumeration) and the optimal value of the venue assignment with CP-SAT (proved optimal).
"""
import argparse
import itertools
import json
import math
from pathlib import Path

PAPER = Path(__file__).resolve().parent.parent
DATA = PAPER / "data" / "running_example.json"
OUT = PAPER / "figures" / "generated" / "running-example.tex"

GROUPS = ["A", "B", "C", "D"]
COORDS = [(7, 4), (4, 2), (6, 6), (12, 2), (7, 6), (1, 4)]  # s1..s6; s1 is the host venue
PAIRS = {1: [(0, 1), (2, 3)], 2: [(0, 2), (1, 3)], 3: [(0, 3), (1, 2)]}  # team indices 0..3
D1 = {"A": 1, "B": 2, "C": 3, "D": 3}
DAYS2 = [5, 6, 7, 8]
DAYS3 = [9, 10, 11, 12]
REST = (3, 5)
CAP = (3, 5)
WINDOW = 2  # at most one match per venue in any WINDOW consecutive days
HOST_DAYS = {"A": (5, 9)}
HOST_VENUE = {("A", r, 0): 0 for r in (1, 2, 3)}  # match (A,r,0) contains team A1
EXCHANGEABLE = [("C", "D")]
MARGIN = 0.05  # filtering margin used in the example (DRS uses 1%)

N = len(COORDS)
VENUES = range(N)


def distances():
    return [[round(math.dist(a, b)) for b in COORDS] for a in COORDS]


def matches(g):
    return [(g, r, i) for r in (1, 2, 3) for i in (0, 1)]


def team_matches(g, t):
    return [(g, r, i) for r in (1, 2, 3) for i, p in enumerate(PAIRS[r]) if t in p]


# ---------------------------------------------------------------- candidates
def enumerate_candidates():
    options = []
    for g in GROUPS:
        opts = [(a, b) for a in DAYS2 for b in DAYS3
                if REST[0] <= a - D1[g] <= REST[1] and REST[0] <= b - a <= REST[1]
                and HOST_DAYS.get(g, (a, b)) == (a, b)]
        options.append(opts)
    cands = []
    for combo in itertools.product(*options):
        if all(sum(x[0] == d for x in combo) == 1 for d in DAYS2) and \
           all(sum(x[1] == d for x in combo) == 1 for d in DAYS3):
            cands.append(dict(zip(GROUPS, combo)))
    return cands


def canonical(sigma):
    keys = [tuple(sigma[g] for g in GROUPS)]
    for g, h in EXCHANGEABLE:
        s = dict(sigma)
        s[g], s[h] = s[h], s[g]
        keys.append(tuple(s[x] for x in GROUPS))
    return min(keys)


def days_of(sigma):
    d = {}
    for g in GROUPS:
        for i in (0, 1):
            d[(g, 1, i)] = D1[g]
            d[(g, 2, i)] = sigma[g][0]
            d[(g, 3, i)] = sigma[g][1]
    return d


def windows(days):
    """W(sigma): maximal sets of at least two matches played within WINDOW consecutive days."""
    ws = []
    for start in range(1, max(days.values()) + 1):
        w = sorted(m for m, d in days.items() if start <= d < start + WINDOW)
        if len(w) >= 2 and w not in ws:
            ws.append(w)
    return [w for w in ws if not any(set(w) < set(x) for x in ws)]


# ---------------------------------------------------------------- LP bound
def lp_bound(sigma, dist):
    import numpy as np
    from scipy.optimize import linprog

    D = np.array(dist)
    W = windows(days_of(sigma))
    pairs = [(a, b) for a in VENUES for b in VENUES if a != b]

    def all_columns(g):  # venues of (g,1,0),(g,1,1),(g,2,0),...,(g,3,1)
        per = []
        for r in (1, 2, 3):
            p = [x for x in pairs if (g, r, 0) not in HOST_VENUE or x[0] == HOST_VENUE[(g, r, 0)]]
            per.append(np.array(p))
        idx = np.meshgrid(*[np.arange(len(p)) for p in per], indexing="ij")
        return np.concatenate([per[k][idx[k].ravel()] for k in range(3)], axis=1)

    def cost(g, cols):
        c = np.zeros(len(cols), dtype=int)
        for t in range(4):
            k = [2 * (r - 1) + i for (_, r, i) in team_matches(g, t)]
            c += D[cols[:, k[0]], cols[:, k[1]]] + D[cols[:, k[1]], cols[:, k[2]]]
        return c

    cols = {g: all_columns(g) for g in GROUPS}
    costs = {g: cost(g, cols[g]) for g in GROUPS}
    # rows: venue upper bounds (N), venue lower bounds as -x <= -3 (N), windows (|W| N)
    nub = 2 * N + len(W) * N
    b_ub = np.array([CAP[1]] * N + [-CAP[0]] * N + [1] * (len(W) * N))

    def column_rows(g, col):
        a = np.zeros(nub)
        for k, m in enumerate(matches(g)):
            v = col[k]
            a[v] += 1
            a[N + v] -= 1
            for wi, w in enumerate(W):
                if m in w:
                    a[2 * N + wi * N + v] += 1
        return a

    active = [(g, cols[g][0], costs[g][0]) for g in GROUPS]
    big = 1e6
    while True:
        k = len(active)
        c = np.concatenate([[x[2] for x in active], [big] * nub])  # slack columns keep the LP feasible
        A_ub = np.concatenate([np.array([column_rows(g, col) for g, col, _ in active]).T, -np.eye(nub)], axis=1)
        A_eq = np.zeros((len(GROUPS), k + nub))
        for j, (g, _, _) in enumerate(active):
            A_eq[GROUPS.index(g), j] = 1
        res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.ones(len(GROUPS)), bounds=(0, None), method="highs")
        assert res.status == 0
        pi, y = res.eqlin.marginals, res.ineqlin.marginals
        added = False
        for gi, g in enumerate(GROUPS):
            rc = costs[g].astype(float) - pi[gi]
            for k_, m in enumerate(matches(g)):
                v = cols[g][:, k_]
                rc -= y[v] - y[N + v]
                for wi, w in enumerate(W):
                    if m in w:
                        rc -= y[2 * N + wi * N + v]
            j = int(np.argmin(rc))
            if rc[j] < -1e-7:
                active.append((g, cols[g][j], costs[g][j]))
                added = True
        if not added:
            assert res.x[k:].max() < 1e-7, "slack columns are used"
            return float(res.fun)


# ---------------------------------------------------------------- venue assignment
def solve_venues(sigma, dist, time_limit=300):
    from ortools.sat.python import cp_model

    days = days_of(sigma)
    M = list(days)
    md = cp_model.CpModel()
    u = {(m, v): md.NewBoolVar("") for m in M for v in VENUES}
    for m in M:
        md.AddExactlyOne(u[m, v] for v in VENUES)
    for v in VENUES:
        load = sum(u[m, v] for m in M)
        md.Add(load >= CAP[0])
        md.Add(load <= CAP[1])
    for w in windows(days):
        for v in VENUES:
            md.AddAtMostOne(u[m, v] for m in w)
    for m, v in HOST_VENUE.items():
        md.Add(u[m, v] == 1)
    obj = []
    for g in GROUPS:
        for t in range(4):
            tm = team_matches(g, t)
            for r in (0, 1):
                x = {(a, b): md.NewBoolVar("") for a in VENUES for b in VENUES}
                for a in VENUES:
                    md.Add(sum(x[a, b] for b in VENUES) == u[tm[r], a])
                for b in VENUES:
                    md.Add(sum(x[a, b] for a in VENUES) == u[tm[r + 1], b])
                obj += [dist[a][b] * x[a, b] for a in VENUES for b in VENUES if dist[a][b]]
    md.Minimize(sum(obj))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = 8
    status = solver.Solve(md)
    assert status == cp_model.OPTIMAL, "not proved optimal"
    sol = {m: next(v for v in VENUES if solver.Value(u[m, v])) for m in M}
    return int(round(solver.ObjectiveValue())), sol


def check(sigma, sol, dist):
    """Check a solution against all constraints and return its total travel distance."""
    days = days_of(sigma)
    for v in VENUES:
        assert CAP[0] <= sum(1 for m in sol if sol[m] == v) <= CAP[1]
        used = sorted(days[m] for m in sol if sol[m] == v)
        assert all(b - a >= WINDOW for a, b in zip(used, used[1:]))
    for m, v in HOST_VENUE.items():
        assert sol[m] == v
    for g in GROUPS:
        for r in (1, 2, 3):
            assert sol[(g, r, 0)] != sol[(g, r, 1)]
    total = 0
    for g in GROUPS:
        for t in range(4):
            vs = [sol[m] for m in team_matches(g, t)]
            total += dist[vs[0]][vs[1]] + dist[vs[1]][vs[2]]
    return total


def solve():
    dist = distances()
    cands = enumerate_candidates()
    reps = {}
    for s in cands:
        reps.setdefault(canonical(s), s)
    rows = []
    for s in reps.values():
        lb = lp_bound(s, dist)
        opt, sol = solve_venues(s, dist)
        assert check(s, sol, dist) == opt
        rows.append(dict(sigma=s, lb=lb, opt=opt,
                         solution={",".join(map(str, m)): v for m, v in sorted(sol.items())}))
        print(f"{s}  LB={lb:.3f}  OPT={opt}")
    rows.sort(key=lambda x: (round(x["lb"], 6), canonical(x["sigma"])))  # ties: by days, not by OPT
    DATA.write_text(json.dumps(dict(coords=COORDS, distances=dist, candidates_all=len(cands),
                                    candidates=rows), indent=1) + "\n")
    print(f"{len(cands)} candidates, {len(reps)} after merging; wrote {DATA}")


# ---------------------------------------------------------------- figure and table
OUT_TABLE = PAPER / "figures" / "generated" / "running-example-candidates.tex"

CAPTION = (
    "Running example (Example~\\ref{ex:instance}). "
    "(a)~The black square is the venue of the host team. "
    "(b)~Euclidean distances on the grid, rounded to integers. "
    "(c)~12 denotes the match between teams 1 and 2 of each group, and C/D:~3 means that round 1 of groups C and D is on day 3. "
    "(d)~The column and the row of a match give $d_m$ and $v_m$; "
    "A12 denotes the match between teams A1 and A2, the thick boxes are the host matches, "
    "and the dashed box marks days 2 and 3 (Example~\\ref{ex:subproblem})."
)

CAPTION_TABLE = (
    "Candidate day schedules of the running example after merging, in ascending order of $\\LB_\\sigma$. "
    "Each entry is the group that plays on the day; the days of round 1 (gray) are fixed and the same in every candidate. "
    "$\\mathrm{OPT}(\\sigma)$ is the optimal value of $P_\\sigma$. "
    "The candidates below the line are removed by the filtering with a 5\\% margin. "
    "The candidate in bold gives the optimal solution of Fig.~\\ref{fig:example}(d)."
)

HEADER = "% Running example: generated by scripts/running_example.py from data/running_example.json; do not edit."


def fmt(x):
    return f"{x:.1f}" if abs(x * 10 - round(x * 10)) < 1e-6 else f"{x:.2f}"


def load():
    data = json.loads(DATA.read_text())
    rows = data["candidates"]
    bi = min(range(len(rows)), key=lambda i: rows[i]["opt"])
    return data, rows, bi


def box_begin(w, title):
    """Open a framed box of the full width with a title (closed by box_end)."""
    w("\\setlength{\\fboxsep}{4pt}\\fbox{\\begin{minipage}{\\dimexpr\\linewidth-2\\fboxsep-2\\fboxrule\\relax}")
    w(f"{{\\scriptsize\\textbf{{{title}}}}}\\par\\vspace{{1pt}}")


def box_end(w):
    w("\\end{minipage}}")


def draw_figure():
    data, rows, bi = load()
    coords, dist, best = data["coords"], data["distances"], rows[bi]
    L = []
    w = L.append
    w(HEADER)
    w("\\begin{figure}[t]")
    w("\\centering")
    w("\\tikzset{")
    w("  venue/.style={circle,draw,fill=white,inner sep=1.3pt},")
    w("  host/.style={rectangle,draw,fill=black,inner sep=1.6pt},")
    w("  match/.style={draw=black!60,minimum width=6.4mm,minimum height=3.3mm,inner sep=0pt,font=\\sffamily\\tiny},")
    w("  hostm/.style={very thick,draw=black},")
    w("}")
    w("\\colorlet{grpA}{blue!22}\\colorlet{grpB}{orange!35}\\colorlet{grpC}{green!28}\\colorlet{grpD}{violet!22}")
    # ------------------------------------------------ input
    box_begin(w, "Input")
    # (a) venues
    xs, ys = [c[0] for c in coords], [c[1] for c in coords]
    xa, xb, ya, yb = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    sc = 0.22
    w("\\begin{minipage}[b]{0.25\\linewidth}\\centering")
    w("\\begin{tikzpicture}[font=\\scriptsize]")
    w(f"\\draw[step={sc},gray!25,very thin] (0,0) grid ({(xb - xa) * sc:.2f},{(yb - ya) * sc:.2f});")
    for i, (x, y) in enumerate(coords):
        w(f"\\node[{'host' if i == 0 else 'venue'}] (s{i + 1}) at ({(x - xa) * sc:.2f},{(y - ya) * sc:.2f}) {{}};")
    pos = ["below", "below", "left", "above", "right", "above"]  # label of s1..s6
    for i in range(N):
        w(f"\\node[{pos[i]}=0.3pt,inner sep=1pt] at (s{i + 1}) {{$s_{i + 1}$}};")
    w("\\end{tikzpicture}\\\\[2pt]")
    w("{\\scriptsize (a) Venues $\\mathcal{S}$}")
    w("\\end{minipage}\\hfill")
    # (b) distances
    w("\\begin{minipage}[b]{0.26\\linewidth}\\centering\\scriptsize")
    w("\\setlength{\\tabcolsep}{2.0pt}")
    w("\\begin{tabular}{@{}c|cccccc@{}}")
    w("$\\ell$ & " + " & ".join(f"$s_{j + 1}$" for j in range(N)) + "\\\\\\hline")
    for i in range(N):
        w(f"$s_{i + 1}$ & " + " & ".join(str(dist[i][j]) if i != j else "--" for j in range(N)) + "\\\\")
    w("\\end{tabular}\\\\[2pt]")
    w("(b) Distances $\\ell$")
    w("\\end{minipage}\\hfill")
    # (c) rounds, fixed assignments, and parameters
    rnd = {r: ", ".join(f"{a + 1}{b + 1}" for a, b in PAIRS[r]) for r in PAIRS}
    d1 = {}
    for g in GROUPS:
        d1.setdefault(D1[g], []).append(g)
    w("\\begin{minipage}[b]{0.46\\linewidth}\\centering\\scriptsize")
    w("\\setlength{\\tabcolsep}{2.4pt}")
    w("\\begin{tabular}{@{}clll@{}}")
    w("\\toprule")
    w("$r$ & $D_r$ & Matches & Fixed $\\bar d_m$ \\\\")
    w("\\midrule")
    days = {1: "1,2,3", 2: f"{DAYS2[0]},\\dots,{DAYS2[-1]}", 3: f"{DAYS3[0]},\\dots,{DAYS3[-1]}"}
    for r in (1, 2, 3):
        if r == 1:
            fx = ", ".join(f"{'/'.join(gs)}: {d}" for d, gs in sorted(d1.items()))
        else:
            ha, hb = PAIRS[r][0]
            fx = f"A{ha + 1}{hb + 1}: {HOST_DAYS['A'][r - 2]}"
        w(f"{r} & $\\{{{days[r]}\\}}$ & {rnd[r]} & {fx} \\\\")
    w("\\midrule")
    w("\\multicolumn{4}{@{}l@{}}{$\\bar v_m=s_1$ for $m\\in\\{\\mathrm{A12},\\mathrm{A13},\\mathrm{A14}\\}$,}\\\\")
    w("\\multicolumn{4}{@{}l@{}}{$n_d=2$, $\\lambda_d=" + str(WINDOW) + "$,}\\\\")
    w(f"\\multicolumn{{4}}{{@{{}}l@{{}}}}{{$[c^-_s,c^+_s]=[{CAP[0]},{CAP[1]}]$, $[a_m,b_m]=[{REST[0]},{REST[1]}]$}}\\\\")
    w("\\bottomrule")
    w("\\end{tabular}\\\\[2pt]")
    w("(c) Rounds, fixings, and parameters")
    w("\\end{minipage}")
    box_end(w)
    w("\\par\\smallskip")
    # ------------------------------------------------ output
    box_begin(w, "Output")
    w("\\centering")
    cw, rh = 0.74, 0.38
    w("\\begin{tikzpicture}[font=\\scriptsize]")
    for d in range(1, 13):
        w(f"\\node at ({(d - 0.5) * cw:.3f},0.17) {{{d}}};")
    w("\\node[anchor=east] at (-0.05,0.17) {day};")
    for v in range(N):
        w(f"\\node[anchor=east] at (-0.05,{-(v + 0.5) * rh:.3f}) {{$s_{v + 1}$}};")
    w(f"\\draw[gray!25] (0,0) grid[xstep={cw},ystep={rh}] ({12 * cw:.2f},{-N * rh:.2f});")
    w(f"\\draw[gray!60] (0,0) rectangle ({12 * cw:.2f},{-N * rh:.2f});")
    for key, v in sorted(best["solution"].items()):
        g, r, i = key.split(",")
        r, i = int(r), int(i)
        day = D1[g] if r == 1 else best["sigma"][g][r - 2]
        a, b = PAIRS[r][i]
        host = ",hostm" if (g, r, i) in HOST_VENUE else ""
        w(f"\\node[match,fill=grp{g}{host}] at ({(day - 0.5) * cw:.3f},{-(v + 0.5) * rh:.3f}) {{{g}{a + 1}{b + 1}}};")
    for lab, (a, b) in [("round 1", (1, 3)), ("round 2", (5, 8)), ("round 3", (9, 12))]:
        w(f"\\draw[decorate,decoration={{brace,amplitude=3pt}}] ({(a - 1) * cw + 0.04:.3f},0.34) -- "
          f"({b * cw - 0.04:.3f},0.34) node[midway,above=2pt] {{{lab}}};")
    ws = 2  # days 2 and 3 (the caption refers to them)
    w(f"\\draw[red!70!black,thick,dashed,rounded corners=1pt] ({(ws - 1) * cw + 0.03:.3f},0.03) rectangle "
      f"({(ws - 1 + WINDOW) * cw - 0.03:.3f},{-N * rh - 0.03:.3f});")
    w("\\end{tikzpicture}\\\\[1pt]")
    w(f"{{\\scriptsize (d) An optimal solution (total travel distance {best['opt']})}}")
    box_end(w)
    w(f"\\caption{{{CAPTION}}}\\label{{fig:example}}")
    w("\\end{figure}")
    OUT.write_text("\n".join(L) + "\n")
    print(f"wrote {OUT}")


def draw_table():
    _, rows, bi = load()
    thr = (1 + MARGIN) * rows[0]["lb"]
    days1 = sorted(set(D1.values()))
    days = DAYS2 + DAYS3
    L = []
    w = L.append
    w(HEADER)
    w("\\begin{table}[t]")
    w("\\centering")
    w(f"\\caption{{{CAPTION_TABLE}}}\\label{{tab:example}}")
    w("\\setlength{\\tabcolsep}{4pt}")
    w("\\begin{tabular}{@{}c" + "c" * len(days1) + "c" * len(DAYS2) + "c" * len(DAYS3) + "rr@{}}")
    w("\\toprule")
    n1, n2, n3 = len(days1), len(DAYS2), len(DAYS3)
    w(f" & \\multicolumn{{{n1}}}{{c}}{{\\textcolor{{gray}}{{Round 1}}}} & \\multicolumn{{{n2}}}{{c}}{{Round 2}} & \\multicolumn{{{n3}}}{{c}}{{Round 3}} & & \\\\")
    w(f"\\cmidrule(lr){{2-{1 + n1}}}\\cmidrule(lr){{{2 + n1}-{1 + n1 + n2}}}\\cmidrule(lr){{{2 + n1 + n2}-{1 + n1 + n2 + n3}}}")
    w("Day & " + " & ".join(f"\\textcolor{{gray}}{{{d}}}" for d in days1) + " & " + " & ".join(str(d) for d in days)
      + " & $\\LB_\\sigma$ & $\\mathrm{OPT}(\\sigma)$\\\\")
    w("\\midrule")
    ncol = 3 + len(days1) + len(days)
    r1 = ["/".join(g for g in GROUPS if D1[g] == d) for d in days1]
    for i, row in enumerate(rows):
        s = row["sigma"]
        on = {d: g for g in GROUPS for d in s[g]}
        cells = [f"$\\sigma_{i + 1}$"] + [on.get(d, "--") for d in days] + [fmt(row["lb"]), str(row["opt"])]
        if i == bi:
            cells = [c if j == 0 else f"\\textbf{{{c}}}" for j, c in enumerate(cells)]
        cells = cells[:1] + [f"\\textcolor{{gray}}{{{c}}}" for c in r1] + cells[1:]
        w(" & ".join(cells) + "\\\\")
        if i + 1 < len(rows) and row["lb"] <= thr < rows[i + 1]["lb"]:
            w(f"\\cmidrule{{1-{ncol}}}")
    w("\\bottomrule")
    w("\\end{tabular}")
    w("\\end{table}")
    OUT_TABLE.write_text("\n".join(L) + "\n")
    print(f"wrote {OUT_TABLE}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--solve", action="store_true", help="recompute data/running_example.json")
    args = ap.parse_args()
    if args.solve:
        solve()
    draw_figure()
    draw_table()
