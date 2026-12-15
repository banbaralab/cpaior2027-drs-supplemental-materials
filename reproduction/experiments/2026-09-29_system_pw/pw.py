# -*- coding: utf-8 -*-
"""Build parallel-world instances. The numbers of teams and venues and the schedule are the same as the real data; only the venue locations (distances) and the host-country fixings change.

  python pw.py            # writes instances/real.json and pw01-pw10 (fixed random seed; the same output every run)

Kinds (3-4 instances each)
  perm : permute the coordinates of the 16 real venues among the venue names (same set of distances; the host country's fixed venues move elsewhere)
  rand : place 16 points uniformly in a North American range (latitude 20-49, longitude -123 to -71). Fixed venues use the same indices as the real data (0,1 / 3,4 / 6,5)
  host : keep the real coordinates and re-pick at random the fixed venues of the 3 host-country teams (the R1/R3 venue and the R2 venue; the 6 venues are distinct)
"""
import random
from pathlib import Path
from wc import Instance, REAL_COORDS, REAL_HOST, NV

HERE = Path(__file__).resolve().parent
OUT = HERE / "instances"


def perm_instance(k, seed):
    rng = random.Random(seed); names = list(REAL_COORDS); pts = [REAL_COORDS[v] for v in names]; rng.shuffle(pts)
    return Instance.from_coords(f"pw{k:02d}_perm", dict(zip(names, pts)), REAL_HOST, f"permuted coordinates (seed {seed})")


def rand_instance(k, seed):
    rng = random.Random(seed)
    coords = {f"V{i:02d}": (round(rng.uniform(20, 49), 4), round(rng.uniform(-123, -71), 4)) for i in range(NV)}
    names = list(coords)
    host = {"A10": names[0], "A20": names[1], "A30": names[0], "B10": names[3], "B20": names[4], "B30": names[4],
            "C10": names[6], "C20": names[5], "C30": names[6]}
    return Instance.from_coords(f"pw{k:02d}_rand", coords, host, f"16 uniform random points in North America (seed {seed})")


def host_instance(k, seed):
    rng = random.Random(seed); names = list(REAL_COORDS); pick = rng.sample(names, 6)
    host = {"A10": pick[0], "A20": pick[1], "A30": pick[0], "B10": pick[2], "B20": pick[3], "B30": pick[2],
            "C10": pick[4], "C20": pick[5], "C30": pick[4]}
    return Instance.from_coords(f"pw{k:02d}_host", REAL_COORDS, host, f"re-picked host-country fixed venues (seed {seed})")


def main():
    OUT.mkdir(exist_ok=True)
    insts = [Instance.real()]
    insts += [perm_instance(1, 101), perm_instance(2, 102), perm_instance(3, 103)]
    insts += [rand_instance(4, 204), rand_instance(5, 205), rand_instance(6, 206), rand_instance(7, 207)]
    insts += [host_instance(8, 308), host_instance(9, 309), host_instance(10, 310)]
    for inst in insts:
        inst.save(OUT / f"{inst.name}.json")
        hs = ", ".join(f"{k}:{v}" for k, v in sorted(inst.host.items()))
        print(f"{inst.name:12s} {inst.note}  fixed: {hs}")


if __name__ == "__main__":
    main()
