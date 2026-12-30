"""Reads a Sprocket blueprint: its parts, where they stand and which node of the
exported tank each one moves with.

Everything here is in Sprocket's own frame: left-handed, +X right, +Y up and
+Z ahead, in metres. `export.py` turns it into the game's frame at the end.
"""

import json
import re
import unicodedata
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from parts import ROOF_GUNS
from roster import ADDED, MENDED, MOVED, REMOVED, ROSTER

FACTIONS = Path.home() / "Documents/My Games/Sprocket/Factions"
DOWNLOADS = Path.home() / "Downloads"  # Files not put into the game's folder yet.
# A ring at least this wide, in mm, is a turret. Smaller ones are a trick to
# hang a mantlet or a hull machine gun on.
TURRET_RING = 400


def sources():
    """Path, tier and name of every tank by its id: those of the faction cz-tree
    that have a tier in their file's name, and those of the roster."""
    found = {}

    def add(path, tier, name):
        if name in REMOVED:
            return
        tier = MOVED.get(name, tier)
        plain = unicodedata.normalize("NFKD", f"T{tier} - {name}".replace("ı", "i")).encode("ascii", "ignore").decode()
        plain = re.sub(r"\(t\)", "t", plain.lower())
        found[re.sub(r"[^a-z0-9]+", "-", plain).strip("-")] = (path, tier, name)

    for path in (FACTIONS / "cz-tree/Blueprints/Vehicles").glob("T*.blueprint"):
        if name := re.fullmatch(r"T(\d+) - (.+)", path.stem.strip()):
            add(path, int(name[1]), " ".join(name[2].split()))
    for (faction, file), (tier, name) in ROSTER.items():
        path = FACTIONS / faction / "Blueprints/Vehicles" / f"{file}.blueprint"
        fresh = DOWNLOADS / path.name
        add(fresh if faction == "downloads" and not path.exists() and fresh.exists() else path, tier, name)
    return dict(sorted(found.items()))


def frame(place):
    """A part's own frame, by Unity's order of turns (Z, X, Y), unscaled."""
    x, y, z = np.radians(place["rot"][:3])
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    out = np.eye(4)
    out[:3, :3] = [
        [cy * cz + sy * sx * sz, sy * sx * cz - cy * sz, sy * cx],
        [cx * sz, cx * cz, -sx],
        [cy * sx * sz - sy * cz, sy * sz + cy * sx * cz, cy * cx],
    ]
    out[:3, 3] = place["pos"]
    return out


class Part:
    """One object of the blueprint: `at` is its frame in the vehicle, unscaled."""

    def __init__(self, data):
        self.data = data
        self.id, self.guid = data["vuid"], data["guid"][:8]
        self.scale = np.array(data["transform"]["scale"], float)
        self.above, self.under, self.at = None, [], None

    def __contains__(self, key):
        return key in self.data

    @property
    def pos(self):
        return self.at[:3, 3]

    def line(self):
        """This part and all it hangs on, up to the hull."""
        part = self
        while part:
            yield part
            part = part.above


class Plates:
    """A mesh the player shaped, in the vehicle's frame, wound outwards."""

    def __init__(self, part, data, mirror=None):
        self.part, self.mirrored = part, mirror is not None
        points = np.array(data["mesh"]["vertices"], float).reshape(-1, 3) * part.scale
        # A file may hold a broken point (NaN) that no plate uses.
        if not (whole := np.isfinite(points).all(axis=1)).all():
            points[~whole] = points[whole][0]
        points = points @ part.at[:3, :3].T + part.pos
        if mirror is not None:
            local = (points - mirror[:3, 3]) @ mirror[:3, :3]
            points = (local * [-1, 1, 1]) @ mirror[:3, :3].T + mirror[:3, 3]
        # In this left-handed frame the right-hand rule points out of a plate as it
        # is stored, and into a mirrored copy.
        flip = -1 if self.mirrored else 1
        self.points = points
        self.faces = [f["v"][::flip] for f in data["mesh"]["faces"]]
        self.thick = [f["t"][::flip] for f in data["mesh"]["faces"]]
        self.smooth = data["smoothAngle"]
        self.rivets = data.get("rivets") or {}
        self.base = part.guid == "7f8a9d20"
        self.node = None
        size = np.ptp(points, axis=0) if len(points) else np.zeros(3)
        self.size = float(np.linalg.norm(size))


class Gun:
    def __init__(self, part, blueprint):
        self.part, self.blueprint = part, blueprint
        self.pivot = part  # What tilts with the gun hangs on this.
        self.pitch, self.yaw = [0.0, 0.0], [0.0, 0.0]
        self.turret, self.kind = -1, None


class RoofGun(Gun):
    """A commander's machine gun: one of Sprocket's own parts, a mere ornament there."""

    def __init__(self, part, turret, high, barrel):
        # As if it were a 20 mm gun with the charge of a medium machine gun.
        super().__init__(part, {"caliber": 20, "breechLength": 60, "segments": [{"segments": [{"l": barrel * 1000}]}]})
        self.pivot = SimpleNamespace(pos=part.pos + part.at[:3, 1] * high)
        self.turret, self.barrel = turret, barrel
        self.pitch, self.yaw = [-8.0, 60.0], [-180.0, 180.0]


# Tanks whose main gun throws flame. In Sprocket it can only be a cannon.
FLAMERS = {"PM-1"}
# Rocket launchers are mere plates in Sprocket: which part it is by its number of
# faces, where it tilts, how far it is tilted there, where its mouth is and its limits.
# Tubes far apart are listed by where they are from the mouth.
LAUNCHERS = {
    "Holub 2x75": {"faces": 546, "pivot": (0, 2.42, -0.26), "tilt": 12, "mouth": (0, 0.05, 0.42), "pitch": [-6.0, 35.0], "calibre": 70},
    "BVP-78": {"faces": 195, "pivot": (0, 2.08, 0.77), "tilt": 0, "mouth": (0, 0, 0.64), "pitch": [-6.0, 20.0], "calibre": 130,
               "tubes": [(0.975, 0.12), (-0.975, 0.12), (0.975, -0.115), (-0.975, -0.115)]},
}


class Launcher(Gun):
    def __init__(self, part, turret, about):
        super().__init__(part, {"caliber": about["calibre"], "breechLength": 0, "segments": [{"segments": [{"l": 1000}]}]})
        self.pivot = SimpleNamespace(pos=np.array(about["pivot"], float))
        self.turret, self.pitch, self.mouth, self.tilt = turret, list(about["pitch"]), about["mouth"], np.radians(about["tilt"])
        self.kind, self.tubes = "rocket", about.get("tubes")

    def level(self, points):
        """The plates as they are when it points straight ahead."""
        x, y, z = (points - self.pivot.pos).T
        s, c = np.sin(self.tilt), np.cos(self.tilt)
        return np.stack([x, y * c - z * s, y * s + z * c], axis=1) + self.pivot.pos


# Machine guns made of plates: the numbers of the parts that move, where they
# turn in the ball, how far the muzzle is from there and on what they sit.
PLATE_GUNS = {
    "Praga V-8-H": [
        {"parts": (294, 302), "pivot": (0.39, 1.58, 1.2), "long": 0.51, "turret": 0},
        {"parts": (464, 466), "pivot": (-0.17, 1.04, 1.99), "long": 0.49, "turret": -1},
    ]
}


class PlateGun(Launcher):
    def __init__(self, part, about):
        limits = {"calibre": 20, "tilt": 0, "pitch": [-10.0, 20.0], "mouth": (0, 0, about["long"])}
        super().__init__(part, about["turret"], {**about, **limits})
        # As if it had the charge of a medium machine gun.
        self.blueprint["breechLength"] = 60
        self.blueprint["segments"] = [{"segments": [{"l": about["long"] * 1000}]}]
        self.yaw, self.kind = [-12.0, 12.0], None


class Turret:
    def __init__(self, ring, width, yaw):
        self.ring, self.width, self.yaw, self.parent = ring, width, yaw, -1
        # Some turrets stand turned about, and their limits are from there.
        self.rest = 180.0 if ring.at[2, 2] < -0.5 else 0.0


class Tank:
    def __init__(self, path, tier, name):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        self.tier, self.name, self.mass = tier, name, data["header"]["mass"]
        self.prints = {b["id"]: b["blueprint"] for b in data["blueprints"]}
        self.types = {b["id"]: b["type"] for b in data["blueprints"]}
        self.parts = {o["vuid"]: Part(o) for o in data["objects"]}
        hull = next(o["vuid"] for o in data["objects"] if o["pvuid"] not in self.parts)
        for i, (guid, place) in enumerate(ADDED.get(name, ())):
            self.parts[f"added-{i}"] = Part({"vuid": f"added-{i}", "pvuid": hull, "guid": guid, "transform": {"pos": place, "rot": [0, 0, 0], "scale": [1, 1, 1]}})
        for part in self.parts.values():
            part.above = self.parts.get(part.data["pvuid"])
            if part.above:
                part.above.under.append(part)
        for part in self.parts.values():
            part.at = np.eye(4)
            for up in part.line():
                part.at = frame(up.data["transform"]) @ part.at
        self.root = next(p for p in self.parts.values() if not p.above)
        self.ground = -self.first("chassis")["groundClearance"] / 1000
        self.paint = self.prints[self.first("paintJobRegister")["paintJobIDs"][0]]
        meshes = {m["vuid"]: m["meshData"] for m in data["meshes"]}
        self._guns()
        self._launcher(meshes)
        self._plates(meshes)

    def first(self, kind):
        return next(self.prints[i] for i, t in self.types.items() if t == kind)

    def print_of(self, part, key):
        return self.prints[part.data[key]] if key in part else None

    def having(self, key):
        return [p for p in self.parts.values() if key in p]

    # Guns and turrets

    def _limits(self, ring):
        for part in [p for c in ring.under for p in (c, *c.under)] + ring.under:
            if "traverseConstraintsVuid" in part:
                limits = self.prints[part.data["traverseConstraintsVuid"]]
                return [float(limits["minRot"]), float(limits["maxRot"])]
        return [0.0, 0.0]

    def _guns(self):
        guns = [Gun(p, self.prints[p.data["cannonBlueprintVuid"]]) for p in self.having("cannonBlueprintVuid")]
        # The largest first, and of two alike the one that fires first.
        fires = lambda g: self.prints[g.part.data["cannonInstanceBlueprintVuid"]].get("fireGroup", 0)  # noqa: E731
        # A tank with nothing but 20 mm guns, which stand for machine guns, leads with the strongest.
        small = max((g.blueprint["caliber"] for g in guns), default=0) <= 20
        guns.sort(key=lambda g: (-g.blueprint["caliber"], -g.blueprint["breechLength"] if small else 0, fires(g), g.part.pos[0]))
        self.guns, self.turrets, rings = guns, [], {}
        for gun in guns:
            for part in gun.part.line():
                if "ringBlueprintVuid" in part:
                    low, high = self._limits(part)
                    width = self.print_of(part, "ringBlueprintVuid")["ringDiameter"]
                    if abs(part.at[1, 1]) < 0.7:
                        gun.pivot, gun.pitch = part, [low, high] if part.at[0, 1] < 0 else [-high, -low]
                    elif width >= TURRET_RING:
                        if part.id not in rings:
                            rings[part.id] = len(self.turrets)
                            self.turrets.append(Turret(part, width / 1000, [-high, -low]))
                        gun.turret = rings[part.id]
                        break
                    else:
                        gun.yaw = [-high, -low]
                elif "trunnions" in part:
                    drive = next((p for p in part.above.under if "layingDriveBlueprintVuid" in p), None)
                    if drive:
                        lay = self.print_of(drive, "layingDriveBlueprintVuid")
                        gun.pivot = part
                        gun.pitch = [lay["elevation"]["min"], lay["elevation"]["max"]]
                        gun.yaw = [-lay["azimuth"]["max"], -lay["azimuth"]["min"]]
        for turret in self.turrets:
            up = next((rings[p.id] for p in turret.ring.line() if p is not turret.ring and p.id in rings), -1)
            turret.parent = up
        # What moves with what. Two guns on one pivot share its parts with the first.
        self.moves = {t.ring.id: f"turret-{i}" for i, t in enumerate(self.turrets)}
        for i, gun in enumerate(guns):
            self.moves.setdefault(gun.pivot.id, f"gun-{i}")
            self.moves[gun.part.id] = f"gun-{i}"

        for part in self.parts.values():
            if part.guid in ROOF_GUNS:
                high, _, barrel = ROOF_GUNS[part.guid]
                kind, _, n = self.node(part).partition("-")
                turret = guns[int(n)].turret if kind == "gun" else int(n) if kind == "turret" else -1
                gun = RoofGun(part, turret, high, barrel)
                if turret < 0 and any(t.yaw[1] - t.yaw[0] >= 360 for t in self.turrets):
                    # In the bow, with the rest of the tank behind it.
                    gun.pitch, gun.yaw = [-10.0, 20.0], [-15.0, 15.0]
                guns.append(gun)

    def _launcher(self, meshes):
        if self.name in FLAMERS:
            self.guns[0].kind = "flame"
        for about in PLATE_GUNS.get(self.name, ()):
            made = [p for p in self.parts.values() if p.id in about["parts"]]
            for part in made:
                self.moves[part.id] = f"gun-{len(self.guns)}"
            self.guns.append(PlateGun(made[0], about))
        if not (about := LAUNCHERS.get(self.name)):
            return
        body = lambda p: meshes[self.print_of(p, "structureBlueprintVuid")["bodyMeshVuid"]]["mesh"]["faces"]  # noqa: E731
        made = [p for p in self.having("structureBlueprintVuid") if len(body(p)) == about["faces"]]
        part = made[0]
        gun = Launcher(part, int(self.node(part).removeprefix("turret-")), about)
        for p in made if gun.tubes else made[:1]:
            self.moves[p.id] = f"gun-{len(self.guns)}"
        self.guns.append(gun)

    def node(self, part):
        return next((self.moves[p.id] for p in part.line() if p.id in self.moves), "hull")

    # Plates

    def _plates(self, meshes):
        self.plates = []
        for part in self.having("structureBlueprintVuid"):
            data = meshes[self.print_of(part, "structureBlueprintVuid")["bodyMeshVuid"]]
            ring = part.above if part.above and "ringBlueprintVuid" in part.above else None
            trick = ring and self.print_of(ring, "ringBlueprintVuid")["ringDiameter"] < TURRET_RING
            if not data["mesh"]["faces"] or (trick and len(data["mesh"]["faces"]) < 3):
                continue  # The stub that Sprocket needs on every ring.
            both = [None]
            # A plate marked as mirrored is stored once: its twin is made here.
            # Every other kind of part has its twin in the blueprint.
            if part.data["flags"] & 4 and part.data["transform"]["mirrorVuid"] == -1:
                both.append(self._middle(part))
            for mirror in both:
                plates = Plates(part, data, mirror)
                plates.node, plates.trick = self.node(part), bool(trick)
                for gun in self.guns:
                    if isinstance(gun, Launcher) and plates.node == self.moves[gun.part.id]:
                        plates.points = gun.level(plates.points)
                self.plates.append(plates)
        for points, thick in MENDED.get(self.name, ()):
            self.plates[0].faces.append(list(points))
            self.plates[0].thick.append([thick] * len(points))

    def _middle(self, part):
        """The frame whose x = 0 a mirrored part is mirrored in."""
        for up in part.line():
            if up is not part and up.guid == "7f8a9d20" and abs(up.at[0, 0]) > 0.9:
                return up.at
        return self.root.at
