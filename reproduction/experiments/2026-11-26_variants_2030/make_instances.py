"""Create the instances of 2030WC with relocated venues (Sect. 5.4 of the paper).

  python make_instances.py     ->  instances/wc2030_64.json and var30_01.json - var30_50.json

As for 2026WC (../2026-11-23_variants/make_instances.py), only the coordinates of the venues change:
the 20 venues in Europe and Africa (Spain 11, Portugal 3, Morocco 6) are redrawn uniformly at random
within latitude 28 to 44 and longitude -16 to 3, the box around the real 20 venues.
The 3 venues in South America (the centenary matches in Montevideo, Buenos Aires, and Asuncion) are kept.
Teams, groups, matches, day rules, venue loads, and the fixed venues are those of 2030WC.
The random seeds are 6201 to 6250, so every run gives the same instances.
"""
import json, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "../2026-10-13_wc2030"))
from wcg import Instance

N = 50
SEED0 = 6200
BASE = HERE / "../2026-10-13_wc2030/instances/wc2030_64.json"
LAT = (28, 44)
LON = (-16, 3)


def variant(k):
    seed = SEED0 + k
    rng = random.Random(seed)
    j = json.loads(BASE.read_text())
    nmain = j["meta"]["main_venues"]
    assert nmain == 20 and len(j["venues"]) == 23
    coords = {}
    for i, v in enumerate(j["venues"]):
        if i < nmain:
            coords[v] = (round(rng.uniform(*LAT), 4), round(rng.uniform(*LON), 4))
        else:
            coords[v] = tuple(j["coords"][v])  # the 3 venues in South America are kept
    meta = dict(j["meta"]); meta["variant_seed"] = seed
    meta["coords_source"] = (f"the 20 venues in Europe and Africa redrawn uniformly at random within latitude {LAT} "
                             f"and longitude {LON} (seed {seed}); the 3 venues in South America are the real ones")
    st = dict(j["structure"]); st["name"] = f"var30_{k:02d}"
    return Instance.from_coords(f"var30_{k:02d}", st, coords, j["host"],
                                f"venue coordinates of the 20 venues in Europe and Africa of 2030WC (wc2030_64) "
                                f"redrawn uniformly at random (seed {seed})", meta, j["fixed"])


def main():
    out = HERE / "instances"
    out.mkdir(exist_ok=True)
    insts = [Instance.load(BASE)] + [variant(k) for k in range(1, N + 1)]
    for inst in insts:
        inst.save(out / f"{inst.name}.json")
    print(f"{len(insts)} instances (wc2030_64 + var30_01 - var30_{N:02d}) -> {out}")


if __name__ == "__main__":
    main()
