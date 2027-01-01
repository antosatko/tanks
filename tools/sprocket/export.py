"""Exports tanks from Sprocket blueprints to `assets/tanks/`, in the formats of
`docs/design/formats.md`: `<id>.glb`, `<id>.json` and `index.json`.

Usage: python tools/sprocket/export.py [part of an id ...]
"""

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import gltf
import marks
import parts
import running
import skin
from armour import Armour
from bake import bake, image, normals_of
from blueprint import Launcher, RoofGun, Tank, sources
from extras import EXTRAS
from fittings import fit_out
from paintwork import Paint, linear, track_maps
from roster import SIZES
from shapes import lathe, move

OUT = Path(__file__).resolve().parents[2] / "assets/tanks"
TURNS = 9.0  # Metres of the narrowest circle a car with wheels can drive, from its middle.
BUDGET = 29000  # Triangles, a little under what the formats allow.
# Ever less detail, until it fits: the sides of a wheel, the size in metres under
# which plates are made plain, whether there are rivets, and how many triangles a
# fitting (a tarpaulin, a can) may have, if there is a limit.
STEPS = (
    (22, 0.0, True, None), (18, 0.0, True, None), (18, 0.12, False, None), (16, 0.25, False, None), (14, 0.4, False, None), (12, 0.6, False, None),
    (16, 0.12, False, 260), (14, 0.25, False, 180), (12, 0.4, False, 120), (10, 0.6, False, 80),
)


class Export:
    def __init__(self, id_, path, tier, name):
        self.id, self.tank = id_, Tank(path, tier, name)
        self.paint = Paint(id_)
        self.tracks = [running.Track(self.tank, p) for p in self.tank.having("trackBlueprintVuid")]
        self.armour = Armour(self.tank)
        hull = self.tank.plates[0].points
        self.zero = np.array([0, self.tank.ground, (hull[:, 2].min() + hull[:, 2].max()) / 2])
        self.left_out, self.coarse = [], {}
        self.shapes = [(p, skin.surface(p)) for p in self.tank.plates]
        self.solid = np.concatenate([s[0] for _, s in self.shapes])
        self.backs = [skin.inside(p, *s, self.solid) for p, s in self.shapes]

    # Frames: Sprocket's to the game's, and to a node's.

    def game(self, points):
        return (np.asarray(points, float) - self.zero) * [1, 1, -1]

    def places(self):
        """The origin of every node in the game's frame, its parent and its turn."""
        out = {"hull": (np.zeros(3), None, 0.0)}
        for i, turret in enumerate(self.tank.turrets):
            parent = f"turret-{turret.parent}" if turret.parent >= 0 else "hull"
            out[f"turret-{i}"] = (self.game(turret.ring.pos), parent, turret.rest)
        for i, gun in enumerate(self.tank.guns):
            parent = f"turret-{gun.turret}" if gun.turret >= 0 else "hull"
            out[f"gun-{i}"] = (self.game(gun.pivot.pos), parent, out[parent][2])
        return out

    def local(self, node, points):
        """From Sprocket's frame to the node's."""
        origin, _, turn = self.nodes[node]
        points = self.game(points) - origin
        return points * [-1, 1, -1] if turn else points

    # What is drawn

    def draw(self, sides, rough, riveted, most):
        tank, soup = self.tank, skin.Soup(self.paint, self.tank.ground)
        for (plates, shape), back in zip(self.shapes, self.backs):
            count = len(shape[0])
            if count > 20 and plates.size < rough and (plain := skin.simple(plates)):
                shape = plain
            elif most and not plates.base and count > (few := max(24, int(most * min(1.0, plates.size)))):
                shape = self.coarse[id(plates), few] = self.coarse.get((id(plates), few)) or skin.coarse(shape, few)
            elif back:
                soup.model(plates.node, [(back, None, "paint")], self.paint.wheels)
            soup.coat(plates.node, shape, skin.made(plates, tank.tier))
            if riveted and (heads := skin.rivets(plates)):
                soup.coat(plates.node, heads)
        for i, turret in enumerate(tank.turrets):
            half = turret.width / 2 * 0.98
            collar = lathe([(-0.06, half), (0.07, half)], "y", 24)
            soup.model(f"turret-{i}", [(move(collar, turret.ring.at), parts.DARK, "paint")])
        around = np.concatenate([self.solid, self.armour.of("spaced")])  # Some markings are on skirts and boxes.
        for part in tank.parts.values():
            node = tank.node(part)
            if part.guid in parts.FENDERS:
                side = min(self.tracks, key=lambda t: abs(t.middle - part.pos[0]))
                turn = [side.sign, 1, 1]
                soup.model(node, [(move(s, part.at, part.scale * turn), c, m) for s, c, m in side.mudguard(part, *parts.FENDERS[part.guid])])
            elif part.guid in parts.MODELS:
                turn = [-1, 1, 1] if part.guid in parts.SIDED and part.pos[0] < 0 else 1
                model = [(move(s, part.at, part.scale * turn), c, m) for s, c, m in parts.MODELS[part.guid]()]
                soup.model(node, model)
            elif part.guid == "3c589b94":
                soup.model(node, [(move(s, part.at), c, m) for s, c, m in running.spare_links(tank, part)])
            elif part.guid == "293e9b84":
                soup.model(node, [(move(s, part.at), c, m) for s, c, m in running.spare_wheel(tank, part)], self.paint.wheels)
            elif "decalBlueprintVuid" in part:
                if not (skin.marking(soup, tank, part, self.solid, node) or skin.marking(soup, tank, part, around, node)):
                    self.left_out.append(tank.print_of(part, "decalBlueprintVuid")["imageURL"].split("/")[-1])
            elif part.guid in parts.ROOF_GUNS:
                _, post = parts.machine_gun(*parts.ROOF_GUNS[part.guid])
                soup.model(node, [(move(s, part.at), c, m) for s, c, m in post])
            elif part.guid not in parts.HIDDEN and part.guid not in parts.ELSEWHERE:
                self.left_out.append(f"part {part.guid} (no model)")
        for node, shape, colour, material in EXTRAS.get(tank.name, list)():
            soup.model(node, [(shape, colour, material)])
        self.left_out += fit_out(soup, tank, self.tracks, self.paint.look.kit)
        self.muzzles = []
        for i, gun in enumerate(tank.guns):
            if isinstance(gun, RoofGun):
                at = np.eye(4)
                at[2, 2] = at[0, 0] = -1.0 if self.nodes[f"gun-{i}"][2] else 1.0
                at[:3, 3] = gun.pivot.pos
                model, _ = parts.machine_gun(*parts.ROOF_GUNS[gun.part.guid])
                soup.model(f"gun-{i}", [(move(s, at), c, m) for s, c, m in model])
                self.muzzles.append(gun.pivot.pos + at[:3, 2] * gun.barrel)
                continue
            if isinstance(gun, Launcher):  # Its plates are all there is of it.
                self.muzzles.append(gun.pivot.pos + np.array(gun.mouth))
                continue
            model, far = skin.barrel(gun)
            at = np.eye(4)
            at[2, 2] = at[0, 0] = -1.0 if gun.part.at[2, 2] < 0 else 1.0
            at[:3, 3] = gun.part.pos
            ahead = 0.0
            if gun.blueprint["caliber"] <= 20:  # One that ends inside its mantlet comes forward.
                ahead = max(0.0, 0.25 - (gun.part.pos - gun.pivot.pos) @ at[:3, 2] - far)
                at[:3, 3] += at[:3, 2] * ahead
            self.muzzles.append(at[:3, 3] + at[:3, 2] * max(far, self.brake(i, gun, at[:3, 2], far) - ahead))
            for shape, colour, material in model:
                shape = move(shape, at)
                if colour is None:
                    soup.coat(f"gun-{i}", shape)
                else:
                    soup.model(f"gun-{i}", [(shape, colour, material)])
        for track in self.tracks:
            if not track.wheeled:
                soup.model("hull", running.mounts(track), self.paint.wheels)
                points, normals, uvs = track.belt()
                soup.raw(f"track-{track.side}", "metal", points, normals, np.ones(3), uvs)
            looks = {}
            for n, wheel in enumerate(track.wheels):
                key, node = wheel.look(), f"wheel-{track.side}-{n}"
                if key in looks:  # Wheels alike share their place in the texture.
                    soup.same[node] = looks[key][0], wheel.centre - looks[key][1]
                    soup.bits[node] = soup.bits[looks[key][0]]
                    continue
                looks[key] = node, wheel.centre
                model = running.model(wheel, track.wide, max(8, sides if wheel.radius > 0.15 else sides - 5))
                at = np.eye(4)
                at[:3, 3] = soup.hubs[node] = wheel.centre
                soup.model(node, [(move(s, at), c, m) for s, c, m in model], self.paint.wheels)
        return soup

    def brake(self, i, gun, ahead, far):
        """How far a muzzle brake made of plates reaches, along the barrel."""
        reach = gun.blueprint["caliber"] / 1000 * 2 + 0.03
        for plates in self.tank.plates:
            if plates.node == f"gun-{i}":
                away = plates.points - gun.part.pos
                along = away @ ahead
                near = np.linalg.norm(away - along[:, None] * ahead, axis=1) < reach
                if near.any() and along[near].min() < far + 0.05 and far < along[near].max() < far + 1.2:
                    far = along[near].max()
        return far

    def write_glb(self):
        self.nodes = self.places()
        for track in self.tracks:
            if not track.wheeled:
                self.nodes[f"track-{track.side}"] = (np.zeros(3), "hull", 0.0)
            for n, wheel in enumerate(track.wheels):
                self.nodes[f"wheel-{track.side}-{n}"] = (self.game(wheel.centre), "hull", 0.0)
        low, high, soup = 0, len(STEPS) - 1, None
        while low < high or not soup:  # The finest step that fits, by halving.
            step = (low + high) // 2
            self.left_out = []
            tried = self.draw(*STEPS[step])
            if tried.count() <= BUDGET or low == high:
                soup, best, high = tried, step, step
            else:
                low = step + 1
        self.triangles, self.step = soup.count(), best + 1
        links, look = self.tracks[0].links(), self.paint.look
        colour, high, rough, metal, open_, wear, dirt = track_maps(links, self.paint.seed, look.dirt, look.blocks)
        belt = (image(colour, 88, True), image(normals_of(high, len(high)), 88), image(np.stack([0 * rough, rough, metal], axis=-1), 88), image(np.stack([open_, wear, dirt], axis=-1), 88))
        images, painted, self.said = bake(soup, self.paint)
        file = gltf.File(belt, images)
        for name, (origin, parent, turn) in self.nodes.items():
            surfaces, mesh, bits = {}, None, soup.bits.get(name, {})
            drawn = {"paint": painted[name]} if name in painted else {}
            if "metal" in bits:
                points, normals, _, uvs, _ = bits["metal"][0]
                drawn["metal"] = points, normals, np.ones((*points.shape[:2], 4)), uvs
            if "glass" in bits:
                points, normals, colours = (np.concatenate([b[i] for b in bits["glass"]]) for i in range(3))
                drawn["glass"] = points, normals, np.concatenate([linear(colours), np.ones((*points.shape[:2], 1))], axis=2), np.zeros((*points.shape[:2], 2))
            for material, (points, normals, colours, uvs) in drawn.items():
                points = self.local(name, points)[:, ::-1]
                normals = (normals * ([-1, 1, 1] if turn else [1, 1, -1]))[:, ::-1]
                surfaces[material] = points, normals, colours[:, ::-1], uvs[:, ::-1]
            if surfaces:
                mesh, _ = file.mesh(name, surfaces)
            if parent:
                up, _, about = self.nodes[parent]
                at = origin - up
                at = at * [-1, 1, -1] if about else at
                file.node(name, parent, at, mesh, turn - about)
            else:
                file.node(name, None, origin, mesh, turn)
        for name, node, at, up, out, (wide, tall) in marks.find(soup, self.tank):
            origin, _, turn = self.nodes[node]
            up, out = (v * ([-1, 1, 1] if turn else [1, 1, -1]) for v in (up, out))
            file.mark(name, node, self.local(node, at), (np.cross(up, out), up, out), (wide, tall, 0.5))
        file.write(OUT / f"{self.id}.glb")
        self.soup = soup

    # What the simulation uses

    def modules(self):
        tank, out = self.tank, []

        def add(kind, node, corners):
            points = self.local(node, corners)
            low, high = points.min(axis=0), points.max(axis=0)
            out.append({"kind": kind, "node": node, "min": low.round(3).tolist(), "max": high.round(3).tolist()})

        def block(part, low, high):
            corners = np.array([[(low, high)[i >> k & 1][k] for k in range(3)] for i in range(8)], float)
            return corners @ part.at[:3, :3].T + part.pos

        def node(part):
            where = tank.node(part)
            return where if not where.startswith("gun") else self.nodes[where][1]

        for part in tank.having("engineBlueprintVuid"):
            engine = tank.print_of(part, "engineBlueprintVuid")
            size = float(np.clip((engine["cylinderDisplacement"] / 1.3) ** (1 / 3), 0.55, 1.3))
            rows = 2 if engine.get("engineLayout", "V") == "V" else 1
            if "radial" in engine.get("engineLayout", "").lower():
                low, high = (-0.55 * size, -0.55 * size, -0.3), (0.55 * size, 0.55 * size, 0.3)
            else:
                long = (0.16 * np.ceil(engine["cylinders"] / rows) + 0.3) * size
                half = (0.40 if rows == 2 else 0.24) * size
                low, high = (-half, 0, -long / 2), (half, 0.78 * size, long / 2)
            add("engine", node(part), block(part, low, high))
        body, outside = np.concatenate([s.tris for s in self.armour.sheets if s.layer == "main" and not s.node.startswith("gun")]).reshape(-1, 3), []
        low_, high_ = body.min(axis=0), body.max(axis=0)
        for kind, key in (("ammo", "ammoRackBlueprintVuid"), ("fuel", "fuelTankBlueprintVuid")):
            for part in tank.having(key):
                x, y, z = part.scale
                add(kind, node(part), block(part, (-x / 2, 0, -z / 2), (x / 2, y, z / 2)))
                inside = (part.pos > low_ - 0.05).all() and (part.pos < high_ + 0.05).all()
                # Rounds and fuel hung outside the armour only count if there are no others.
                (out if inside else outside).append(out.pop())
            if not any(m["kind"] == kind for m in out):
                out += [m for m in outside if m["kind"] == kind]
        engine = next((m for m in out if m["kind"] == "engine"), None)
        if engine and not any(m["kind"] == "fuel" for m in out):
            # A blueprint without a fuel tank gets one low beside the engine, on the side of the crew.
            (x0, y0, z0), (x1, y1, z1) = engine["min"], engine["max"]
            near = [z1 + .05, z1 + .4] if z0 + z1 < 0 else [z0 - .4, z0 - .05]
            out.append({**engine, "kind": "fuel", "min": [x0, y0, round(near[0], 3)], "max": [x1, round((y0 + y1) / 2, 3), round(near[1], 3)]})
        for i, turret in enumerate(tank.turrets):
            half = turret.width / 2 + 0.04
            add("turret-ring", self.nodes[f"turret-{i}"][1], block(turret.ring, (-half, -0.08, -half), (half, 0.05, half)))
        for i, gun in enumerate(tank.guns):
            if isinstance(gun, (RoofGun, Launcher)):
                continue
            calibre = gun.blueprint["caliber"] / 1000
            half, back = calibre * 1.1 + 0.03, min(calibre * 5 + 0.1, gun.blueprint["breechLength"] / 1000 * 1.2 + 0.1)
            turn = gun.part.pos + np.array([[x, y, z * np.sign(gun.part.at[2, 2])] for x in (-half, half) for y in (-half, half) for z in (-back, 0.12)])
            add("gun", f"gun-{i}", turn)
        sights = [p for p in tank.parts.values() if p.guid in ("f90f373f", "70a2c0e8", "12b6e525", "6b1251dc")]
        for part in sights[:8]:
            size = np.maximum(np.array([0.11, 0.09, 0.12]) * part.scale, 0.05)
            add("optics", node(part), block(part, -size, size))
        for track in self.tracks:
            x = np.array([track.inner, track.inner + track.wide]) * track.sign
            low, high = track.path.min(axis=0) - track.thick, track.path.max(axis=0) + track.thick
            add(f"track-{track.side}", "hull", np.array([[a, b, c] for a in x for b in (low[1], high[1]) for c in (low[0], high[0])]))
        return out

    def write_json(self):
        tank, track = self.tank, self.tracks[0]
        engine = tank.first("engine")
        number = lambda v: round(float(v), 3) + 0.0  # noqa: E731
        numbers = lambda vs: [number(v) for v in vs]  # noqa: E731
        turrets, guns, armour = [], [], {}
        for i, turret in enumerate(tank.turrets):
            origin, parent, _ = self.nodes[f"turret-{i}"]
            place = self.local(parent, turret.ring.pos)
            turrets.append({"parent": turret.parent, "pos": numbers(place), "yaw": numbers(np.array(turret.yaw) + turret.rest)})
        for i, gun in enumerate(tank.guns):
            blueprint = gun.blueprint
            calibre, charge, kind = blueprint["caliber"], blueprint["breechLength"], "cannon"
            if calibre <= 20:
                kind = "lmg" if charge <= 40 else "mmg" if charge <= 80 else "hmg"
                calibre = 15 if kind == "hmg" else 7.92
            kind = gun.kind or kind
            parent = self.nodes[f"gun-{i}"][1]
            guns.append({
                "turret": gun.turret, "pos": numbers(self.local(parent, gun.pivot.pos)), "pitch": numbers(gun.pitch), "yaw": numbers(gun.yaw),
                "muzzle": numbers(self.local(f"gun-{i}", self.muzzles[i])), "caliber": calibre, "propellant": charge,
                "barrel": number(sum(p["l"] for s in blueprint["segments"] for p in s["segments"]) / 1000), "kind": kind,
                **({"tubes": [numbers(t) for t in gun.tubes]} if getattr(gun, "tubes", None) else {}),
            })
        body = [self.game(t.belt()[0].reshape(-1, 3)) for t in self.tracks]
        for sheet in self.armour.sheets:
            group = armour.setdefault((sheet.node, sheet.layer), [[], []])
            group[0].append(self.local(sheet.node, sheet.tris)[:, ::-1])
            group[1].append(sheet.thick)
            if not sheet.node.startswith("gun"):
                body.append(self.game(sheet.tris).reshape(-1, 3))
        plates = []
        for (node, layer), (tris, thick) in sorted(armour.items(), key=lambda kv: (kv[0][1], list(self.nodes).index(kv[0][0]))):
            tris, thick = np.concatenate(tris), np.concatenate(thick)
            points, index = np.unique(tris.reshape(-1, 3).round(3) + 0.0, axis=0, return_inverse=True)
            index = index.reshape(-1, 3)
            real = (index[:, 0] != index[:, 1]) & (index[:, 1] != index[:, 2]) & (index[:, 2] != index[:, 0])
            plates.append({"node": node, "layer": layer, "points": points.round(3).tolist(), "tris": [[*map(int, i), round(float(t), 1)] for i, t in zip(index[real], thick[real])]})
        body = np.concatenate(body)
        low, high = body.min(axis=0), body.max(axis=0)
        low[1] = 0
        rear, front = track.ground
        out = {
            "id": self.id, "name": tank.name, "tier": tank.tier, "mass": tank.mass,
            "bounds": {"min": numbers(low), "max": numbers(high)},
            "tracks": {"gauge": number(abs(track.middle) * 2), "width": number(track.wide), "length": number(front - rear)} | ({"turn": TURNS} if track.wheeled else {}),
            "engine": {"litres": number(engine["cylinders"] * engine["cylinderDisplacement"]), "cylinders": engine["cylinders"], "tech": number(engine["tech"]), "max_rpm": engine["targetMaxRPM"]},
            "turrets": turrets, "guns": guns, "armor": plates, "modules": self.modules(),
        }
        sys.path.append(str(Path(__file__).resolve().parents[1]))
        import edits
        from layers import sorted_layers
        sorted_layers(out)
        edits.apply_shape(edits.load(), out)
        (OUT / f"{self.id}.json").write_text(edits.shape_text(out), encoding="utf-8", newline="\n")


def resize(id_, factor):
    """Makes a tank larger or smaller, as the workbench does."""
    import edits
    from workbench import scale

    shape, model = OUT / f"{id_}.json", OUT / f"{id_}.glb"
    shape.write_text(edits.shape_text(scale.scale_tank_shape(json.loads(shape.read_text(encoding="utf-8")), factor)), encoding="utf-8", newline="\n")
    model.write_bytes(scale.scale_glb_bytes(model.read_bytes(), factor))


def regeared(id_):
    """Puts the running gear of `gears.py` in, if the tank has any there yet."""
    import regear
    from gears import GEARS

    if id_ in GEARS:
        regear.regear(id_, OUT / f"{id_}.glb")


def export(id_):
    start = time.time()
    tank = Export(id_, *sources()[id_])
    tank.write_glb()
    tank.write_json()
    if id_ in SIZES:
        resize(id_, SIZES[id_])
    regeared(id_)
    left = ", ".join(sorted(set(tank.left_out))) or "-"
    return f"{id_:30} {tank.triangles:6} triangles, step {tank.step}, {tank.said}, {(OUT / f'{id_}.glb').stat().st_size >> 10} KB, {tank.armour.lids} lids, {tank.armour.open:.2%} open, {time.time() - start:.1f} s; left out: {left}"


def main():
    every = list(sources())
    wanted = [i for i in every if not sys.argv[1:] or any(a in i for a in sys.argv[1:])]
    if not wanted:
        sys.exit(f"No such tank. There are: {', '.join(every)}")
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(min(7, len(wanted))) as pool:
        for line in pool.map(export, wanted):
            print(line, flush=True)
    import byhand  # The tanks shaped by hand stay in the list.

    # So do those whose blueprints are on another computer.
    index = OUT / "index.json"
    listed = json.loads(index.read_text(encoding="utf-8")) if index.exists() else []
    done = sorted(i for i in {*every, *byhand.ids(), *listed} if (OUT / f"{i}.glb").exists() and (OUT / f"{i}.json").exists())
    index.write_text(json.dumps(done, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
