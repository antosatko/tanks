"""Checks what is in `assets/tanks/` against `docs/design/formats.md`.

Usage: python tools/sprocket/check.py [part of an id ...]
Prints one line for each tank and every fault; fails if there is any.
"""

import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).resolve().parents[1]))
import edits  # noqa: E402
from glb import Model
from rays import around, cast

TANKS = Path(__file__).resolve().parents[2] / "assets/tanks"
MATERIALS = {"paint", "metal", "glass"}
KINDS = {"engine", "ammo", "fuel", "turret-ring", "gun", "optics", "track-l", "track-r"}
NEEDED = KINDS - {"turret-ring", "optics"}
KEYS = {"id": str, "name": str, "tier": int, "mass": (int, float), "bounds": dict, "tracks": dict, "engine": dict, "turrets": list, "guns": list, "armor": list, "modules": list}
NODE = re.compile(r"hull|turret-\d+|gun-\d+|wheel-[lr]-\d+|track-[lr]|mark-(number|emblem)-[01]")
OPEN = 0.012  # The share of rays at the body's middle that may find a way in.
THIN = 0.10  # Mudguards are single sheets, whose underside shows from below.
# The crew stands in the open, behind low walls. The SMK's wide mudguards let rays
# from below pass.
OPEN_TOPPED = {"t7-50-mm-shplk-2-12-1020-lp": 0.045, "t6-pz-hb-155": 0.09, "t6-smk": 0.025, "t4-verdeja-75-40": 0.055}
INSIDE_SEEN = {"t3-gmc-m67": 0.12}
# How far a muzzle may be from the middle of its mount: a machine gun at the edge of a wide turret.
ASIDE = {"t7-44m-tas": 0.7}


class Check:
    def __init__(self, id_):
        self.id, self.faults, self.notes = id_, [], []
        self.model = Model(TANKS / f"{id_}.glb")
        self.about = json.loads((TANKS / f"{id_}.json").read_text(encoding="utf-8"))

    def must(self, good, fault):
        if not good:
            self.faults.append(fault)

    def run(self):
        self.keys()
        if not self.faults:
            self.nodes()
            self.drawn()
            self.guns()
            self.running()
            self.modules()
            self.armour()
        return self.id, self.faults, ", ".join(self.notes)

    def keys(self):
        about = self.about
        for key, kind in KEYS.items():
            self.must(isinstance(about.get(key), kind), f"json: `{key}` is missing or of the wrong type")
        if self.faults:
            return
        self.must(about["id"] == self.id and re.fullmatch(r"[a-z0-9-]+", self.id), "json: bad id")
        self.must(1 <= about["tier"] <= 10 and self.id.startswith(f"t{edits.load().get(self.id, {}).get('tier', [about['tier']])[0]}-"), "json: bad tier")
        self.must(about["name"] == about["name"].strip() and about["mass"] > 1000, "json: bad name or mass")
        self.must(set(about["tracks"]) - {"turn"} == {"gauge", "width", "length"} and set(about["engine"]) == {"litres", "cylinders", "tech", "max_rpm"}, "json: tracks or engine lack a key")
        self.must(min(about["tracks"].values()) > 0 and min(v for k, v in about["engine"].items() if k != "tech") > 0 and about["engine"]["tech"] >= 0, "json: tracks or engine not above 0")
        self.must(len(about["guns"]) > 0 and len(about["armor"]) > 0, "json: no gun or no armour")

    def nodes(self):
        model, about = self.model, self.about
        names = [n["name"] for n in model.data["nodes"]]
        self.must(len(set(names)) == len(names) == len(model.nodes), "glb: a name is used twice or a node hangs loose")
        for name in names:
            self.must(NODE.fullmatch(name), f"glb: node name {name}")
        self.must(model.parents.get("hull", 0) is None and np.allclose(model.at["hull"], np.eye(4)), "glb: hull is not the root at the origin")
        for kind, things in (("turret", about["turrets"]), ("gun", about["guns"])):
            self.must(sum(n.startswith(kind) for n in names) == len(things), f"glb: not one {kind} node for each {kind} of the json")
            for i, thing in enumerate(things):
                on = thing["parent" if kind == "turret" else "turret"]
                self.must(model.parents.get(f"{kind}-{i}") == (f"turret-{on}" if on >= 0 else "hull"), f"glb: {kind}-{i} has the wrong parent")
                at = model.nodes[f"{kind}-{i}"].get("translation", (0, 0, 0))
                self.must(np.allclose(at, thing["pos"], atol=0.002), f"{kind}-{i} is at {at} in the glb and {thing['pos']} in the json")
        wheeled = "turn" in self.about["tracks"]
        self.must(wheeled != ({"track-l", "track-r"} <= set(names)), "glb: tracks and the json's turn do not go together")
        for name in names:
            if name.startswith(("wheel", "track")):
                self.must(model.parents[name] == "hull", f"glb: {name} is not on the hull")

    def drawn(self):
        model = self.model
        count = sum(len(s.index) for s in model.surfaces)
        used = {m["name"] for m in model.data["materials"]}
        self.notes.append(f"{count} triangles")
        self.must(1000 < count <= 30000, f"glb: {count} triangles")
        self.must(used <= MATERIALS, f"glb: materials {used}")
        for s in model.surfaces:
            self.must(np.isfinite(s.points).all() and s.index.max() < len(s.points), f"glb: broken mesh in {s.node}")
            corner = s.points[s.index]
            face = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
            size = np.linalg.norm(face, axis=1)
            against = (np.einsum("ij,ij->i", face, s.normals[s.index].sum(axis=1)) < 0) & (size > 1e-6)
            self.must(size[against].sum() <= 0.01 * size.sum(), f"glb: {against.sum()} triangles of {s.node} in {s.material} face against their normals")
        points = np.concatenate([model.world(s)[0] for s in model.surfaces])
        self.must(abs(points[:, 1].min()) < 0.03, f"glb: lowest point at {points[:, 1].min():.3f}")
        low, high = (np.array(self.about["bounds"][k]) for k in ("min", "max"))
        size = high - low
        self.must((size > [1.4, 1.2, 2.5]).all() and (size < [4, 4, 9]).all(), f"json: bounds of {size.round(2)}")
        self.must(size[2] > size[0], "json: wider than long")
        hull = np.concatenate([model.world(s)[0] for s in model.surfaces if s.node == "hull"])
        self.must(abs(hull[:, 0].min() + hull[:, 0].max()) < 0.35, "glb: the hull lies to one side")

    def guns(self):
        model, guns = self.model, self.about["guns"]
        # Guns of a type chosen in the workbench need not match their barrels.
        chosen = {int(p.split(".")[1]) for p in edits.load().get(self.about["id"], {}) if p.startswith("mounts.")}
        self.must(chosen or guns[0]["caliber"] == max(g["caliber"] for g in guns if g["kind"] != "rocket"), "json: guns[0] is not the largest")
        for i, gun in enumerate(guns):
            name = f"gun-{i}"
            kind, charge = gun["kind"], gun["propellant"]
            small = {"lmg": (7.92, charge <= 40), "mmg": (7.92, 40 < charge <= 80), "hmg": (15, charge > 80)}
            self.must(i in chosen or gun["caliber"] == small[kind][0] and small[kind][1] if kind in small else kind in ("cannon", "flame", "rocket") and gun["caliber"] >= 24, f"json: {name} is a {kind} of {gun['caliber']} mm with {charge} mm of charge")
            for key in ("pitch", "yaw"):
                self.must(gun[key][0] <= gun[key][1], f"json: {name} {key} {gun[key]}")
            tip = np.array(gun["muzzle"])
            self.must(tip[2] < -0.2 and max(abs(tip[:2])) < ASIDE.get(self.id, 0.5), f"json: the muzzle of {name} is at {tip}")
            mine = [s for s in model.surfaces if s.node == name]
            points = np.concatenate([s.points for s in mine]) if mine else np.zeros((1, 3))
            ahead = points[(np.abs(points[:, :2] - tip[:2]) < gun["caliber"] / 1000 * 2 + 0.05).all(axis=1), 2]
            self.must(kind == "rocket" or len(ahead) and abs(ahead.min() - tip[2]) < 0.03, f"glb: no barrel of {name} ends at its muzzle")
        for i, turret in enumerate(self.about["turrets"]):
            low, high = turret["yaw"]
            self.must(low < high, f"json: turret-{i} yaw {turret['yaw']}")

    def running(self):
        model, about = self.model, self.about
        for side, sign in (("l", -1), ("r", 1)):
            if "turn" in about["tracks"]:
                wheels = [n for n in model.nodes if n.startswith(f"wheel-{side}")]
                self.must(len(wheels) >= 2, f"only {len(wheels)} wheels at the {side}")
                for n in wheels:
                    at = model.at[n][:3, 3]
                    own = np.concatenate([s.points for s in model.surfaces if s.node == n])
                    radius = np.linalg.norm(own[:, 1:], axis=1).max()
                    self.must(abs(at[0] - sign * about["tracks"]["gauge"] / 2) < 0.02, f"{n} is off its side")
                    self.must(abs(at[1] - radius) < 0.03, f"{n} does not stand on the ground")
                    self.must(abs(np.ptp(own[:, 0]) - about["tracks"]["width"]) < 0.08, f"{n} is not as wide as the json says")
                continue
            belt = [s for s in model.surfaces if s.node == f"track-{side}"]
            points = np.concatenate([model.world(s)[0][s.index] for s in belt])
            uvs = np.concatenate([s.uvs[s.index] for s in belt])
            middle = (points[..., 0].min() + points[..., 0].max()) / 2
            self.must(abs(middle - sign * about["tracks"]["gauge"] / 2) < 0.01, f"track-{side} has its middle at {middle:.3f}")
            self.must(abs(np.ptp(points[..., 0]) - about["tracks"]["width"]) < 0.01, f"track-{side} is not as wide as the json says")
            edges = {}
            keys = np.round(points, 3)
            for t in keys:
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    e = tuple(sorted((tuple(t[a]), tuple(t[b]))))
                    edges[e] = edges.get(e, 0) + 1
            self.must(all(n % 2 == 0 for n in edges.values()), f"track-{side} is not closed")
            along = np.linalg.norm((points - np.roll(points, 1, axis=1))[..., 1:], axis=2)
            u = np.abs(uvs - np.roll(uvs, 1, axis=1))[..., 0]
            run = (along > 0.1) & (u > 0.05)
            ratio = np.median(u[run] / along[run])
            self.must(0.9 < ratio < 1.1, f"track-{side}: U grows {ratio:.2f} for each metre")
            ends = np.concatenate([points[..., [2, 1]], np.roll(points, 1, axis=1)[..., [2, 1]]], axis=2).reshape(-1, 4)
            outline = np.concatenate([ends[:, :2] + (ends[:, 2:] - ends[:, :2]) * t for t in np.linspace(0, 1, 30)])
            wheels = [n for n in model.nodes if n.startswith(f"wheel-{side}")]
            self.must(len(wheels) >= 5, f"only {len(wheels)} wheels at the {side}")
            for n in wheels:
                at = model.at[n][:3, 3]
                self.must(abs(at[0] - middle) < 0.02, f"{n} is off its track")
                own = np.concatenate([s.points for s in model.surfaces if s.node == n])
                radius = np.linalg.norm(own[:, 1:], axis=1).max()
                near = np.linalg.norm(outline - at[[2, 1]], axis=1).min()
                self.must(near < radius + 0.13, f"{n} is {near - radius:.2f} m from the belt")
                self.must(outline[:, 0].min() < at[2] < outline[:, 0].max() and at[1] - radius > -0.02, f"{n} is outside the belt")

    def modules(self):
        have = {m["kind"] for m in self.about["modules"]}
        self.must(NEEDED <= have <= KINDS, f"json: modules {sorted(have)}")
        self.must(not self.about["turrets"] or "turret-ring" in have, "json: no turret ring")
        low, high = (np.array(self.about["bounds"][k]) for k in ("min", "max"))
        for m in self.about["modules"]:
            a, b = np.array(m["min"]), np.array(m["max"])
            self.must(m["node"] in self.model.at and (b - a > 0.02).all(), f"json: module {m}")
            if m["kind"] in ("engine", "ammo", "fuel"):
                at = self.model.at[m["node"]]
                middle = at[:3, :3] @ ((a + b) / 2) + at[:3, 3]
                self.must((middle > low - 0.05).all() and (middle < high + 0.05).all(), f"json: {m['kind']} is outside the tank at {middle.round(2)}")

    def armour(self):
        layers = {"main": [], "spaced": []}
        for group in self.about["armor"]:
            self.must(group["layer"] in layers and group["node"] in self.model.at, f"json: armour group {group['node']} {group['layer']}")
            points, tris = np.array(group["points"], float), np.array(group["tris"], float)
            index = tris[:, :3].astype(int)
            self.must(index.min() >= 0 and index.max() < len(points), "json: armour points out of range")
            self.must((tris[:, 3] > 0).all() and tris[:, 3].max() <= 500, f"json: armour {tris[:, 3].min()} to {tris[:, 3].max()} mm")
            at = self.model.at[group["node"]]
            layers[group["layer"]].append((points @ at[:3, :3].T + at[:3, 3])[index])
        main = np.concatenate(layers["main"] + layers["spaced"])
        body = np.arange(len(main)) < sum(map(len, layers["main"]))  # Spaced plates may show either side.
        n = np.cross(main[:, 1] - main[:, 0], main[:, 2] - main[:, 0])
        # Rays at the middle of the hull and of each turret, from all around. The
        # first plate must be there and show its outside.
        way, reached, back, total = around(1500), 0, 0, 0
        for target in self.targets():
            far, which = cast(target - way * 12, way, main, 12)
            missed = which < 0
            reached += missed.sum()
            back += ((np.einsum("ij,ij->i", n[which], way) > 0) & body[which])[~missed].sum()
            total += len(way)
        self.notes.append(f"{(reached + back) / total:.2%} open")
        self.must((reached + back) / total < OPEN_TOPPED.get(self.id, OPEN), f"armour: {reached / total:.1%} of rays reach the middle, {back / total:.1%} meet a plate from behind")
        # Parallel rays over the whole body: where one goes in, one must come out.
        low, high = main.min(axis=(0, 1)), main.max(axis=(0, 1))
        wrong = met = 0
        for axis in range(3):
            for sign in (1, -1):
                a, b = [k for k in range(3) if k != axis]
                grid = np.stack(np.meshgrid(np.linspace(low[a], high[a], 45), np.linspace(low[b], high[b], 45)), axis=-1).reshape(-1, 2)
                start = np.zeros((len(grid), 3))
                start[:, a], start[:, b], start[:, axis] = grid[:, 0], grid[:, 1], (low if sign > 0 else high)[axis] - sign
                ways = np.zeros_like(start)
                ways[:, axis] = sign
                which = cast(start, ways, main, 30)[1]
                hit = which >= 0
                met += hit.sum()
                wrong += ((n[which[hit], axis] * sign > 1e-9) & body[which[hit]]).sum()
        self.notes.append(f"{wrong / met:.1%} seen from behind")
        self.must(wrong / met < INSIDE_SEEN.get(self.id, THIN), f"armour: {wrong / met:.1%} of the body shows its inside to rays from the six sides")

    def targets(self):
        out = []
        for group in self.about["armor"]:
            if group["layer"] == "main" and group["node"].startswith(("hull", "turret")):
                points = np.array(group["points"])
                low, high = points.min(axis=0), points.max(axis=0)
                if max(high - low) < 0.7:
                    continue
                at = self.model.at[group["node"]]
                for share in (0.35, 0.5, 0.65) if group["node"] == "hull" else (0.5,):
                    p = low + (high - low) * [0.5, 0.35, share]
                    out.append(at[:3, :3] @ p + at[:3, 3])
        return out


def check(id_):
    try:
        return Check(id_).run()
    except Exception as fault:  # A file so wrong that a check fell over is a fault too.
        return id_, [f"{type(fault).__name__}: {fault}"], ""


def main():
    index = json.loads((TANKS / "index.json").read_text(encoding="utf-8"))
    faults = 0
    files = sorted(p.stem for p in TANKS.glob("*.glb"))
    if index != sorted(index) or index != files:
        faults += 1
        print("index.json does not list the tanks there are, sorted")
    wanted = [i for i in index if not sys.argv[1:] or any(a in i for a in sys.argv[1:])]
    with ProcessPoolExecutor(4) as pool:
        for id_, found, notes in pool.map(check, wanted):
            faults += len(found)
            print(f"{'FAULT' if found else 'ok':6}{id_:30}{notes}")
            for fault in found:
                print(f"      {fault}")
    print(f"{len(wanted)} tanks, {faults} faults")
    sys.exit(bool(faults))


if __name__ == "__main__":
    main()
