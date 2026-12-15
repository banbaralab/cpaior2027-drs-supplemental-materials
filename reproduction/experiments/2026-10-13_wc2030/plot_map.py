"""Draw the venue map of hypothetical 2030 (20 venues in the Iberian Peninsula + Morocco + Canary Islands, and 3 in South America).

  ../../.venv/bin/python plot_map.py → results/map_2030.png / .pdf
"""
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Label offsets (city name -> offset in points)
OFF = {"Bilbao": (-34, 4), "San Sebastián": (4, 4), "Cornellà": (4, -9), "Barcelona": (4, 3), "Rabat": (-30, 5), "Benslimane": (3, -10),
       "Fez": (5, 2), "Agadir": (5, -3), "Marrakech": (5, 2), "Las Palmas": (5, 2), "Lisbon": (-28, -9), "Madrid": (5, 3), "Porto": (5, 2),
       "Vigo": (5, 2), "Valencia": (5, -8), "Buenos Aires": (-70, 6), "Montevideo": (5, -8), "Asunción": (5, 2)}


def main():
    inst = json.load(open(HERE / "instances/wc2030.json"))
    raw = json.load(open(HERE / "data/venues_2030.json"))
    country = {f"{v['stadium']}, {v['city']}": v["country"] for v in raw["venues"]}
    status = {f"{v['stadium']}, {v['city']}": v["status"] for v in raw["venues"]}
    for c in raw["centenary"]:
        country[f"{c['stadium']}, {c['city']}"] = c["team"]
    fixed = set(inst["host"].values()) | set(inst["fixed"].values())
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    COL = {"Spain": "#d94a2b", "Portugal": "#2a7d3f", "Morocco": "#b7791f", "Uruguay": "#2a78d6", "Argentina": "#2a78d6", "Paraguay": "#2a78d6"}
    GRID, SURF, TXT, TXT2 = "#e6e5e1", "#fcfcfb", "#0b0b0b", "#52514e"
    plt.rcParams.update({"font.family": "Hiragino Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
                         "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 5.0), gridspec_kw={"width_ratios": [2.6, 1]})
    panels = ((ax1, ((-17.0, 4.5), (27.0, 44.5)), "Europe and Africa: 20 venues (Spain 11, Portugal 3, Morocco 6)"),
              (ax2, ((-60.5, -54.5), (-36.0, -24.0)), "South America: 3 venues (1 match each)"))
    for ax, (lonr, latr), title in panels:
        bycity = defaultdict(list)
        for name, (lat, lon) in inst["coords"].items():
            if not (lonr[0] <= lon <= lonr[1] and latr[0] <= lat <= latr[1]): continue
            c = COL[country[name]]; st = status.get(name, "")
            mk = "*" if name in fixed else "o"; ms = 14 if name in fixed else 7
            ax.plot(lon, lat, mk, color=c, ms=ms, mec="white", mew=0.6, alpha=0.55 if st == "applied" else 1.0, zorder=3)
            city = name.split(",")[1].strip(); bycity[city].append((name, lat, lon, st))
        for city, items in bycity.items():
            name, lat, lon, st = items[0]
            lab = city + (f" ({len(items)})" if len(items) > 1 else "") + (" (applied)" if st == "applied" else "")
            ax.annotate(lab, (lon, lat), xytext=OFF.get(city, (4, 3)), textcoords="offset points", fontsize=7.5, color=TXT2)
        ax.set_xlim(*lonr); ax.set_ylim(*latr); ax.set_aspect(1 / 0.8); ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
        ax.set_title(title, loc="left", color=TXT, fontsize=10); ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker="o", ls="", color=COL[k], label=k) for k in ("Spain", "Portugal", "Morocco")]
    h += [Line2D([], [], marker="*", ls="", color=TXT2, ms=11, label="Venue of a fixed match (★)"), Line2D([], [], marker="o", ls="", color=COL["Spain"], alpha=0.5, label="Replacement application (excluded in the 18-venue version)")]
    ax1.legend(handles=h, frameon=False, fontsize=7.5, loc="upper left", labelcolor=TXT2)
    fig.suptitle("Hypothetical 2030: 23 venues (number in parentheses = venues in the same city)", x=0.02, ha="left", color=TXT, fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(HERE / "results/map_2030.png", dpi=160); fig.savefig(HERE / "results/map_2030.pdf")
    print(HERE / "results/map_2030.png")


if __name__ == "__main__":
    main()
