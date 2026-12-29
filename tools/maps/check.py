"""Checks the finished maps against docs/design/formats.md and the rules of
docs/map-design.md. Exits with 1 if anything fails; `note` lines are for the designer.

Usage: python tools/maps/check.py [map id ...]
"""

import importlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import distance_transform_edt, label
from scipy.sparse.csgraph import breadth_first_order

import glb
import vision
from world import ASSETS, World, walk

HALF_TANK = 1.8  # half the width of the widest tank
MARGIN = 0.4
HEAVY, LIGHT = (27 / 3.6, 2.2), (55 / 3.6, 1.6)  # speed in m/s, how much a climb costs


class Report:
    def __init__(self, id):
        self.id, self.lines, self.bad = id, [], 0

    def test(self, good, text):
        self.bad += not good
        self.lines.append(("  ok    " if good else "  FAIL  ") + text)

    def note(self, text):
        self.lines.append("  note  " + text)


def files(r, w):
    m, wrong = w.map, []
    for key in ("id", "name", "about", "size", "cell", "water", "sun", "look", "ground", "teams", "objects", "routes"):
        if key not in m:
            wrong.append(f"no {key}")
    if m["id"] != r.id or r.id not in json.loads((ASSETS / "maps/index.json").read_text()):
        wrong.append("id or index")
    for file, size in ((f"{r.id}.height", 4), (m["ground"]["file"], 1)):
        if (ASSETS / "maps" / file).stat().st_size != m["size"] ** 2 * size:
            wrong.append(f"size of {file}")
    if not np.isfinite(w.heights).all() or w.kinds.max() >= len(m["ground"]["kinds"]):
        wrong.append("heights or ground kinds")
    if len(m["teams"]) != 2 or any(len(t["spawns"]) != 15 for t in m["teams"]):
        wrong.append("teams")
    bounds = {}
    for o in m["objects"]:
        if o["kind"] not in ("solid", "crush", "decor") or (o["kind"] == "decor" and "hide" not in o) != (not o["boxes"]):
            wrong.append(f"kind or boxes of {o['model']}")
        if o["model"] not in bounds:
            path = ASSETS / o["model"]
            if not path.exists():
                wrong.append(f"no {o['model']}")
                continue
            bounds[o["model"]] = glb.bounds(path)
            low, high = bounds[o["model"]]
            for b in o["boxes"] + o.get("crown", []):
                c, h = np.array(b["center"]), np.array(b["half"])
                if (c - h < low - 0.35).any() or (c + h > high + 0.35).any():
                    wrong.append(f"a box of {o['model']} sticks out of it")
        if not -1.6 < o["pos"][1] - w.drawn(o["pos"][0], o["pos"][2]) < 0.05:
            wrong.append(f"{o['model']} floats or is buried at {o['pos']}")
    r.test(not wrong, "files match the format" + "".join(f"; {x}" for x in sorted(set(wrong))[:8]))
    r.test(len(m["objects"]) <= 1500, f"{len(m['objects'])} objects (at most 1500)")


def overlaps(r, w):
    """Buildings that stand in each other."""
    b = w.boxes[np.minimum(w.boxes[:, 2], w.boxes[:, 3]) > 1.0]
    found = set()
    axes = lambda yaw: [(math.cos(yaw), -math.sin(yaw)), (math.sin(yaw), math.cos(yaw))]
    for i, p in enumerate(b):
        near = np.hypot(b[:, 0] - p[0], b[:, 1] - p[1]) < np.hypot(b[:, 2], b[:, 3]) + math.hypot(p[2], p[3])
        for q in b[i + 1 :][near[i + 1 :]]:
            if p[7] == q[7] or p[5] > q[6] or q[5] > p[6]:
                continue
            deep = 1e9
            for ax, az in axes(math.radians(p[4])) + axes(math.radians(q[4])):
                reach = sum(abs(ax * ux + az * uz) * h for s in (p, q) for (ux, uz), h in zip(axes(math.radians(s[4])), (s[2], s[3])))
                deep = min(deep, reach - abs((p[0] - q[0]) * ax + (p[1] - q[1]) * az))
            if deep > 0.8:
                names = [w.map["objects"][int(s[7])]["model"][6:-4] for s in (p, q)]
                found.add(f"{names[0]}/{names[1]} at {p[0]:.0f},{p[1]:.0f}")
    r.test(not found, "no buildings stand in each other" + "".join(f"; {x}" for x in sorted(found)[:10]))


def feet(r, w):
    """How much air shows under what stands on the ground, which is drawn as the triangles
    `Ground::height` follows. Trees and fences may stand on one stem, so they are left out."""
    air, buried = {}, []
    for o in w.map["objects"]:
        if o["kind"] == "crush" or o["kind"] == "decor" and "hide" not in o:
            continue
        rim, c, s = glb.foot(ASSETS / o["model"]) * o["scale"], math.cos(math.radians(o["yaw"])), math.sin(math.radians(o["yaw"]))
        x, z = o["pos"][0] + rim[:, 0] * c + rim[:, 2] * s, o["pos"][2] - rim[:, 0] * s + rim[:, 2] * c
        gap = float((o["pos"][1] + rim[:, 1] - w.drawn(x, z)).max())
        name = o["model"][6:-4]
        air.setdefault(name, []).append((gap, x.mean(), z.mean()))
        if "rock-" in name:
            top = max(b["center"][1] + b["half"][1] for b in o["boxes"]) * o["scale"]
            buried.append(o["pos"][1] + top - float(np.median(w.drawn(x, z))))
    worst = {name: max(v) for name, v in air.items()}
    many = lambda part: sum(g > 0.05 for name, v in air.items() if part(name) for g, _, _ in v)
    for what, part in (("rocks", lambda n: "rock-" in n), ("bushes", lambda n: "bush-" in n), ("buildings and other solid things", lambda n: "rock-" not in n and "bush-" not in n)):
        names = [n for n in worst if part(n)]
        if names:
            top = max(worst[n][0] for n in names)
            bad = "; ".join(f"{n} {worst[n][0]:.2f} m at {worst[n][1]:.0f},{worst[n][2]:.0f}" for n in sorted(names, key=lambda n: -worst[n][0])[:6] if worst[n][0] > 0.05)
            r.test(top <= 0.05, f"{many(part)} {what} with air under the foot, at most {max(top, 0):.2f} m" + (": " + bad if bad else ""))
    if buried:
        r.note(f"rocks stand {min(buried):.1f} to {max(buried):.1f} m out of the ground")


def spawns(r, w):
    bad = []
    pos = [np.array([s["pos"] for s in t["spawns"]]) for t in w.map["teams"]]
    for t in (0, 1):
        for x, z in pos[t]:
            near = np.hypot(w.X - x, w.Z - z) < 5
            if w.at(w.room, x, z) < 5 or w.deep[near].any() or (w.map["water"] is not None and w.h[near].min() < w.map["water"] + 0.3):
                bad.append(f"{x:.0f},{z:.0f} not clear")
            if w.slope[near].max() > math.tan(math.radians(9)):
                bad.append(f"{x:.0f},{z:.0f} slopes {math.degrees(math.atan(w.slope[near].max())):.0f} degrees")
        d = np.hypot(*(pos[t][:, None] - pos[t][None]).T) + np.eye(15) * 99
        if d.min() < 9:
            bad.append("spawns too close together")
    r.test(not bad, "spawns are clear, dry and level" + "".join(f"; {x}" for x in bad[:6]))
    seen = sum(w.sees(a, b, 3.0, 3.0) for a in pos[0] for b in pos[1])
    r.test(seen == 0, f"spawns see {seen} of 225 enemy spawns")
    # From where along the routes could a spawn be shot at, and how far from it.
    worst = 1e9
    for t in (0, 1):
        for route in w.map["routes"]:
            x, z, s = walk(route["points"], 12)
            away = s if t == 0 else s[-1] - s
            for px, pz, far in zip(x, z, away):
                if far > s[-1] / 2 and any(w.sees((px, pz), q, 2.2, 2.0) for q in pos[t][::4]):
                    worst = min(worst, float(np.hypot(*(pos[t] - (px, pz)).T).min()))
    r.test(worst > 330, "no spawn is seen from the enemy's half of a lane" if worst > 1e8 else f"a spawn is seen from the enemy's half, {worst:.0f} m away (at least 330)")


def ways(r, w):
    free = w.free(HALF_TANK)
    routes = w.map["routes"]
    bases = [t["base"] for t in w.map["teams"]]
    passable, lines = 0, []
    for route in routes:
        x, z, s = walk(route["points"], 1.0)
        room = w.at(w.room, x, z).min()
        slope = math.degrees(math.atan(w.at(w.slope, x, z).max()))
        wet = w.at(w.deep, x, z).any()
        ends = [math.hypot(route["points"][i][0] - b["pos"][0], route["points"][i][1] - b["pos"][1]) < b["radius"] for i, b in ((0, bases[0]), (-1, bases[1]))]
        good = room >= HALF_TANK + MARGIN and slope < 30 and not wet and all(ends)
        passable += good
        k = int(np.argmin(w.at(w.room, x, z)))
        j = int(np.argmax(w.at(w.slope, x, z)))
        lines.append(f"{route['name']} {s[-1]:.0f} m, up to {slope:.0f} degrees" + ("" if good else f" BLOCKED: room {room:.1f} at {x[k]:.0f},{z[k]:.0f}; steepest at {x[j]:.0f},{z[j]:.0f}{', deep water' if wet else ''}"))
        if not good:
            r.bad += 1
            r.lines.append("  FAIL  route " + lines[-1])
    # Routes count as different where their middle thirds keep 45 m apart.
    middles = []
    for route in routes:
        x, z, s = walk(route["points"], 4)
        middles.append(np.stack([x, z], 1)[len(x) // 2 - 3 : len(x) // 2 + 3])
    apart = []
    for m in middles:
        if all(np.hypot(*(m[:, None] - o[None]).transpose(2, 0, 1)).min() > 45 for o in apart):
            apart.append(m)
    r.test(passable >= 3 and len(apart) >= 3, f"{passable} of {len(routes)} routes passable, {len(apart)} of them separate: " + "; ".join(lines))

    graph = w.graph(free)
    start = w.node(*bases[0]["pos"], free)
    to = np.zeros(w.n**2, bool)
    to[breadth_first_order(graph, start, return_predecessors=False)] = True
    back = np.zeros(w.n**2, bool)
    back[breadth_first_order(graph.T.tocsr(), start, return_predecessors=False)] = True
    trap = (to & ~back).reshape(w.n, w.n)
    names, n = label(trap)
    sizes = np.bincount(names.ravel())[1:] * w.step**2
    big = [i for i in range(n) if sizes[i] > 10]
    spots = [f"{sizes[i]:.0f} m2 at {w.X[names == i + 1].mean():.0f},{w.Z[names == i + 1].mean():.0f}" for i in sorted(big, key=lambda i: -sizes[i])[:5]]
    r.test(not big, "no pocket lets a tank in but not out" + "".join(f"; {x}" for x in spots))
    # Gaps that a small tank fits through and a big one does not: bots get stuck there.
    where = slits(w)
    r.test(len(where) <= 12, f"{len(where)} tight gaps, 1.6 to 4.2 m wide, between solid things (at most 12)" + (": " + " ".join(f"{x:.0f},{z:.0f}" for x, z in where[:25]) if where else ""))


def slits(w):
    """The middles of gaps between two solid things that only a small tank fits through."""
    b = w.boxes[(w.boxes[:, 6] - w.boxes[:, 5]) > 0.8]
    b = b[w.sample(w.heights, b[:, 0], b[:, 1]) + 2 > b[:, 5]]  # roofs do not count
    found = []

    def away(p, x, z):
        c, s = math.cos(math.radians(p[4])), math.sin(math.radians(p[4]))
        u, v = np.abs((x - p[0]) * c - (z - p[1]) * s) - p[2], np.abs((x - p[0]) * s + (z - p[1]) * c) - p[3]
        return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0)

    for i, p in enumerate(b):
        n = 40
        t = np.linspace(-1, 1, n)
        edge = np.concatenate([np.stack([t * p[2], np.full(n, s * p[3])], 1) for s in (-1, 1)] + [np.stack([np.full(n, s * p[2]), t * p[3]], 1) for s in (-1, 1)])
        c, s = math.cos(math.radians(p[4])), math.sin(math.radians(p[4]))
        x, z = p[0] + edge[:, 0] * c + edge[:, 1] * s, p[1] - edge[:, 0] * s + edge[:, 1] * c
        near = np.hypot(b[:, 0] - p[0], b[:, 1] - p[1]) < np.hypot(b[:, 2], b[:, 3]) + math.hypot(p[2], p[3]) + 4.2
        for q in b[i + 1 :][near[i + 1 :]]:
            d = away(q, x, z)
            k = int(d.argmin())
            if p[7] == q[7] or not 1.6 < d[k] < 4.2:
                continue
            # The middle of the gap, stepped from p's edge towards q; closed if a third thing fills it.
            probe = np.array([[x[k] + math.cos(a) * d[k] / 2, z[k] + math.sin(a) * d[k] / 2] for a in np.arange(0, 6.28, 0.2)])
            mid = probe[int(away(q, probe[:, 0], probe[:, 1]).argmin())]
            if min(float(away(o, *mid)) for o in b[near]) > d[k] / 2 - 0.3 and all(math.hypot(mid[0] - u, mid[1] - v) > 4 for u, v in found):
                found.append(tuple(mid))
    return found


def fairness(r, w):
    keys = importlib.import_module(r.id).KEYS
    free = w.free(HALF_TANK)
    pos = [[w.node(*s["pos"], free) for s in t["spawns"]] for t in w.map["teams"]]
    contact = {}
    for name, (speed, climb) in (("heavy", HEAVY), ("light", LIGHT)):
        back = w.graph(free, speed, climb).T.tocsr()
        worst, parts = 0, []
        for key, a, b in keys:
            nodes = [w.node(*p, free) for p in (a, b)]
            fields = [w.times(back, nodes[0])]
            fields.append(fields[0] if nodes[0] == nodes[1] else w.times(back, nodes[1]))
            t = [float(np.median(fields[i][pos[i]])) for i in (0, 1)]
            gap = abs(t[0] - t[1]) / max(min(t), 1e-9)
            worst = max(worst, gap)
            parts.append(f"{key} {t[0]:.0f}/{t[1]:.0f} s" + (f" ({gap * 100:.0f}%)" if gap > 0.05 else ""))
            if a == b:
                contact.setdefault(name, []).append(min(t))
        r.test(worst < 0.10, f"{name} travel times differ by at most {worst * 100:.0f}%: " + "; ".join(parts))
    # The same in metres, from the middle of each team's spawns.
    back = w.graph(free, metres=True).T.tocsr()
    worst, parts = 0, []
    for key, a, b in keys:
        ends = [w.node(*p, free) for p in (a, b)]
        d = [float(np.median(w.times(back, ends[i])[pos[i]])) for i in (0, 1)]
        worst = max(worst, abs(d[0] - d[1]) / min(d))
        parts.append(f"{key} {d[0]:.0f}/{d[1]:.0f} m")
    r.test(worst < 0.04, f"travel distances differ by at most {worst * 100:.1f}% (limit 4): " + "; ".join(parts))
    first = min(contact["light"])
    r.test(first >= 20, f"first contact: light tanks after {first:.0f} s (at least 20), heavies after {min(contact['heavy']):.0f} to {max(contact['heavy']):.0f} s")
    r.test(max(contact["heavy"]) <= 110, "heavies reach every shared key point within 110 s")


def sight(r, w):
    """How far one sees along each lane, and how long a tank must drive in the open."""
    every, ways_ = [], []
    # Only ground near a lane counts: nobody fights in the corners.
    lanes = np.ones((w.n, w.n), bool)
    for route in w.map["routes"]:
        x, z, _ = walk(route["points"], 1.0)
        lanes[np.rint((z + w.half) / w.step).astype(int), np.rint((x + w.half) / w.step).astype(int)] = False
    played = distance_transform_edt(lanes) * w.step < 60
    ends = [np.array(t["base"]["pos"], float) for t in w.map["teams"]]
    for route in w.map["routes"]:
        x, z, s = walk(route["points"], 8)
        mid = (s > s[-1] * 0.16) & (s < s[-1] * 0.84)
        x, z = x[mid], z[mid]
        dist, seen = w.visible(x, z, only=played)
        far = (seen * dist).max(2)
        # Per spot, the longest view: what a sniper could make of it.
        longest = np.percentile(far, 90, axis=1)
        every.append(far.ravel())
        # Exposed where nothing to hide the hull stands within 40 m on the enemy's side.
        _, low = w.visible(x, z, 1.2, 1.2, reach=42)
        toward = ends[1] - ends[0]
        a = np.arange(48) * 2 * math.pi / 48
        ahead = np.cos(a) * toward[0] + np.sin(a) * toward[1]
        open_ = np.zeros(len(x), bool)
        for side in (ahead > 0.5 * np.hypot(*toward), ahead < -0.5 * np.hypot(*toward)):
            open_ |= low[:, side, -1].all(1)
        best = run = 0
        for o in open_:
            run = run + 8 if o else 0
            best = max(best, run)
        ways_.append((route["name"], np.median(longest), np.percentile(longest, 90), best))
    far = np.concatenate(every)
    bands = [np.mean((far >= a) & (far < b)) * 100 for a, b in ((0, 50), (50, 150), (150, 300), (300, 450), (450, 2000))]
    r.note("views from the lanes: " + ", ".join(f"{b:.0f}% {t}" for b, t in zip(bands, ("under 50 m", "50 to 150", "150 to 300", "300 to 450", "over 450"))))
    for name, mid, top, run in ways_:
        r.note(f"  {name}: typical long view {mid:.0f} m, longest {top:.0f} m, longest open stretch {run} m")
    r.test(bands[4] <= 8, f"views over 450 m are rare ({bands[4]:.1f}%, at most 8)")
    mids = [q[1] for q in ways_]
    r.test(min(mids) <= 250 and max(mids) >= 330, f"a close lane (at most 250 m) and a long one (at least 330): long views from {min(mids):.0f} to {max(mids):.0f} m")
    r.test(max(q[3] for q in ways_) <= 130, f"longest stretch without cover {max(q[3] for q in ways_)} m (at most 130)")


def angles(r, w):
    """The unusual firing spots a map hides: each must work, and must be hard to notice."""
    spots = getattr(importlib.import_module(r.id), "ANGLES", [])
    if not spots:
        return
    free = w.free(HALF_TANK)
    pos = [[w.node(*s["pos"], free) for s in t["spawns"]] for t in w.map["teams"]]
    back = w.graph(free, metres=True).T.tocsr()
    lanes = np.vstack([np.stack(walk(route["points"], 10)[:2], 1) for route in w.map["routes"]])
    owned = [[], []]
    for name, team, spot, target in spots:
        node = w.node(*spot, free)
        off = math.hypot(w.X.ravel()[node] - spot[0], w.Z.ravel()[node] - spot[1])
        d = w.times(back, node)
        way = [float(np.median(d[p])) for p in pos]
        hit = w.shot(spot, target)
        bearing, far = math.atan2(target[1] - spot[1], target[0] - spot[0]), math.dist(spot, target)
        # How wide the view is at the target's distance, in degrees round the shot.
        turn = [k for k in range(-60, 61, 2) if w.shot(spot, (spot[0] + far * math.cos(bearing + math.radians(k)), spot[1] + far * math.sin(bearing + math.radians(k))))]
        near = lanes[np.hypot(*(lanes - spot).T) < 250]
        noticed = np.mean([w.shot(p, spot, 2.4, 1.5) for p in near])
        i = int(np.hypot(*(lanes - target).T).argmin())
        i = min(max(i, 1), len(lanes) - 2)
        along = math.atan2(*(lanes[i + 1] - lanes[i - 1])[::-1])
        side = abs(math.degrees(math.asin(math.sin(bearing - along))))
        drop = float(w.at(w.h, *spot) - w.at(w.h, *target))
        down = math.degrees(math.atan2(drop + 0.6, far))  # how far the gun must point down
        good = off < 2.5 and down < 8 and np.isfinite(way).all() and hit and noticed < 0.3 and (side > 35 or abs(drop) > 5 or len(turn) * 2 < 24)
        r.test(good, f"angle '{name}': {way[0]:.0f}/{way[1]:.0f} m from the spawns, shot {far:.0f} m{'' if hit else ' BLOCKED'}, {len(turn) * 2} degrees wide, {side:.0f} degrees off the lane, {drop:+.0f} m (gun {down:.0f} degrees down), exposed to {noticed * 100:.0f}% of nearby lane" + ("" if off < 2.5 else f"; NOT REACHABLE, {off:.0f} m off"))
        if team is not None:
            owned[team].append(way[team])
    if any(owned):
        r.test(len(owned[0]) == len(owned[1]), f"as many of them on each side ({len(owned[0])} and {len(owned[1])})")
        gaps = [abs(a - b) / min(a, b) for a, b in zip(*owned)]
        r.test(max(gaps) < 0.04, f"their pairs lie equally far from their teams' spawns, within {max(gaps) * 100:.1f}% (limit 4): " + ", ".join(f"{a:.0f}/{b:.0f} m" for a, b in zip(*owned)))


def hides(r, w):
    """The places for playing around vision: usable, answered, and worth the same to both teams."""
    places = json.loads(vision.PLACES.read_text(encoding="utf-8")).get(r.id, []) if vision.PLACES.exists() else []
    bushes = np.array([(o["pos"][0], o["pos"][2]) for o in w.map["objects"] if "bush-" in o["model"]]).reshape(-1, 2)
    free, wrong = w.free(HALF_TANK), []
    for q in places:
        spots, way = vision.ahead(q)
        look = tuple(np.array(q["spot"]) + np.array(way) * (vision.AHEAD[q["kind"]] - 6))
        if any(np.hypot(*(bushes - b).T).min() > 0.1 for b in spots):
            wrong.append(f"{q['name']} lacks bushes")
        if not all(w.at(free, *p) for p in (q["spot"], look, q["back"], q["answer"])):
            wrong.append(f"{q['name']} has no room")
        if not w.shot(look, q["target"]):
            wrong.append(f"{q['name']} does not see its lane")
        if not w.shot(q["answer"], q["spot"], 2.1, 1.6):
            wrong.append(f"{q['name']} has no answer")
    r.test(not wrong and 4 <= len(places) <= 8, f"{len(places)} places for playing around vision (4 to 8), each with an answer" + "".join(f"; {x}" for x in wrong[:8]))
    if places:
        sums = [[sum(q[k] for q in places if q["team"] == t) / max(sum(q["team"] == t for q in places), 1) for k in ("metres", "way", "exposed")] for t in (0, 1)]
        r.test([q["team"] for q in places].count(0) * 2 == len(places) and abs(sums[0][1] - sums[1][1]) < 0.12 * sums[0][1], "as many for each team: " + " against ".join(f"{m:.0f} m of lane in view, {d:.0f} m to drive, seen past the bushes from {e:.0%} of the ground around" for m, d, e in sums))
    lanes = np.vstack([np.stack(walk(route["points"], 3)[:2], 1) for route in w.map["routes"]])
    if len(bushes):
        close = [f"{x:.0f},{z:.0f}" for x, z in bushes if np.hypot(*(lanes - (x, z)).T).min() < 5 or w.at(w.room, x, z) < 1.5]
        r.test(not close, f"{len(bushes)} bushes, none on a lane or against a wall" + ": ".join(["", " ".join(close[:12])] if close else []))


def check(id):
    r, w = Report(id), World(id)
    for part in (files, overlaps, feet, spawns, ways, fairness, sight, angles, hides):
        part(r, w)
    return r


def show(reports):
    for r in reports:
        print(f"{r.id}: " + (f"{r.bad} failed" if r.bad else "passed"))
        print("\n".join(r.lines))
    return any(r.bad for r in reports)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    wanted = sys.argv[1:] or json.loads((ASSETS / "maps/index.json").read_text())
    with ProcessPoolExecutor(3) as pool:
        sys.exit(show(pool.map(check, wanted)))
