#!/usr/bin/env python3
"""Read the results of phase N and turn the schedules not closed as INFEASIBLE into the todo and submit file of phase N+1.

  python3 next_phase.py 1 900     # those not closed in pass 1, with 900 s -> writes todo_ph2.txt and prove_ph2.sub and submits
  python3 next_phase.py 2 3600    # the rest of pass 2, with 3600 s
  python3 next_phase.py --summary # summary of all phases (proved, new record, undecided)
"""
import glob, json, os, subprocess, sys

def load(ph):
    out = {}
    for f in glob.glob(f"results_prove/ph{ph}_p*.json"):
        p = int(os.path.basename(f)[len(f"ph{ph}_p"):-5])
        try: r = json.load(open(f))["result"]
        except Exception: continue
        out[p] = r
    return out

def summary():
    proved, found, open_ = set(), {}, set()
    for ph in (1, 2, 3):
        for p, r in load(ph).items():
            st = r.get("status")
            if st == "INFEASIBLE": proved.add(p)
            elif r.get("miles") is not None and r["miles"] < 29552.1 - 1e-6: found[p] = r["miles"]
            else: open_.add(p)
    open_ -= proved
    todo1 = [int(x) for x in open("todo_ph1.txt").read().split()]
    print(f"Targets {len(todo1)}: proved {len(proved)}, new record {len(found)} {found or ''}, undecided {len(open_)}, not run {len(set(todo1) - proved - open_ - set(found))}")

def main():
    if sys.argv[1] == "--summary": return summary()
    ph, tl = int(sys.argv[1]), int(sys.argv[2])
    prev = [int(x) for x in open(f"todo_ph{ph}.txt").read().split()]
    res = load(ph)
    missing = [p for p in prev if p not in res]
    if missing: print(f"Phase {ph} still has {len(missing)} results missing (e.g. {missing[:5]}). Run this after all have finished"); return
    rest = [p for p in prev if res[p].get("status") != "INFEASIBLE"]
    new = [p for p in rest if res[p].get("miles") is not None and res[p]["miles"] < 29552.1 - 1e-6]
    if new: print("* Schedules with a solution below 29,552.1:", new)
    nx = ph + 1
    open(f"todo_ph{nx}.txt", "w").write("\n".join(map(str, rest)) + "\n")
    sub = open("prove_ph1.sub").read().replace("300 12 1", f"{tl} 12 {nx}").replace("ph1_", f"ph{nx}_").replace("prove_ph1", f"prove_ph{nx}") \
        .replace("+phase_i                = 1", f"+phase_i                = {nx}").replace("todo_ph1.txt", f"todo_ph{nx}.txt")
    open(f"prove_ph{nx}.sub", "w").write(sub)
    print(f"Phase {ph}: proved {len(prev) - len(rest)} of {len(prev)}, the remaining {len(rest)} go to phase {nx} ({tl} s)")
    print(subprocess.run(["condor_submit", f"prove_ph{nx}.sub"], capture_output=True, text=True).stdout.strip().splitlines()[-1])

if __name__ == "__main__":
    main()
