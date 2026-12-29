"""Puts buildings together from walls, roofs and the parts of mrow's town kit, and
keeps the collision boxes that belong to them.

A model stands on the origin with its front to +Z. Walls reach 1 m into the ground, so
that a house can stand on a slope.
"""

import math

import numpy as np

import glb

TILE = {"plaster": 3.0, "brick": 2.0, "ashlar": 2.4, "tiles": 2.0, "slate": 2.0, "paint": 1.0, "iron": 1.0, "glass": 1.0}
SUNK = 1.0


def linear(rgb):
    c = np.asarray(rgb, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


class Kit:
    """The parts of town-kit.glb by name."""

    def __init__(self, path):
        self.parts = {}
        doc, blob = glb.load(path)
        for node in doc["nodes"]:
            if "mesh" not in node:
                continue
            assert not {"rotation", "scale", "matrix"} & set(node), node["name"]
            prims = []
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                at = prim["attributes"]
                surface, role = doc["materials"][prim["material"]]["name"].split(":")
                colour = glb.accessor(doc, blob, at["COLOR_0"]).astype(float)[:, :3] / 65535
                prims.append((surface, role, glb.accessor(doc, blob, at["POSITION"]) + np.array(node.get("translation", [0, 0, 0])), glb.accessor(doc, blob, at["NORMAL"]), glb.accessor(doc, blob, at["TEXCOORD_0"]), colour, glb.accessor(doc, blob, prim["indices"]).reshape(-1, 3)))
            self.parts[node["name"].split("-", 1)[1]] = prims


class Model:
    def __init__(self, kit, roles=None):
        self.kit = kit
        self.roles = {"trim": (0.93, 0.91, 0.86), "frame": (0.95, 0.94, 0.91), "accent": (0.36, 0.26, 0.18), "wall": ("plaster", (0.9, 0.84, 0.72)), "roof": ("tiles", (0.78, 0.4, 0.29))}
        self.roles.update(roles or {})
        self.prims = {}
        self.boxes = []
        self.crown = []  # what hides tanks but stops nothing

    # Meshes

    def add(self, surface, pos, normal, uv, colour, tris):
        prim = self.prims.setdefault(surface, {"pos": [], "normal": [], "uv": [], "colour": [], "tris": [], "n": 0})
        prim["tris"].append(np.asarray(tris) + prim["n"])
        prim["n"] += len(pos)
        for key, rows in (("pos", pos), ("normal", normal), ("uv", uv)):
            prim[key].append(np.asarray(rows, float))
        prim["colour"].append(np.broadcast_to(colour, (len(pos), 3)))

    def poly(self, look, *points):
        """A flat polygon, counter-clockwise from outside; the first edge is its foot."""
        surface, rgb = look
        p = np.array(points, float)
        right = p[1] - p[0]
        right /= np.linalg.norm(right)
        out = np.zeros(3)
        for i in range(1, len(p) - 1):
            out += np.cross(p[i] - p[0], p[i + 1] - p[0])
        out /= np.linalg.norm(out)
        up = np.cross(out, right)
        # Anchored to the world, so that neighbouring walls line up.
        uv = np.stack([p @ right, -(p @ up)], 1) / TILE[surface]
        self.add(surface, p, np.tile(out, (len(p), 1)), uv, linear(rgb), [[0, i, i + 1] for i in range(1, len(p) - 1)])

    def block(self, look, centre, half, top=None):
        """An upright box; `top` scales its upper face for a taper."""
        c, h = np.array(centre, float), np.array(half, float)
        t = 1 if top is None else top
        low = [c + h * (x, -1, z) for x, z in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        high = [c + h * (x * t, 1, z * t) for x, z in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        for i in range(4):
            j = (i + 1) % 4
            self.poly(look, low[i], low[j], high[j], high[i])
        self.poly(look, *high)
        self.poly(look, *low[::-1])

    def part(self, name, at, yaw=0.0, scale=(1, 1, 1), **roles):
        """A part of the kit, turned `yaw` degrees left. It faces +Z before that."""
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        turn = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        looks = {**self.roles, **roles}
        for surface, role, pos, normal, uv, colour, tris in self.kit.parts[name]:
            if role in ("wall", "roof"):
                surface, rgb = looks[role]
                tint = linear(rgb)
            else:
                tint = colour if role == "own" else linear(looks[role])
            self.add(surface, pos * scale @ turn.T + at, normal @ turn.T, uv, tint, tris)

    def tube(self, look, centre, radius, top_radius, low, high, sides=12):
        ring = [(math.cos(2 * math.pi * i / sides), -math.sin(2 * math.pi * i / sides)) for i in range(sides)]
        x, z = centre
        foot = [np.array([x + a * radius, low, z + b * radius]) for a, b in ring]
        head = [np.array([x + a * top_radius, high, z + b * top_radius]) for a, b in ring]
        for i in range(sides):
            j = (i + 1) % sides
            self.poly(look, foot[i], foot[j], head[j], head[i])
        if top_radius > 0.05:
            self.poly(look, *head)

    # Collision

    def box(self, centre, half, yaw=0):
        self.boxes.append({"center": [round(float(v), 2) for v in centre], "half": [round(float(v), 2) for v in half], "yaw": yaw})

    def crown_box(self, centre, half):
        self.crown.append({"center": [round(float(v), 2) for v in centre], "half": [round(float(v), 2) for v in half]})

    # Buildings

    def wing(self, length, depth, eave, ridge, at=(0, 0), along="x", wall=None, roof=None, over=0.45, plinth=True, hip=0.0, solid=True):
        """A wing with a pitched roof, its ridge running along X or Z. `hip` cuts the
        gables back by that many metres at the ridge."""
        wall, roof = wall or self.roles["wall"], roof or self.roles["roof"]
        x0, z0 = at
        if along == "x":
            place = lambda a, y, b: (x0 + a, y, z0 + b)
        else:
            place = lambda a, y, b: (x0 + b, y, z0 - a)
        l, d = length / 2, depth / 2
        for s in (1, -1):
            self.poly(wall, place(-l * s, -SUNK, d * s), place(l * s, -SUNK, d * s), place(l * s, eave, d * s), place(-l * s, eave, d * s))
            foot = [place(l * s, -SUNK, d * s), place(l * s, -SUNK, -d * s), place(l * s, eave, -d * s)]
            self.poly(wall, *foot, *([place(l * s, ridge - 0.1, 0)] if not hip else []), place(l * s, eave, d * s))
        rise = (ridge - eave) / d
        lift, lo = 0.14, eave - rise * over
        end = l + over * (0.7 if not hip else 1)
        top = l - hip if hip else end
        for s in (1, -1):
            e, t = end * s, top * s
            self.poly(roof, place(-e, lo + lift, (d + over) * s), place(e, lo + lift, (d + over) * s), place(t, ridge + lift, 0), place(-t, ridge + lift, 0))
            under = ("paint", (0.36, 0.27, 0.18))
            self.poly(under, place(e, lo, (d + over) * s), place(-e, lo, (d + over) * s), place(-t, ridge, 0), place(t, ridge, 0))
            self.poly(under, place(-e, lo, (d + over) * s), place(e, lo, (d + over) * s), place(e, lo + lift, (d + over) * s), place(-e, lo + lift, (d + over) * s))
            if hip:
                self.poly(roof, place(e, lo + lift, (d + over) * s), place(e, lo + lift, -(d + over) * s), place(t, ridge + lift, 0))
            else:
                for q in (1, -1):
                    edge = [place(e, lo, (d + over) * q), place(e, ridge, 0), place(e, ridge + lift, 0), place(e, lo + lift, (d + over) * q)]
                    self.poly(under, *(edge if q * s > 0 else edge[::-1]))
        if plinth:
            stone = ("ashlar", (0.62, 0.59, 0.53))
            half = (l + 0.06, (0.45 + SUNK) / 2, d + 0.06)
            self.block(stone, (x0, (0.45 - SUNK) / 2, z0), half if along == "x" else half[::-1])
        if solid:
            flat = lambda a, y, b: (a, y, b) if along == "x" else (b, y, a)
            self.box((x0, (eave - SUNK) / 2, z0), flat(l, (eave + SUNK) / 2, d))
            steps = 3 if ridge - eave > 2.4 else 2
            step = (ridge - eave) / steps
            for i in range(steps):
                share = 1 - (i + 0.5) / steps
                self.box((x0, eave + (i + 0.5) * step, z0), flat(l - hip * (1 - share), step / 2, d * share))

    def row(self, name, width, at, yaw, height, count, scale=(1, 1, 1), skip=(), **roles):
        """`count` parts spread evenly along a wall `width` long whose middle is `at` (x, z)."""
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for i in range(count):
            if i in skip:
                continue
            a = ((i + 0.5) / count - 0.5) * width
            self.part(name, (at[0] + a * c, height, at[1] - a * s), yaw, scale, **roles)

    def strip(self, name, width, at, yaw, height, **roles):
        """A part 1 m long stretched along a whole wall."""
        self.part(name, (at[0], height, at[1]), yaw, (width, 1, 1), **roles)

    def save(self, path, textures):
        prims = {}
        for surface, prim in self.prims.items():
            prims[surface] = {key: np.vstack(prim[key]) for key in ("pos", "normal", "uv", "colour", "tris")}
        glb.write(path, prims, textures)
