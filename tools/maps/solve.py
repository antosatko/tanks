"""Finds, for a map whose halves differ, the points both teams reach by equally long ways
(KEYS) and pairs of hidden firing spots (ANGLES), and prints them for its script.

Usage: python tools/maps/solve.py <map id>
"""

import math
import sys
import time

import numpy as np

from check import HALF_TANK, HEAVY
from world import World, walk


def solve(id, seed=5, pairs=3):
    w = World(id)
    free = w.free(HALF_TANK)
    graph = w.graph(free, metres=True)
    rng = np.random.default_rng(seed)
    pos = [[w.node(*s["pos"], free) for s in t["spawns"]] for t in w.map["teams"]]
    # From the middle of the spawns; ways are as long there as back, but for one-way drops.
    mids = [p[int(np.argmin([sum(math.hypot(w.X.flat[a] - w.X.flat[b], w.Z.flat[a] - w.Z.flat[b]) for b in p) for a in p]))] for p in pos]
    away = [w.times(graph, n) for n in mids]
    heavy = w.graph(free, *HEAVY)
    slow = [w.times(heavy, n) for n in mids]
    print("KEYS = [")
    for route in w.map["routes"]:
        x, z, s = walk(route["points"], 3)
        cells = [int(round((b + w.half) / w.step)) * w.n + int(round((a + w.half) / w.step)) for a, b in zip(x, z)]
        # As even as may be in metres and in a heavy tank's seconds.
        gap = [max(abs(away[0][c] - away[1][c]) / 0.04 / away[0][c], abs(slow[0][c] - slow[1][c]) / 0.1 / slow[0][c]) if np.isfinite(away[0][c] + away[1][c]) else 1e9 for c in cells]
        k = int(np.argmin(gap))
        print(f'    ("{route["name"]}", ({x[k]:.0f}, {z[k]:.0f}), ({x[k]:.0f}, {z[k]:.0f})),  # {away[0][cells[k]]:.0f}/{away[1][cells[k]]:.0f} m, {slow[0][cells[k]]:.0f}/{slow[1][cells[k]]:.0f} s')
    print("]")
    lanes = np.vstack([np.stack(walk(r["points"], 10)[:2], 1) for r in w.map["routes"]])
    name = [r["name"] for r in w.map["routes"] for _ in walk(r["points"], 10)[0]]
    dirs = np.gradient(lanes, axis=0)
    level = lambda p: float(w.at(w.h, *p))
    found = [[], []]
    end = time.time() + 25
    while time.time() < end and min(map(len, found)) < 60:
        i = int(rng.integers(3, len(lanes) - 3))
        target = lanes[i]
        a, far = rng.uniform(0, 2 * math.pi), rng.uniform(60, 200)
        spot = (round(float(target[0] + far * math.cos(a))), round(float(target[1] + far * math.sin(a))))
        if max(map(abs, spot)) > w.half - 20 or not free[int(round((spot[1] + w.half) / w.step)), int(round((spot[0] + w.half) / w.step))] or w.at(w.room, *spot) < 3 or np.hypot(*(lanes - spot).T).min() < 16:
            continue
        along = math.atan2(dirs[i][1], dirs[i][0])
        side = abs(math.degrees(math.asin(math.sin(a - along))))
        drop = level(spot) - level(target)
        if side < 42 or math.degrees(math.atan2(drop + 0.6, far)) > 6:
            continue
        cell = int(round((spot[1] + w.half) / w.step)) * w.n + int(round((spot[0] + w.half) / w.step))
        ways = [d[cell] for d in away]
        if not np.isfinite(ways).all() or min(ways) > 520 or min(ways) < 180 or not w.shot(spot, tuple(target)):
            continue
        near = lanes[np.hypot(*(lanes - spot).T) < 250]
        noticed = np.mean([w.shot(p, spot, 2.4, 1.5) for p in near])
        if noticed < 0.24:
            team = int(ways[1] < ways[0])
            found[team].append((noticed, ways[team], spot, (round(float(target[0])), round(float(target[1]))), name[i]))
    taken = []
    print("ANGLES = [")
    every = sorted(((a[0] + b[0], a, b) for a in found[0] for b in found[1] if abs(a[1] - b[1]) / min(a[1], b[1]) < 0.012), key=lambda q: q[0])
    for _, a, b in every:
        if all(math.dist(q[2], t) > 90 for q in (a, b) for t in taken) and math.dist(a[2], b[2]) > 90:
            taken += [a[2], b[2]]
            for t, q in enumerate((a, b)):
                print(f'    ("{q[4]}", {t}, {q[2]}, {q[3]}),  # {q[1]:.0f} m, seen by {q[0]:.0%}')
            if len(taken) >= 2 * pairs:
                break
    print("]")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    solve(sys.argv[1])
