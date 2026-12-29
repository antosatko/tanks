"""Writes the maps: assets/maps/<id>.json, .height and .ground, and index.json.

Usage: python tools/maps/build.py [--check] [--draw] [map id ...]

`--check` and `--draw` also run check.py and draw.py on what was written. After a change
to houses.py or the list of borrowed models, run props.py first.
"""

import importlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import check
import draw
from land import OUT

MAPS = ["chmelnice", "cihelna", "vylov", "sklepy", "zimnik", "uhelna", "hradby", "vrty", "pristav"]


def one(job):
    name, flags = job
    importlib.import_module(name).build().write()
    if "--draw" in flags:
        draw.draw(name)
    return check.check(name) if "--check" in flags else None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    wanted = [a for a in sys.argv[1:] if a not in flags] or MAPS
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.json").write_text(json.dumps(sorted(MAPS)) + "\n", encoding="utf-8")
    with ProcessPoolExecutor(3) as pool:
        reports = [r for r in pool.map(one, [(name, flags) for name in wanted]) if r]
    sys.exit(check.show(reports))
