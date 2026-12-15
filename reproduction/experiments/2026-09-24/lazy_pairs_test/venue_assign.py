# -*- coding: utf-8 -*-
"""Fix one schedule pattern and assign 16 venues to the 72 matches to minimize total travel distance (lower stage of the 2-stage decomposition).

The schedule is taken from the 593 representative patterns of the upper stage count_days.py. The schedule-side constraints (2a)(2b)(4)(6a)(6b) and
§5.1 are satisfied in the upper stage, so only (1)(3)(5a)(5b) and the venue fixing of §4 matter here.
Lazy version: drop the window constraints and re-solve, adding exclusion constraints only for violated match pairs.

  python venue_assign.py --pattern 0 --tl 60 --workers 8
"""
import math, argparse, time
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from ortools.sat.python import cp_model

from count_days import GROUPS, R1, representatives

# ---------------------------------------------------------------- venues and distances
VENUE_COORDS = {
    "Mexico_City": (19.432608, -99.133209),   "Guadalajara": (20.659698, -103.349609),
    "Monterrey": (25.686613, -100.316116),    "Toronto": (43.651070, -79.347015),
    "Vancouver": (49.282729, -123.120738),    "Seattle": (47.595152, -122.331639),
    "Inglewood": (33.953300, -118.338700),    "Santa_Clara": (37.403000, -121.970000),
    "Kansas_City": (39.048900, -94.483900),   "Houston": (29.684700, -95.410700),
    "Arlington": (32.747300, -97.094500),     "Atlanta": (33.755000, -84.401000),
    "Miami_Gardens": (25.958000, -80.238900), "Foxborough": (42.090900, -71.264300),
    "Philadelphia": (39.900800, -75.167500),  "East_Rutherford": (40.813600, -74.074500),
}
VENUES = list(VENUE_COORDS)
VIDX = {v: i for i, v in enumerate(VENUES)}
NV = len(VENUES)

def _haversine(c1, c2):
    R = 3958.8                                    # Earth radius (miles)
    (la1, lo1), (la2, lo2) = c1, c2
    la1, lo1, la2, lo2 = map(math.radians, (la1, lo1, la2, lo2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

DIST = [[0.0 if a == b else _haversine(VENUE_COORDS[a], VENUE_COORDS[b]) for b in VENUES]
        for a in VENUES]
SCALE = 10                                        # integers in units of 0.1 mile

# ---------------------------------------------------------------- match structure
# match key (g, r, i). R1 is 1-2 / 3-4, R2 is 1-3 / 2-4, R3 is 1-4 / 2-3
MATCHES = [(g, r, i) for g in GROUPS for r in (1, 2, 3) for i in (0, 1)]

# §4 venue fixing for host countries (9 matches: Mexico = A1, Canada = B1, USA = C1)
HOST = {("A", 1, 0): "Mexico_City", ("A", 2, 0): "Guadalajara", ("A", 3, 0): "Mexico_City",
        ("B", 1, 0): "Toronto",     ("B", 2, 0): "Vancouver",   ("B", 3, 0): "Vancouver",
        ("C", 1, 0): "Inglewood",   ("C", 2, 0): "Seattle",     ("C", 3, 0): "Inglewood"}

# the 96 pairs of the objective. Pairing one match of R1 with one of R2 (or R2 with R3) shares exactly one team,
# so the distance between the pair's venues = that team's travel. 12 groups x 8 pairs
PAIRS = [((g, ra, i), (g, rb, j)) for g in GROUPS for ra, rb in ((1, 2), (2, 3))
         for i in (0, 1) for j in (0, 1)]

# the swap symmetry of the 2 matches in a round is not broken by hand (adding v0 < v1 worsened the lower bound)


def day_map(d2, d3):
    """Expand a pattern into a dict: match -> day"""
    day = {}
    for g in GROUPS:
        day[(g, 1, 0)], day[(g, 1, 1)] = R1[g]
        day[(g, 2, 0)] = day[(g, 2, 1)] = d2[g]
        day[(g, 3, 0)] = day[(g, 3, 1)] = d3[g]
    return day


def windows(day):
    """Lists of matches in the (5a) 3-day windows (i = 1..13) and (5b) consecutive-day windows (i = 14..16)"""
    w = [[m for m in MATCHES if day[m] in (i, i + 1, i + 2)] for i in range(1, 14)]
    w += [[m for m in MATCHES if day[m] in (i, i + 1)] for i in range(14, 17)]
    return w


def cost(sol):
    """Total travel distance (miles) of an assignment (match -> venue index)"""
    return sum(DIST[sol[a]][sol[b]] for a, b in PAIRS)


def build_model(d2, d3, hint=None):
    """Build the relaxed model without window constraints. Returns (model, u, z).

    z[a,b,s,t] = u[a,s] * u[b,t] is expressed exactly by 3 linear inequalities.
    The distance between the same venue is 0, so no z is created for s == t.
    """
    mo = cp_model.CpModel()

    # (1) each match at exactly 1 venue
    u = {m: [mo.NewBoolVar(f"u{m}_{s}") for s in range(NV)] for m in MATCHES}
    for m in MATCHES:
        mo.AddExactlyOne(u[m])

    # §4 venue fixing for host countries
    for m, name in HOST.items():
        mo.Add(u[m][VIDX[name]] == 1)

    # (5a)(5b) are not in the initial model. Violated pairs are added in solve_detailed().

    # (3) 3-5 matches per venue
    for s in range(NV):
        tot = sum(u[m][s] for m in MATCHES)
        mo.Add(tot >= 3)
        mo.Add(tot <= 5)

    # objective: sum(round(10 * DIST[s][t]) * z[a,b,s,t])
    # z <= u[a,s], z <= u[b,t], z >= u[a,s] + u[b,t] - 1
    # z equals the product in every feasible solution, without relying on nonnegative objective coefficients.
    terms = []
    z_vars = {}
    for p, (a, b) in enumerate(PAIRS):
        for s in range(NV):
            for t in range(NV):
                if s == t:
                    continue
                z = mo.NewBoolVar(f"z{p}_{s}_{t}")
                z_vars[p, s, t] = z
                mo.Add(z <= u[a][s])
                mo.Add(z <= u[b][t])
                mo.Add(z >= u[a][s] + u[b][t] - 1)
                terms.append(int(round(DIST[s][t] * SCALE)) * z)
    mo.Minimize(sum(terms))

    if hint:
        set_hint(mo, u, z_vars, hint)
    return mo, u, z_vars


def forbidden_pairs(day):
    """Return match pairs in the same window without duplicates (constraints not created yet)."""
    return sorted({tuple(sorted(pair)) for w in windows(day) for pair in combinations(w, 2)})


def violations(sol, pairs):
    return [(a, b) for a, b in pairs if sol[a] == sol[b]]


def add_pair_constraints(model, u, pairs):
    """Forbid detected pairs at all venues. NV 0-1 linear constraints per pair."""
    for a, b in pairs:
        for s in range(NV):
            model.Add(u[a][s] + u[b][s] <= 1)


def set_hint(model, u, z, sol):
    model.ClearHints()
    for m in MATCHES:
        for s in range(NV):
            model.AddHint(u[m][s], int(sol[m] == s))
    for (p, s, t), variable in z.items():
        a, b = PAIRS[p]
        model.AddHint(variable, int(sol[a] == s and sol[b] == t))


def integer_cost(sol):
    return sum(round(DIST[sol[a]][sol[b]] * SCALE) for a, b in PAIRS)


def is_feasible(sol, pairs):
    """Check whether the hint can be accepted as a feasible solution of the original problem."""
    if set(sol) != set(MATCHES) or any(s not in range(NV) for s in sol.values()):
        return False
    counts = Counter(sol.values())
    return (all(3 <= counts[s] <= 5 for s in range(NV))
            and all(sol[m] == VIDX[name] for m, name in HOST.items())
            and not violations(sol, pairs))


@dataclass
class Result:
    sol: dict | None = None
    status: str = "UNKNOWN"
    miles: float | None = None
    bound: float = 0.0
    rounds: int = 0
    added_pairs: int = 0
    total_pairs: int = 0
    seconds: float = 0.0
    history: list = field(default_factory=list)


class FeasibleCollector(cp_model.CpSolverSolutionCallback):
    """Also keep feasible solutions of the original problem found during search. Violating solutions are not accepted."""
    def __init__(self, u, pairs, incumbent=None):
        super().__init__()
        self.u, self.pairs = u, pairs
        self.best = incumbent
        self.best_integer = integer_cost(incumbent) if incumbent is not None else math.inf

    def consider(self, sol):
        objective = integer_cost(sol)
        if objective < self.best_integer and not violations(sol, self.pairs):
            self.best, self.best_integer = sol, objective

    def on_solution_callback(self):
        if self.ObjectiveValue() < self.best_integer:
            sol = {m: next(s for s in range(NV) if self.Value(self.u[m][s])) for m in MATCHES}
            self.consider(sol)


def solve_detailed(d2, d3, time_limit=60.0, workers=8, hint=None, log=False,
                   round_limit=5.0, progress=False):
    """Repeat relax -> detect -> add within the total time. Search state is not carried over; only a hint is passed.

    Each round is at most round_limit seconds. After a round with no solution the next limit is doubled, to avoid
    repeating presolve in short rounds. Building, detection, and hint updates count toward the total time.
    """
    if not math.isfinite(time_limit) or time_limit < 0:
        raise ValueError("time_limit must be a finite value >= 0")
    if not math.isfinite(round_limit) or round_limit <= 0 or workers < 1:
        raise ValueError("round_limit must be a positive finite value and workers must be >= 1")
    started = time.monotonic()
    deadline = started + time_limit
    pairs = forbidden_pairs(day_map(d2, d3))
    result = Result(total_pairs=len(pairs))
    incumbent = hint if hint is not None and is_feasible(hint, pairs) else None
    if time_limit == 0:
        if incumbent is not None:
            result.sol, result.status, result.miles = incumbent, "FEASIBLE", cost(incumbent)
        result.seconds = time.monotonic() - started
        return result
    model, u, z = build_model(d2, d3, hint)
    collector = FeasibleCollector(u, pairs, incumbent)
    added = set()
    bound = 0.0  # distances are nonnegative
    slice_seconds = round_limit
    while deadline > time.monotonic():
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = min(slice_seconds, deadline - time.monotonic())
        if solver.parameters.max_time_in_seconds <= 0:
            break
        solver.parameters.num_workers = workers
        solver.parameters.random_seed = result.rounds
        solver.parameters.log_search_progress = log
        status = solver.Solve(model, collector)
        result.rounds += 1
        if status == cp_model.MODEL_INVALID:
            raise RuntimeError(f"Invalid model: {solver.ResponseStats()}")
        if status != cp_model.INFEASIBLE:
            bound = max(bound, solver.BestObjectiveBound())
        sol, bad, new_pairs = None, [], []
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            sol = {m: next(s for s in range(NV) if solver.Value(u[m][s])) for m in MATCHES}
            collector.consider(sol)
            bad = violations(sol, pairs)
            new_pairs = [pair for pair in bad if pair not in added]
            if len(new_pairs) != len(bad):
                raise RuntimeError("A solution violating an already added pair constraint was returned")
            add_pair_constraints(model, u, new_pairs)
            added.update(new_pairs)
            slice_seconds = round_limit
        else:
            slice_seconds *= 2
        row = {"round": result.rounds, "relaxed_status": solver.StatusName(status),
               "relaxed_miles": None if sol is None else cost(sol),
               "violations": len(bad), "new_pairs": len(new_pairs),
               "added_pairs": len(added), "bound": bound / SCALE,
               "feasible_miles": None if collector.best is None else cost(collector.best),
               "seconds": time.monotonic() - started}
        result.history.append(row)
        if progress:
            print(f"round={row['round']} relaxed={row['relaxed_status']} "
                  f"violations={len(bad)} added={len(added)}/{len(pairs)} "
                  f"feasible_miles={row['feasible_miles']} bound={bound / SCALE:.1f}", flush=True)
        if status == cp_model.INFEASIBLE:
            if collector.best is not None:
                raise RuntimeError("A feasible solution is held but the relaxed problem is INFEASIBLE")
            result.status = "INFEASIBLE"
            break
        if collector.best is not None and bound >= collector.best_integer - 1e-6:
            result.status = "OPTIMAL"
            break
        if status == cp_model.OPTIMAL and not bad:
            result.status = "OPTIMAL"
            break
        if sol is not None and deadline > time.monotonic():
            # it may violate added constraints, but a hint is not a hard constraint.
            set_hint(model, u, z, sol)
    if collector.best is not None:
        result.sol, result.miles = collector.best, cost(collector.best)
        if result.status != "OPTIMAL":
            result.status = "FEASIBLE"
    result.bound = bound / SCALE
    result.added_pairs = len(added)
    result.seconds = time.monotonic() - started
    return result


def solve(d2, d3, time_limit=60.0, workers=8, hint=None, log=False, round_limit=5.0):
    """Return (sol, status, miles, bound) as in u_only_test."""
    result = solve_detailed(d2, d3, time_limit, workers, hint, log, round_limit)
    return result.sol, result.status, result.miles, result.bound


def show(sol, day):
    """Print the assignment in date order"""
    for d in sorted(set(day.values())):
        ms = [m for m in MATCHES if day[m] == d]
        cells = ", ".join(f"{m[0]}{m[1]}-{m[2]} @ {VENUES[sol[m]]}" for m in sorted(ms))
        print(f"  6/{d + 10:02d}  {cells}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pattern", type=int, default=0, help="index of the 593 representatives to solve")
    ap.add_argument("--tl", type=float, default=60.0, help="time limit (seconds)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--round-tl", type=float, default=5.0, help="time limit per solve round (seconds); doubled for the next round if no solution")
    ap.add_argument("--log", action="store_true", help="detailed CP-SAT log")
    a = ap.parse_args()

    reps = representatives()
    if not 0 <= a.pattern < len(reps):
        ap.error(f"--pattern must be 0-{len(reps) - 1}")
    if a.tl <= 0 or a.round_tl <= 0 or a.workers < 1:
        ap.error("--tl, --round-tl, --workers must be positive")
    d2, d3 = reps[a.pattern]
    print(f"Pattern #{a.pattern}: " + " ".join(f"{g}{d2[g]},{d3[g]}" for g in GROUPS) + "\n")
    t0 = time.time()
    result = solve_detailed(d2, d3, a.tl, a.workers, log=a.log,
                            round_limit=a.round_tl, progress=True)
    sol, st, obj, lb = result.sol, result.status, result.miles, result.bound
    print(f"status={st}  {time.time() - t0:.1f}s")
    print(f"iterations={result.rounds}  added pairs={result.added_pairs}/{result.total_pairs}")
    if sol is None:
        print(f"No feasible solution of the original problem (lower bound {lb:,.1f}; relaxed solutions are not reported)")
        return
    print(f"Total travel distance = {obj:,.1f} miles   lower bound = {lb:,.1f}\n")
    show(sol, day_map(d2, d3))


if __name__ == "__main__":
    main()
