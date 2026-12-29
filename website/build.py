#!/usr/bin/env python3
"""Refreshes the website's data from the game's files.

    python website/build.py

Writes tanks.json (stats, facts and duels of every tank), armour/<id>.json
(the plates for the 3D viewer) and maps.json. The pictures in img/ are renders
of the game's models. Texts about single tanks stand in about.json.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True
import balance  # noqa: E402


def read(path):
    return json.loads(Path(path).read_text("utf-8"))


def write(path, data):
    """One record per line, so that changes stay readable."""
    lines = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in data)
    Path(path).write_text(f"[\n{lines}\n]\n", "utf-8", newline="\n")


def plates(tank):
    """All plates in the hull's frame, in mm: flat corner list and thickness."""
    at = balance.offsets(tank)
    out = []
    for group in tank["armor"]:
        off = at.get(group["node"], (0, 0, 0))
        pts = [[round((p[i] + off[i]) * 1000) for i in range(3)] for p in group["points"]]
        out.append({"node": group["node"], "layer": group["layer"], "points": [x for p in pts for x in p],
                    "tris": [x for t in group["tris"] for x in t[:3]], "thick": [t[3] for t in group["tris"]]})
    for m in tank["modules"]:
        if m["kind"].startswith("track"):
            out.append({"node": m["node"], "layer": "track", "box": [round(x * 1000) for x in (*m["min"], *m["max"])]})
    return out


def main():
    folder = ROOT / "assets/tanks"
    texts = read(HERE / "about.json")
    (HERE / "armour").mkdir(exist_ok=True)
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        entries = balance.load(folder, pool)
        times = balance.fights(entries, 0, pool)
    out = []
    for e in entries:
        i = e["stats"]["id"]
        tank, stats = read(folder / f"{i}.json"), read(folder / f"{i}.stats.json")
        write(HERE / "armour" / f"{i}.json", plates(tank))
        lo, hi = tank["bounds"]["min"], tank["bounds"]["max"]
        duels = [{"id": b, "front": round(t["front"][1]), "side": round(t["side"][1]),
                  "back": round(times[b, a]["front"][1])} for (a, b), t in times.items() if a == i]
        out.append({
            **stats, "name": tank["name"], "about": texts["about"][i], "why": texts["why"].get(i, ""), "mass": tank["mass"],
            "size": [round(hi[k] - lo[k], 2) for k in (2, 0, 1)], "engine": tank["engine"],
            "turning": any(t["yaw"][1] - t["yaw"][0] >= 360 for t in tank["turrets"]),
            "mounts": [{k: g[k] for k in ("kind", "caliber", "turret", "pitch", "yaw", "barrel")} for g in tank["guns"]],
            "turrets": [t["yaw"] for t in tank["turrets"]],
            "plates": e["plates"], "open": {k: round(v, 3) for k, v in e["open"].items()}, "duels": duels,
        })
    write(HERE / "tanks.json", out)
    maps = []
    for i in read(ROOT / "assets/maps/index.json"):
        m = read(ROOT / f"assets/maps/{i}.json")
        maps.append({"id": i, "name": m["name"], "about": m["about"], "across": round((m["size"] - 1) * m["cell"]),
                     "look": m["look"], "routes": [r["name"] for r in m["routes"]]})
    write(HERE / "maps.json", maps)
    print(len(out), "tanks,", len(maps), "maps")


if __name__ == "__main__":
    main()
