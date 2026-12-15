# -*- coding: utf-8 -*-
"""Count how many ways there are to assign the days.

Round 1 days are fixed by the anchoring of Sect. 5.1,
so only rounds 2 and 3 have freedom.
By constraint (4) the 2 matches of the same group are always on the same day, so we decide the round 2 and round 3 days of each group.
A schedule is given by 24 numbers: "the R2 day d2(g) of group g" and "the R3 day d3(g)".

Reflects constraints (1)(2)(4)(6)
(1)(2)(4) are satisfied by the problem setup, so only (6) is applied here.

"""
from itertools import product
from collections import Counter

GROUPS = list("ABCDEFGHIJKL")

# Round 1 days (fixed). 6/11 is day 1
R1 = {"A": (1, 1), "B": (2, 3), "C": (2, 3), "D": (3, 3), "E": (4, 4), "F": (4, 4),
      "G": (5, 5), "H": (5, 5), "I": (6, 6), "J": (6, 6), "K": (7, 7), "L": (7, 7)}
D2 = list(range(8, 14))     # R2 is 6/18-6/23
D3 = list(range(14, 18))    # R3 is 6/24-6/27

# Sect. 4 host-country fixed days
FIX2 = {"A": 8, "B": 8, "C": 9}
FIX3 = {"A": 14, "B": 14, "C": 15}

def days_R2(g):
    """(6a) 5-7 days after each of the 2 R1 matches (intersection of the 2 windows = [b+5, a+7])"""
    a, b = R1[g]                                  # a <= b
    w = [d for d in D2 if b + 5 <= d <= a + 7]
    return [d for d in w if d == FIX2[g]] if g in FIX2 else w

def days_R3(g, d2):
    """(6b) 4-6 days after R2"""
    w = [d for d in D3 if d2 + 4 <= d <= d2 + 6]
    return [d for d in w if d == FIX3[g]] if g in FIX3 else w

SWAPS = [("E", "F"), ("G", "H"), ("I", "J"), ("K", "L")]

def patterns():
    """Enumerate all feasible schedules (6,042). Each element is a pair of (d2, d3) dicts"""
    out = []
    for c2 in product(*[days_R2(g) for g in GROUPS]):
        # (2a) R2 has 4 matches a day = exactly 2 groups a day
        if Counter(c2) != Counter({d: 2 for d in D2}):
            continue
        d2 = dict(zip(GROUPS, c2))
        for c3 in product(*[days_R3(g, d2[g]) for g in GROUPS]):
            # (2b) R3 has 6 matches a day = exactly 3 groups a day
            if Counter(c3) != Counter({d: 3 for d in D3}):
                continue
            out.append((d2, dict(zip(GROUPS, c3))))
    return out

def canon(d2, d3):
    """Return the lexicographically smallest key among the 16 swaps of (E,F)(G,H)(I,J)(K,L)"""
    best = None
    for bits in product((0, 1), repeat=4):
        pm = {g: g for g in GROUPS}
        for bit, (a, b) in zip(bits, SWAPS):
            if bit:
                pm[a], pm[b] = b, a
        key = tuple((d2[pm[g]], d3[pm[g]]) for g in GROUPS)
        best = key if best is None or key < best else best
    return best

def representatives():
    """Return the 593 representatives modulo symmetry.

    Take the first one met in each orbit (within an orbit the schedules differ only by relabeling,
    so the venue-assignment subproblem is equivalent whichever is the representative).
    """
    seen, out = set(), []
    for d2, d3 in patterns():
        k = canon(d2, d3)
        if k in seen:
            continue
        seen.add(k)
        out.append((d2, d3))
    return out

def main():
    pats = patterns()
    reps = representatives()
    print(f"\nfeasible day schedules    : {len(pats):,}")
    print(f"representatives mod symmetry: {len(reps):,}")

if __name__ == "__main__":
    main()
