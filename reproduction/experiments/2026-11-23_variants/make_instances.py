# -*- coding: utf-8 -*-
"""#58: build instances (variants) that differ from 2026WC only in the venue coordinates.

  ../../.venv/bin/python make_instances.py     ->  instances/var01.json - var50.json and real.json, condor/var_inst.tgz

Built in the same way as rand of the 9/29 parallel worlds (../2026-09-29_system_pw/pw.py):
the 16 venues are redrawn uniformly at random within North America (latitude 20 to 49, longitude -123 to -71).
The number of teams, the groups, the number of matches, the scheduling rules and the indices of the hosts' fixed venues (0,1 / 3,4 / 6,5) are as in the real instance.
Random seeds are fixed to 5801-5850 (every run produces the same instances).
"""
import random, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "../2026-09-29_system_pw"))
from wc import Instance, NV

N = 50
SEED0 = 5800


def variant(k):
    seed = SEED0 + k
    rng = random.Random(seed)
    coords = {f"V{i:02d}": (round(rng.uniform(20, 49), 4), round(rng.uniform(-123, -71), 4)) for i in range(NV)}
    v = list(coords)
    host = {"A10": v[0], "A20": v[1], "A30": v[0], "B10": v[3], "B20": v[4], "B30": v[4], "C10": v[6], "C20": v[5], "C30": v[6]}
    return Instance.from_coords(f"var{k:02d}", coords, host, f"venue coordinates of 2026WC redrawn uniformly at random within North America (seed {seed})")


def main():
    out = HERE / "instances"
    out.mkdir(exist_ok=True)
    insts = [Instance.real()] + [variant(k) for k in range(1, N + 1)]
    for inst in insts:
        inst.save(out / f"{inst.name}.json")
    # bundle sent to the cluster (contains inst/<name>.json). Excludes macOS extended attributes
    stage = HERE / "condor" / "inst"
    stage.mkdir(parents=True, exist_ok=True)
    for inst in insts:
        (stage / f"{inst.name}.json").write_text((out / f"{inst.name}.json").read_text())
    subprocess.run(["tar", "czf", "var_inst.tgz", "inst"], cwd=HERE / "condor", check=True,
                   env={"COPYFILE_DISABLE": "1", "PATH": "/usr/bin:/bin"})
    print(f"{len(insts)} instances (real + var01-var{N:02d}) -> {out}, condor/var_inst.tgz")


if __name__ == "__main__":
    main()
