"""Finds places for playing around vision and keeps them in vision.json, from which `Land.hides`
plants their bushes. Each place is a dict:

kind    "gun": the tank stands 21 m behind the bushes, where a shot does not give it away, and
        rolls up to them to look; "scout": it sits right behind them and only looks
team    whose it is, 0 or 1; it lies nearer to that team
spot    where the tank stands; `target` the middle of the lane it looks at
back    where it falls back to, out of sight of all of that lane
answer  where the other team sees and shells it past the bushes; `exposed` the share of the
        ground by the lanes, 60 to 260 m off, from which that works
metres  of lane in view; `way` how far it is for its team, `foe` how far `answer` is for the other;
        `open` metres of the way in that the lane sees; `scale` larger bushes than usual, set by hand
        where `cargo run -p tanks-sim --example bushes` shows tall tanks above them

Usage: python tools/maps/vision.py <map id> ...    searches built maps and writes their places"""

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

PLACES = Path(__file__).with_name("vision.json")
AHEAD = {"gun": 21.0, "scout": 6.0}  # metres from the tank to its bushes
# Where they stand across the view, and how large they are. One ray over or past them gives a tank
# away, so they must be taller than it and leave no gap.
SIDES = (-5.1, -1.7, 1.7, 5.1)
SCALE = 1.5
ARC = 13  # degrees to each side that they hide


def ahead(place):
    """Where the bushes of a place stand, and the way they look."""
    (x, z), (tx, tz) = place["spot"], place["target"]
    far = math.hypot(tx - x, tz - z)
    fx, fz = (tx - x) / far, (tz - z) / far
    k = AHEAD[place["kind"]]
    # Bent a little round the tank.
    return [(x + fx * (k - abs(s) * 0.2) - fz * s, z + fz * (k - abs(s) * 0.2) + fx * s) for s in SIDES], (fx, fz)


def cells(w, points):
    return tuple(np.clip(np.rint((points.T[::-1] + w.half) / w.step).astype(int), 0, w.n - 1))


def search(id):
    """Six places; where the ground gives too few that are open to 8% of what lies around, 4%
    must do, as long as they have an answer."""
    found = candidates(id, 0.08)
    if len(found) < 6:
        found = max(found, candidates(id, 0.04), key=len)
    return id, found


def candidates(id, least, guns=2, scouts=1):
    from check import HALF_TANK
    from world import World, walk

    w = World(id, step=2.0)
    # Rows of hops and vines hide whatever is behind them as well.
    for o in w.map["objects"]:
        if o["kind"] == "crush" and "hide" in o:
            for b in o["boxes"]:
                x, z, hx, hz, yaw = o["pos"][0], o["pos"][2], b["half"][0] * o["scale"], b["half"][2] * o["scale"], math.radians(o["yaw"] + b["yaw"])
                k = np.linspace(-1, 1, max(int(hx * 2 / w.step) * 2, 3)) * hx
                at = cells(w, np.stack([x + k * math.cos(yaw), z - k * math.sin(yaw)], 1))
                w.top[at] = np.maximum(w.top[at], o["pos"][1] + (b["center"][1] + b["half"][1]) * o["scale"])
    free = w.free(HALF_TANK + 0.5)
    routes = [np.stack(walk(r["points"], 2)[:2], 1) for r in w.map["routes"]]
    lines = np.vstack(routes)
    lane = np.zeros((w.n, w.n), bool)
    lane[cells(w, lines)] = True
    off = distance_transform_edt(~lane) * w.step
    bases = [np.array(t["base"]["pos"], float) for t in w.map["teams"]]
    home = [np.hypot(w.X - b[0], w.Z - b[1]) for b in bases]
    graph = w.graph(free, metres=True)
    mids = [w.node(*np.mean([s["pos"] for s in t["spawns"]], 0), free) for t in w.map["teams"]]
    way = [w.times(graph, n).reshape(w.n, w.n) for n in mids]
    paved = np.isin(w.at_kind(), [w.map["ground"]["kinds"].index(k) for k in ("road", "cobble", "dirt")])
    water = w.map["water"] if w.map["water"] is not None else -1e9
    planted = (w.room > 2.6) & (off > 6.5) & ~paved & (w.h > water + 0.3) & (w.slope < 0.27)

    g = dict(free=free, off=off, way=way, home=home, planted=planted, lane=lane, graph=graph, mids=mids, routes=routes, least=least)
    every = []
    step = 4
    grid = np.zeros((w.n, w.n), bool)
    grid[::step, ::step] = True
    for team in (0, 1):
        foe = 1 - team
        good = grid & free & (off > 13) & (off < 130) & (home[team] > 95) & (home[foe] > 260) & (way[team] < way[foe] * 1.02) & (w.slope < 0.2) & np.isfinite(way[team]) & np.isfinite(way[foe])
        spots = np.stack([w.X[good], w.Z[good]], 1)
        # What it may shoot at: lanes, but nobody's base.
        aims = (off < 3) & (home[foe] > 150) & (home[team] > 60)
        for kind, near, far in (("gun", 115, 330), ("scout", 100, 270)):
            for i in range(0, len(spots), 200):
                part = spots[i : i + 200]
                r, seen = w.visible(part[:, 0], part[:, 1], 2.1, 1.5, rays=72, reach=far, only=aims)
                count = (seen & (r > near)).sum(2)
                window = sum(np.roll(count, k, 1) for k in range(-2, 3))
                mean = sum(np.roll((seen & (r > near)) @ r, k, 1) for k in range(-2, 3)) / np.maximum(window, 1)
                # Bushes must find a place, and cover all of the tank as seen from the lane.
                a = np.arange(72) * math.tau / 72
                fx, fz, k = np.cos(a), np.sin(a), AHEAD[kind]
                x, z = part[:, 0, None], part[:, 1, None]
                fine = (window >= 6) & w.at(g["free"], x + fx * (k - 6), z + fz * (k - 6))
                level, eye = w.at(w.h, x, z), w.at(w.h, x + fx * mean, z + fz * mean) + 2.3
                for s in SIDES:
                    bx, bz = x + fx * (k - abs(s) * 0.2) - fz * s, z + fz * (k - abs(s) * 0.2) + fx * s
                    ground, t = w.at(w.h, bx, bz), k / np.maximum(mean, 1)
                    fine &= w.at(planted, bx, bz) & (ground < level + 0.45 + (eye - level - 0.5) * t) & (ground + 3.2 > level + 2.3 + (eye - level - 2.3) * t)
                for i_, k in zip(*np.nonzero(fine)):
                    every.append((int(window[i_, k]), kind, team, tuple(part[i_]), k * math.tau / 72))
    # Good views first, but from all over the map and not only its barest slope.
    rng = np.random.default_rng(3)
    every = [every[i] for i in rng.permutation(len(every))]
    every.sort(key=lambda q: -min(q[0], 12))
    found = {(t, k): [] for t in (0, 1) for k in ("gun", "scout")}
    tried, failed = {key: 0 for key in found}, []
    for count, kind, team, spot, way_ in every:
        mine = found[team, kind]
        if len(mine) >= 12 or tried[team, kind] >= 210 or any(math.dist(spot, q["spot"]) < 34 for q in mine) or sum(q[0] == (kind, team) and math.dist(spot, q[1]) < 14 for q in failed) > 2:
            continue
        place = judge(w, kind, team, spot, way_, g)
        tried[team, kind] += 1
        if place:
            mine.append(place)
        else:
            failed.append(((kind, team), spot))
    print(id, f"{len(every)} candidates, {sum(tried.values())} judged", {f"{k} {t + 1}": len(v) for (t, k), v in found.items()}, flush=True)
    return choose(found, {"gun": guns, "scout": scouts})


def judge(w, kind, team, spot, way_, g):
    """All about one place, or None if it breaks a rule."""
    foe = 1 - team
    f = np.array([math.cos(way_), math.sin(way_)])
    target = np.array(spot) + f * 190
    place = {"kind": kind, "team": team, "spot": [round(float(v)) for v in spot], "target": [round(float(v)) for v in target]}
    bushes, _ = ahead(place)
    level = float(w.at(w.h, *spot))
    if not all(w.at(g["planted"], *b) for b in bushes):
        return None
    look = np.array(spot) + f * (AHEAD[kind] - 6)
    if not w.at(g["free"], *look):
        return None
    # The lane it sees: from where it shoots, and from where it looks.
    r, seen = w.visible(spot[0], spot[1], 2.1, 1.5, rays=360, reach=330, only=g["off"] < 3)
    turn = np.arange(360) * math.tau / 360
    wide = np.abs((turn - way_ + math.pi) % math.tau - math.pi) < math.radians(ARC)
    rays, ds = np.nonzero(seen[0] & wide[:, None] & (r > 95))
    if len(rays) < 25:
        return None
    seen_at = np.stack([spot[0] + np.cos(turn[rays]) * r[ds], spot[1] + np.sin(turn[rays]) * r[ds]], 1)
    cells = np.unique(np.stack([np.rint((seen_at[:, 1] + w.half) / 6), np.rint((seen_at[:, 0] + w.half) / 6)], 1), axis=0)
    metres = len(cells) * 6
    centre = np.median(seen_at, 0)
    middle = seen_at[np.hypot(*(seen_at - centre).T).argmin()]
    if not 40 <= metres <= 300 or not w.shot(tuple(look), tuple(middle)):
        return None
    # A bush only hides what stands behind it as seen from there.
    far = float(np.hypot(*(middle - spot)))
    eye = float(w.at(w.h, *middle)) + 2.3
    for b in bushes:
        t = AHEAD[kind] / far
        ground = float(w.at(w.h, *b))
        if ground > level + 0.5 + (eye - level - 0.5) * t or ground + 3.2 < level + 2.3 + (eye - level - 2.3) * t:
            return None
    pick = seen_at[np.linspace(0, len(seen_at) - 1, 9).astype(int)]
    # What the lane sees of the ground round the place.
    looks = np.zeros((w.n, w.n), int)
    for p in pick:
        d, s = w.visible(p[0], p[1], 2.4, 2.3, rays=480, reach=420, stride=2.0)
        a = np.arange(480) * math.tau / 480
        i, k = np.nonzero(s[0])
        x, z = p[0] + np.cos(a[i]) * d[k], p[1] + np.sin(a[i]) * d[k]
        looks[tuple(np.unique(np.rint([(z + w.half) / w.step, (x + w.half) / w.step]).astype(int), axis=1))] += 1
    open_ = looks > 1
    dist = np.hypot(w.X - spot[0], w.Z - spot[1])
    hide = g["free"] & ~open_ & (w.slope < 0.35)
    # Not a single shaded cell: a tank's length of them.
    hide = distance_transform_edt(hide) * w.step > 3.9
    if not (hide & (dist < 52)).any():
        return None
    k = np.where(hide, dist, 1e9).argmin()
    back = (float(w.X.flat[k]), float(w.Z.flat[k]))
    # Who looks past the bushes.
    r, seen = w.visible(spot[0], spot[1], 2.0, 2.1, rays=180, reach=260, only=(g["off"] < 40) & g["free"])
    turn = np.arange(180) * math.tau / 180
    side = np.abs((turn - way_ + math.pi) % math.tau - math.pi)
    past = seen[0] & (side > math.radians(ARC + 14))[:, None] & (r > 60)
    x, z = spot[0] + np.cos(turn)[:, None] * r, spot[1] + np.sin(turn)[:, None] * r
    all_ = w.at((g["off"] < 40) & g["free"], x, z) & (r > 60)
    exposed = past.sum() / max(all_.sum(), 1)
    if not (g["least"] if kind == "gun" else 0.04) < exposed < 0.33:
        return None
    foes = np.where(past & (side > math.radians(ARC + 22))[:, None] & (w.at(g["home"][team], x, z) > 120), w.at(g["way"][foe], x, z), 1e9)
    k = foes.argmin()
    answer, reach = (float(x.flat[k]), float(z.flat[k])), float(foes.flat[k])
    own = float(w.at(g["way"][team], *spot))
    if reach > own * 1.45 or not w.shot(answer, spot, 2.1, 1.6):
        return None
    # The way in: the last 150 m, by the least seen ground.
    from scipy.sparse.csgraph import dijkstra
    from scipy.sparse import diags

    near = dist < 190
    dear = diags(np.where(open_.ravel(), 5.0, 1.0) * np.where(near.ravel(), 1.0, 1.0))
    start = w.node(*spot, g["free"])
    cost, before = dijkstra(dear @ g["graph"], indices=start, return_predecessors=True, limit=600)
    ring = (dist > 130) & (dist < 150) & np.isfinite(cost.reshape(w.n, w.n)) & (g["way"][team] < own + 15)
    if not ring.any():
        return None
    k = int(np.where(ring.ravel(), cost + g["way"][team].ravel(), np.inf).argmin())
    bare = 0.0
    while before[k] >= 0:
        q = before[k]
        if open_.flat[k]:
            bare += math.hypot(w.X.flat[k] - w.X.flat[q], w.Z.flat[k] - w.Z.flat[q])
        k = q
    if bare > 55:
        return None
    which = int(np.argmin([np.hypot(*(route - middle).T).min() for route in g["routes"]]))
    whole = lambda p: [round(float(v)) for v in p]
    return place | {
        "target": whole(middle), "back": whole(back), "answer": whole(answer), "lane": w.map["routes"][which]["name"],
        "metres": metres, "exposed": round(float(exposed), 2), "way": round(own), "foe": round(reach), "open": round(bare),
    }


def choose(found, wanted):
    """Pairs, one place for each team, of like worth and well apart."""
    worth = lambda q: min(q["metres"], 150) * (1.2 - q["exposed"]) - 0.5 * q["open"]
    taken = []
    pairs = []
    for kind in wanted:
        for a in found[0, kind]:
            for b in found[1, kind]:
                ratio = lambda k: abs(a[k] - b[k]) / max(a[k], b[k])
                if ratio("way") > 0.12 or ratio("metres") > 0.3 or abs(a["exposed"] - b["exposed"]) > 0.12:
                    continue
                pairs.append((min(worth(a), worth(b)) - 140 * ratio("metres") - 220 * ratio("way") - 200 * abs(a["exposed"] - b["exposed"]), kind, a, b))
    left = dict(wanted)
    for spread in (95, 70):
        for score, kind, a, b in sorted(pairs, key=lambda q: -q[0]):
            same = sum(q["lane"] in (a["lane"], b["lane"]) for q in taken)
            if left[kind] and same < 3 and math.dist(a["spot"], b["spot"]) > spread and all(math.dist(q["spot"], t["spot"]) > spread for q in (a, b) for t in taken):
                taken += [a, b]
                left[kind] -= 1
    return taken


def named(places):
    """Calls each after the lane it looks at and the side of the map it lies on."""
    for q in places:
        x, z = q["spot"]
        side = "".join(("north" if z < 0 else "south",) * (abs(z) > abs(x) * 0.4) + ("west" if x < 0 else "east",) * (abs(x) > abs(z) * 0.4))
        q["name"] = f"{q['lane']} {q['kind']}, {side}"
    names = [q["name"] for q in places]
    for q in places:
        if names.count(q["name"]) > 1:
            q["name"] += f" (team {q['team'] + 1})"
    return [{"name": q.pop("name"), **q} for q in places]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    table = json.loads(PLACES.read_text(encoding="utf-8")) if PLACES.exists() else {}
    with ProcessPoolExecutor(4) as pool:
        for id, places in pool.map(search, sys.argv[1:]):
            places = table[id] = named(places)
            for q in places:
                print("  ", json.dumps(q, ensure_ascii=False))
    rows = lambda places: "[\n" + ",\n".join("  " + json.dumps(q, ensure_ascii=False) for q in places) + "\n ]"
    PLACES.write_text("{\n" + ",\n".join(f' "{id}": {rows(table[id])}' for id in sorted(table)) + "\n}\n", encoding="utf-8", newline="\n")
