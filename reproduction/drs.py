# -*- coding: utf-8 -*-
"""Command-line front end of DRS (Decompose, Rank, Solve) with the settings of the paper.

  python drs.py check  INSTANCE.json                     # read an instance and count its candidate day schedules
  python drs.py run    INSTANCE.json --time 1800 --out result.json [--threads 12] [--procs 6] [--seed 1]
  python drs.py show   result.json INSTANCE.json [--csv schedule.csv]   # print the schedule found
  python drs.py export INSTANCE.json OUT.json            # write an instance with all its parameters spelled out

`run` calls experiments/2026-11-11_rollgrow/system14.py, the program used in the paper, with the options of the
paper. See how_to_use_DRS.pdf at the top of this repository.
"""
import argparse, csv, json, subprocess, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE / "experiments"
sys.path.insert(0, str(EXP / "2026-10-13_wc2030"))
from wcg import Instance, TEAMS_OF, parse_key, cost  # noqa: E402

PAPER_OPTIONS = ["--model", "group", "--patience-w", "0", "--focus-cap", "0", "--focus-round", "0", "--rotate", "0",
                 "--max-tie", "0", "--roll-gap", "1", "--roll-tl1", "100", "--roll-grow", "100"]


def cmd_check(a):
    inst = Instance.load(a.instance); S = inst.S
    print(f"instance {inst.name}: {len(S.groups)} groups, {S.nv} venues, {S.ndays} days, {len(S.matches)} matches")
    pats = list(S.patterns()); reps = S.representatives()
    print(f"candidate day schedules: {len(pats):,}, after merging exchangeable groups: {len(reps):,}")
    if not reps:
        print("no candidate satisfies the day constraints: check r1, d2, d3, r2_per_day, r3_per_day, gap12, gap23, and host")


def cmd_run(a):
    seed_base = (a.seed - 1) * 10000
    cmd = [sys.executable, str(EXP / "2026-11-11_rollgrow" / "system14.py"), "--instance", str(Path(a.instance).resolve()),
           "--budget", str(a.time), "--workers", str(a.threads), "--procs", str(a.procs),
           "--seed-base", str(seed_base), "--out", str(Path(a.out).resolve())] + PAPER_OPTIONS
    sys.exit(subprocess.call(cmd))


def cmd_show(a):
    J = json.loads(Path(a.result).read_text()); inst = Instance.load(a.instance); S = inst.S
    b = J["best"]
    sol = {parse_key(k): int(v) for k, v in b["sol"].items()}
    days = {parse_key(k): int(v) for k, v in b["days"].items()}
    teams = (inst.meta or {}).get("teams", {})
    rows = []
    for m in sorted(S.matches, key=lambda m: (days[m], m)):
        g, r, i = m; t1, t2 = TEAMS_OF[(r, i)]
        name = lambda t: teams[g][t - 1] if g in teams else f"{g}{t}"
        rows.append({"day": days[m], "group": g, "round": r, "match": f"{name(t1)} - {name(t2)}", "venue": inst.venues[sol[m]]})
    w = max(len(x["match"]) for x in rows)
    print(f"{'day':>3}  grp  rnd  {'match':<{w}}  venue")
    for x in rows:
        print(f"{x['day']:>3}  {x['group']:^3}  {x['round']:^3}  {x['match']:<{w}}  {x['venue']}")
    print(f"total travel distance: {cost(S, sol, inst.dist):,.1f} miles (candidate #{b['pattern']}, verified: {J.get('verified')})")
    print("matches per venue:", dict(sorted(Counter(inst.venues[s] for s in sol.values()).items())))
    if a.csv:
        with open(a.csv, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
        print(f"written to {a.csv}")


def cmd_export(a):
    Instance.load(a.instance).save(a.out)
    print(f"written to {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="read an instance and count its candidates"); p.add_argument("instance")
    p = sub.add_parser("run", help="run DRS with the settings of the paper")
    p.add_argument("instance"); p.add_argument("--time", type=float, required=True, help="time budget in seconds")
    p.add_argument("--out", required=True, help="result file (JSON)")
    p.add_argument("--threads", type=int, default=12, help="CP-SAT workers per subproblem (paper: 12)")
    p.add_argument("--procs", type=int, default=6, help="parallel processes for the LP bounds of the ranking (paper: 6)")
    p.add_argument("--seed", type=int, default=1, help="run number; seeds of the paper are 1, 2, 3")
    p = sub.add_parser("show", help="print the schedule in a result file")
    p.add_argument("result"); p.add_argument("instance"); p.add_argument("--csv", help="also write the schedule to this CSV file")
    p = sub.add_parser("export", help="write an instance with all its parameters spelled out")
    p.add_argument("instance"); p.add_argument("out")
    a = ap.parse_args()
    {"check": cmd_check, "run": cmd_run, "show": cmd_show, "export": cmd_export}[a.cmd](a)


if __name__ == "__main__":
    main()
