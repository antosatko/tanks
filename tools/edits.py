"""Changes made by hand in the workbench. They stand in edits.json, so that the
balance rules and the exporter keep them when they write the tanks anew.

{"t4-ptbk": {"hp": [430, 480], "armor/hull": {"-2310,3120,440x-": [20.0, 35]}}}

Each pair is what the rules or the blueprint say, and what stands instead.
Plates go by where they are (plate_key), as their numbers change.
"""
import json
import math
from pathlib import Path

FILE = Path(__file__).resolve().parent / "edits.json"


def load(file=None):
    file = file or FILE
    return json.loads(file.read_text("utf-8")) if file.exists() else {}


def text(edits):
    return json.dumps({i: e for i, e in sorted(edits.items()) if e}, ensure_ascii=False, indent=1) + "\n"


def step(data, path):
    """The object that holds the last key of a path, and that key."""
    *way, last = path.split(".")
    for key in way:
        data = data[int(key)] if isinstance(data, list) else data[key]
    return data, int(last) if isinstance(data, list) else last


def get(data, path):
    holder, key = step(data, path)
    return holder[key]


def put(data, path, value):
    holder, key = step(data, path)
    holder[key]  # It has to be there already.
    holder[key] = value


def shape_text(data):
    """A tank as a file: one list to a line keeps it readable and small."""
    lines = []
    for key, value in data.items():
        encoded_key = json.dumps(key, ensure_ascii=False)
        if isinstance(value, list) and value:
            body = ",\n    ".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in value)
            lines.append(f"  {encoded_key}: [\n    {body}\n  ]")
        else:
            lines.append(f"  {encoded_key}: {json.dumps(value, ensure_ascii=False)}")
    return "{\n" + ",\n".join(lines) + "\n}\n"


def rest(turret):
    """The way a turret faces at rest, in radians: ahead if it can, else the middle of
    its reach. As TurretShape::rest in the game."""
    low, high = turret["yaw"]
    return 0.0 if low <= 0 <= high else math.radians((low + high) / 2)


def turned(point, yaw):
    x, y, z = point
    if not yaw:
        return x, y, z
    c, s = math.cos(yaw), math.sin(yaw)
    return x * c + z * s, y, z * c - x * s


def placed(tank):
    """For every node a function that takes a point from its frame to the hull's,
    with turrets at rest and guns level."""
    frames = {"hull": ((0, 0, 0), 0.0)}

    def on(parent, pos, yaw):
        origin, turn = frames[parent]
        return tuple(a + b for a, b in zip(origin, turned(pos, turn))), turn + yaw

    for i, t in enumerate(tank["turrets"]):
        frames[f"turret-{i}"] = on("hull" if t["parent"] < 0 else f"turret-{t['parent']}", t["pos"], rest(t))
    for i, g in enumerate(tank["guns"]):
        frames[f"gun-{i}"] = on("hull" if g["turret"] < 0 else f"turret-{g['turret']}", g.get("pos", (0, 0, 0)), 0.0)

    def place(node, point):
        origin, turn = frames.get(node, frames["hull"])
        return tuple(a + b for a, b in zip(origin, turned(point, turn)))
    return place


def plate_key(group, tri):
    """A name for a triangle: the sum of its corners in mm and the way it faces."""
    a, b, c = (group["points"][k] for k in tri[:3])
    u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
    n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    k = max(range(3), key=lambda k: abs(n[k]))
    return ",".join(str(round((a[i] + b[i] + c[i]) * 1000)) for i in range(3)) + "xyz"[k] + ("+" if n[k] > 0 else "-")


def move(shape, moves):
    """Gives plates another layer: {(group, index): layer}."""
    wanted = [{"node": g["node"], "layer": g["layer"], "tris": []} for g in shape["armor"]]
    for g, group in enumerate(shape["armor"]):
        for i, (a, b, c, mm) in enumerate(group["tris"]):
            layer = moves.get((g, i), group["layer"])
            home = next((w for w in wanted if (w["node"], w["layer"]) == (group["node"], layer)), None)
            if home is None:
                wanted.append(home := {"node": group["node"], "layer": layer, "tris": []})
            home["tris"].append([*(tuple(group["points"][k]) for k in (a, b, c)), mm])
    shape["armor"] = []
    for w in wanted:
        if w["tris"]:
            points = sorted({p for t in w["tris"] for p in t[:3]})
            at = {p: k for k, p in enumerate(points)}
            shape["armor"].append({"node": w["node"], "layer": w["layer"], "points": [list(p) for p in points], "tris": [[*(at[p] for p in t[:3]), t[3]] for t in w["tris"]]})


def apply_stats(edits, stats):
    """Puts the changes for a tank into its stats, and what they replace into the changes."""
    mine = edits.get(stats["id"], {})
    for path, pair in mine.items():
        if path in ("name", "tier") or path.startswith(("armor/", "layer/", "mounts.")):
            continue
        try:
            if path != "class":
                pair[0] = get(stats, path)
            put(stats, path, pair[1])
        except (KeyError, IndexError, TypeError):
            print(f"{stats['id']}: there is no {path} any more, the change is left out")
    return mine


def apply_shape(edits, shape):
    """The same for the name and the plates of a tank fresh from its blueprint."""
    for path, change in edits.get(shape["id"], {}).items():
        if path == "name":
            change[0], shape["name"] = shape["name"], change[1]
        elif path == "tier":
            change[0], shape["tier"] = shape["tier"], change[1]
        elif path.startswith("mounts."):
            # Another type of gun. The third entry is its old stats, which stay as they are.
            try:
                change[0] = get(shape, "guns" + path[6:])
                put(shape, "guns" + path[6:], change[1])
            except (IndexError, KeyError):
                print(f"{shape['id']}: there is no {path} any more, the change is left out")
        elif path.startswith("armor/"):
            found = set()
            for group in shape["armor"]:
                for t in group["tris"] if group["node"] == path[6:] else ():
                    key = plate_key(group, t)
                    if key in change and abs(t[3] - change[key][0]) < 0.06:
                        t[3] = change[key][1]
                        found.add(key)
            tell_lost(shape, path, len(change) - len(found))
    # Last, as plates change their numbers.
    for path, change in edits.get(shape["id"], {}).items():
        if path.startswith("layer/"):
            moves, found = {}, set()
            for g, group in enumerate(shape["armor"]):
                for i, t in enumerate(group["tris"]) if group["node"] == path[6:] else ():
                    key = plate_key(group, t)
                    if key in change:
                        change[key][0] = group["layer"]
                        moves[g, i] = change[key][1]
                        found.add(key)
            move(shape, moves)
            tell_lost(shape, path, len(change) - len(found))


def tell_lost(shape, path, lost):
    if lost:
        print(f"{shape['id']}: {lost} changed plates of {path[6:]} are not in the blueprint any more")


def modernise(edits, id_, shape):
    """Changes of plates once went by number and layer. Whether there were any."""
    mine, old = edits.get(id_, {}), 0
    for path in [p for p in mine if p.startswith("armor/") and p.count("/") == 2]:
        _, node, layer = path.split("/")
        group = next((g for g in shape["armor"] if (g["node"], g["layer"]) == (node, layer)), None)
        for i, pair in mine.pop(path).items():
            if group and int(i) < len(group["tris"]) and abs(group["tris"][int(i)][3] - pair[1]) < 0.06:
                mine.setdefault(f"armor/{node}", {})[plate_key(group, group["tris"][int(i)])] = pair
            else:
                tell_lost(shape, f"armor/{node}", 1)
        old += 1
    return old > 0
