"""Data access and safety checks for the local Tanks workbench.

The workbench deliberately uses the same JSON files as the game.  It does not
create a parallel save format and it never writes a file without an explicit
save/bulk/run request from the UI.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import shutil
import struct
import sys
import threading
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from . import scale

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import edits  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TANK_DIR = ROOT / "assets" / "tanks"
MAP_DIR = ROOT / "assets" / "maps"
RECORD_DIR = ROOT / "records"
WEBSITE_DIR = ROOT / "website"
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

ID_RE = re.compile(r"[a-z0-9-]+")
CLASSES = {"light", "medium", "heavy", "td", "spg"}
GUN_KINDS = {"cannon", "lmg", "mmg", "hmg", "flame", "rocket"}
SHELL_KINDS = {"ap", "apcr", "aphe", "heat", "he", "hesh", "flame"}
LAYERS = {"main", "spaced"}
DOCUMENTS = {
    "balance_tables": TOOLS_DIR / "balance_tables.json",
    "about": WEBSITE_DIR / "about.json",
}


class WorkbenchError(Exception):
    """An error that can be shown directly in the workbench."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise WorkbenchError(f"Missing file: {path.relative_to(ROOT)}", 404) from exc
    except json.JSONDecodeError as exc:
        raise WorkbenchError(f"Invalid JSON in {path.relative_to(ROOT)}: {exc}", 400) from exc
    except OSError as exc:
        raise WorkbenchError(f"Cannot read {path.relative_to(ROOT)}: {exc}") from exc


def finite_numbers(value: Any, path: str = "data") -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise WorkbenchError(f"{path} contains a non-finite number")
    if isinstance(value, dict):
        for key, item in value.items():
            finite_numbers(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            finite_numbers(item, f"{path}[{index}]")


def require_id(id_: str) -> str:
    if not isinstance(id_, str) or not ID_RE.fullmatch(id_):
        raise WorkbenchError("Tank and map ids may contain only lowercase letters, numbers and dashes")
    return id_


def tank_ids() -> list[str]:
    index = read_json(TANK_DIR / "index.json")
    if not isinstance(index, list) or any(not isinstance(x, str) for x in index):
        raise WorkbenchError("assets/tanks/index.json must be a list of ids")
    for id_ in index:
        require_id(id_)
    if len(index) != len(set(index)):
        raise WorkbenchError("assets/tanks/index.json contains a duplicate id")
    return index


def map_ids() -> list[str]:
    index = read_json(MAP_DIR / "index.json")
    if not isinstance(index, list) or any(not isinstance(x, str) for x in index):
        raise WorkbenchError("assets/maps/index.json must be a list of ids")
    for id_ in index:
        require_id(id_)
    return index


def checked_tank_id(id_: str) -> str:
    require_id(id_)
    if id_ not in tank_ids():
        raise WorkbenchError(f"Unknown tank id: {id_}", 404)
    return id_


def checked_map_id(id_: str) -> str:
    require_id(id_)
    if id_ not in map_ids():
        raise WorkbenchError(f"Unknown map id: {id_}", 404)
    return id_


def validate_tank(id_: str, shape: Any, stats: Any) -> None:
    """Check the contract shared by the exporter, game and simulation."""
    if not isinstance(shape, dict) or not isinstance(stats, dict):
        raise WorkbenchError("A tank needs both a shape object and a stats object")
    finite_numbers(shape, "shape")
    finite_numbers(stats, "stats")
    if shape.get("id") != id_ or stats.get("id") != id_:
        raise WorkbenchError("The shape and stats ids must match the tank id")
    if not isinstance(shape.get("name"), str) or not shape["name"].strip():
        raise WorkbenchError("The tank name cannot be empty")
    tier = shape.get("tier")
    if isinstance(tier, bool) or not isinstance(tier, int) or not 1 <= tier <= 10:
        raise WorkbenchError("Tier must be a whole number from 1 to 10")
    if stats.get("tier") != tier:
        raise WorkbenchError("Shape and stats tiers must match; renaming an id is a separate operation")
    if stats.get("class") not in CLASSES:
        raise WorkbenchError(f"Class must be one of: {', '.join(sorted(CLASSES))}")
    if not isinstance(shape.get("mass"), (int, float)) or isinstance(shape.get("mass"), bool) or shape["mass"] <= 0:
        raise WorkbenchError("Mass must be a positive number")
    for key in ("hp", "speed", "reverse", "power", "hull_turn", "turret_turn", "view_range"):
        value = stats.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise WorkbenchError(f"stats.{key} must be a number")
    for key, value in stats.get("concealment", {}).items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 0.9:
            raise WorkbenchError(f"Hiding ({key}) must be from 0 to 0.9")
    guns = shape.get("guns")
    stat_guns = stats.get("guns")
    if not isinstance(guns, list) or not guns or not isinstance(stat_guns, list) or len(guns) != len(stat_guns):
        raise WorkbenchError("Shape and stats must contain the same non-zero number of guns")
    for index, (gun, stat) in enumerate(zip(guns, stat_guns)):
        if not isinstance(gun, dict) or not isinstance(stat, dict):
            raise WorkbenchError(f"Gun {index} must be an object in both files")
        if gun.get("kind") not in GUN_KINDS:
            raise WorkbenchError(f"Gun {index} has an unknown kind")
        shells = stat.get("shells")
        if not isinstance(shells, list) or not shells:
            raise WorkbenchError(f"Gun {index} needs at least one shell")
        for shell in shells:
            if not isinstance(shell, dict) or shell.get("kind") not in SHELL_KINDS:
                raise WorkbenchError(f"Gun {index} contains an unknown shell kind")
            pen = shell.get("pen")
            if not isinstance(pen, list) or len(pen) != 2:
                raise WorkbenchError(f"Gun {index} shell penetration must contain 100 m and 500 m values")
    if not isinstance(shape.get("armor"), list) or not shape["armor"]:
        raise WorkbenchError("The tank needs at least one armour group")
    for group in shape["armor"]:
        if not isinstance(group, dict) or group.get("layer") not in LAYERS:
            raise WorkbenchError("Each armour group needs a main or spaced layer")
        if not isinstance(group.get("points"), list) or not isinstance(group.get("tris"), list):
            raise WorkbenchError("Each armour group needs points and triangles")
        for tri in group["tris"]:
            if not isinstance(tri, list) or len(tri) < 4:
                raise WorkbenchError("Each armour triangle needs three point indices and a thickness")
            if any(isinstance(index, bool) or not isinstance(index, int) or index < 0 for index in tri[:3]):
                raise WorkbenchError("Armour point indices must be non-negative whole numbers")
            if any(index >= len(group["points"]) for index in tri[:3]):
                raise WorkbenchError("An armour triangle refers to a missing point")
            thickness = tri[3]
            if isinstance(thickness, bool) or not isinstance(thickness, (int, float)) or not math.isfinite(thickness) or thickness <= 0:
                raise WorkbenchError("Armour thickness must be a positive finite number")
    if not isinstance(shape.get("modules"), list) or not isinstance(stats.get("modules"), dict):
        raise WorkbenchError("Module boxes and module health must be present")


# What the page may change. The game reads whole numbers for some, and refuses
# to load a tank with 4.5 shells.
WHOLE = re.compile(r"guns\.\d+\.(burst|ammo)")
NUMBERS = re.compile(
    r"hp|speed|reverse|power|hull_turn|turret_turn|moving_spread|view_range|concealment\.(still|moving|fired)|modules\.[a-z-]+"
    r"|guns\.\d+\.(reload|burst|burst_gap|aim_time|dispersion|gun_turn|ammo)"
    r"|guns\.\d+\.shells\.\d+\.(pen\.[01]|damage|module_damage|velocity|radius)"
)
# These may be nothing at all; everything else has to be above it.
ZERO = re.compile(r"reverse|turret_turn|guns\.\d+\.(burst_gap|ammo|gun_turn)|guns\.\d+\.shells\.\d+\.(module_damage|radius)")
LOAD = re.compile(r"(guns\.\d+\.shells)(?:\.(\d+)\.(.+))?")
MOST_SHELLS = 3  # Keys 1 to 3, and as many places on the screen.
UNDO: list[list[tuple[Path, bytes | None]]] = []


def edits_file() -> Path:
    return ROOT / "tools" / "edits.json"


def plain_number(value: Any, what: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise WorkbenchError(f"{what} has to be a number")
    value = round(float(value), 4)
    return int(value) if value == int(value) else value


def checked_value(path: str, value: Any) -> Any:
    """A changed value as the game can read it, or an error in plain words."""
    if path == "name":
        if not isinstance(value, str) or not value.strip() or len(value) > 60:
            raise WorkbenchError("A name needs 1 to 60 letters")
        return value.strip()
    if path == "tier":
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 10:
            raise WorkbenchError("The tier has to be a whole number from 1 to 10")
        return value
    if path == "class":
        if value not in CLASSES:
            raise WorkbenchError(f"There is no class {value}")
        return value
    if re.fullmatch(r"guns\.\d+\.shells\.\d+\.kind", path):
        if value not in SHELL_KINDS:
            raise WorkbenchError(f"There is no shell of kind {value}")
        return value
    if re.fullmatch(r"guns\.\d+\.shells", path):
        if not isinstance(value, list) or not 1 <= len(value) <= MOST_SHELLS:
            raise WorkbenchError(f"A gun takes 1 to {MOST_SHELLS} shells")
        return [checked_shell(f"{path}.{i}", s) for i, s in enumerate(value)]
    if re.fullmatch(r"mounts\.\d+\.kind", path):
        if value not in GUN_KINDS:
            raise WorkbenchError(f"There is no gun of type {value}")
        return value
    if re.fullmatch(r"mounts\.\d+\.caliber", path):
        value = plain_number(value, "Calibre")
        if not 5 <= value <= 500:
            raise WorkbenchError("The calibre has to be between 5 and 500 mm")
        return value
    if not NUMBERS.fullmatch(path):
        raise WorkbenchError(f"{path} cannot be changed here")
    value = plain_number(value, path)
    if WHOLE.fullmatch(path) and not isinstance(value, int):
        raise WorkbenchError(f"{path} has to be a whole number")
    if value < 0 or (value == 0 and not ZERO.fullmatch(path)) or value > 100000:
        raise WorkbenchError(f"{path} cannot be {value}")
    if path == "moving_spread" and not 1 <= value <= 6:
        raise WorkbenchError("The spread at top speed has to be from 1 to 6 times")
    return value


def checked_shell(path: str, shell: Any) -> dict:
    names = ("kind", "damage", "module_damage", "velocity", "mass", "radius")
    if not isinstance(shell, dict) or set(shell) != {*names, "pen"} or not isinstance(shell["pen"], list) or len(shell["pen"]) != 2:
        raise WorkbenchError("This shell is not complete")
    mass = plain_number(shell["mass"], "Mass")
    if not 0 < mass < 10000:
        raise WorkbenchError(f"A shell cannot weigh {mass} kg")
    out = {name: mass if name == "mass" else checked_value(f"{path}.{name}", shell[name]) for name in names}
    return {"kind": out.pop("kind"), "pen": [checked_value(f"{path}.pen.{i}", p) for i, p in enumerate(shell["pen"])], **out}


def note(mine: dict, key: str, was: Any, now: Any) -> None:
    """Remembers a change beside what the rules say; back to that, it is none."""
    load = LOAD.fullmatch(key)
    if load and load[2] is None:
        # The whole list stands for the changes to its single shells.
        was = deepcopy(was)
        for path in [p for p in mine if p.startswith(key + ".")]:
            edits.put({"s": was}, "s" + path[len(key):], mine.pop(path)[0])
    elif load and load[1] in mine:
        first, shells = mine[load[1]]
        edits.put({"s": shells}, f"s.{load[2]}.{load[3]}", now)
        if first == shells:
            del mine[load[1]]
        return
    first = mine[key][0] if key in mine else was
    if first == now:
        mine.pop(key, None)
    else:
        mine[key] = [first, now]


def usual_gun(stats: dict, mine: dict, i: int) -> dict:
    """A gun's stats without the changes made by hand."""
    gun = {"guns": {str(i): deepcopy(stats["guns"][i])}}
    # Whole lists of shells first, then what changed in single ones.
    for path in sorted((p for p in mine if p.startswith(f"guns.{i}.")), key=len):
        edits.put(gun, path, deepcopy(mine[path][0]))
    return gun["guns"][str(i)]


def other_gun(id_: str, guns: Any, kind: Any) -> dict:
    """All that has to change to give guns of a tank another type: {path: value}."""
    checked_tank_id(id_)
    shape, stats = read_json(TANK_DIR / f"{id_}.json"), read_json(TANK_DIR / f"{id_}.stats.json")
    checked_value("mounts.0.kind", kind)
    if not isinstance(guns, list) or not guns or any(type(i) is not int or not 0 <= i < len(shape["guns"]) for i in guns):
        raise WorkbenchError("There is no such gun")
    balance = rules()

    mine = edits.load(edits_file()).get(id_, {})
    old = mine.get(f"mounts.{guns[0]}.kind")
    first = {i: mine.get(f"mounts.{i}.caliber", [shape["guns"][i]["caliber"]])[0] for i in guns}
    if old and old[0] == kind:
        new = {i: mine[f"mounts.{i}.kind"][2] for i in guns}
        calibres = first
    else:
        calibre = {"lmg": 7.92, "mmg": 7.92, "hmg": 15}.get(kind) or max(20, first[guns[0]])
        new = balance.retyped(shape, stats, guns, kind, calibre)
        calibres = {i: calibre for i in guns}
    out = {}
    for i in guns:
        out |= {f"mounts.{i}.kind": kind, f"mounts.{i}.caliber": calibres[i]}
        out |= {f"guns.{i}.{key}": value for key, value in new[i].items()}
    return out


def rules() -> Any:
    """balance.py, read again when it or its numbers have changed."""
    import importlib

    import balance

    files = (Path(balance.__file__), TOOLS_DIR / "balance_tables.json")
    stamp = tuple(f.stat().st_mtime_ns for f in files if f.exists())
    if getattr(balance, "stamp", stamp) != stamp:
        balance = importlib.reload(balance)
    balance.stamp = stamp
    return balance


def differences(was: dict, now: dict) -> dict:
    """The paths of all numbers and shells that differ: {path: (was, now)}."""
    out = {}

    def walk(a: Any, b: Any, path: str) -> None:
        if a == b:
            return
        if re.fullmatch(r"guns\.\d+\.shells", path):
            like = len(a) == len(b) and all((s["kind"], s["mass"]) == (t["kind"], t["mass"]) for s, t in zip(a, b))
            if not like:
                out[path] = (deepcopy(a), deepcopy(b))
                return
        if isinstance(a, dict):
            for key in a:
                if key in b:
                    walk(a[key], b[key], f"{path}.{key}" if path else key)
        elif isinstance(a, list):
            for i, (x, y) in enumerate(zip(a, b)):
                walk(x, y, f"{path}.{i}")
        elif NUMBERS.fullmatch(path):
            out[path] = (a, b)

    walk(was, now, "")
    return out


def note_all(mine: dict, shape: dict, stats: dict) -> None:
    """Writes down anew all that differs from the rules."""
    balance = rules()

    taken = balance.share_taken(shape["tier"], balance.looks(shape))
    usual = balance.ruled(shape, stats["class"], taken)
    for path in [p for p in mine if NUMBERS.fullmatch(p) or p.startswith("guns.")]:
        del mine[path]
    mine.update({path: list(pair) for path, pair in differences(usual, stats).items()})


def auto_balance(id_: str, changes: Any, keep: Any, ignore: Any) -> dict:
    """Stats by the balance rules around those to keep or to ignore. Saves nothing.

    `changes` are those on the page that are not saved yet."""
    balance = rules()

    checked_tank_id(id_)
    if any(not isinstance(x, list) or any(k not in balance.HELD for k in x) for x in (keep, ignore)):
        raise WorkbenchError("There is no such stat")
    if not isinstance(changes, dict):
        raise WorkbenchError("The changes have to be an object")
    shape, stats = read_json(TANK_DIR / f"{id_}.json"), read_json(TANK_DIR / f"{id_}.stats.json")
    moves = {}
    for path, value in changes.items():
        try:
            if part := re.fullmatch(r"(armor|layer)\.(\d+)\.(\d+)", path):
                g, i = int(part[2]), int(part[3])
                if part[1] == "layer":
                    moves[g, i] = value
                else:
                    shape["armor"][g]["tris"][i][3] = plain_number(value, "Armour")
                continue
            value = checked_value(path, value)
            if path == "tier":
                shape["tier"] = stats["tier"] = value
            elif path.startswith("mounts."):
                edits.put(shape, "guns" + path[6:], value)
            elif path != "name":
                edits.put(stats, path, value)
        except (KeyError, IndexError, TypeError) as exc:
            raise WorkbenchError(f"{id_} has no {path}: reload the page", 409) from exc
    if moves:
        edits.move(shape, moves)
    validate_tank(id_, shape, stats)
    try:
        new, worth, goal = balance.rebalance(shape, stats, keep, ignore)
    except (ValueError, ZeroDivisionError, KeyError) as exc:
        raise WorkbenchError(f"The rules cannot balance this tank: {exc}") from exc
    return {"changes": {path: now for path, (_, now) in differences(stats, new).items()}, "worth": round(worth, 1), "goal": round(goal, 1)}


def modern_edits() -> dict:
    book = edits.load(edits_file())
    if any(p.startswith("armor/") and p.count("/") == 2 for e in book.values() for p in e):
        for id_ in book:
            edits.modernise(book, id_, read_json(TANK_DIR / f"{id_}.json"))
        atomic_write(edits_file(), edits.text(book))
    return book


def save_changes(changes: Any) -> dict:
    """Writes changed values of any number of tanks at once: {id: {path: value}}.

    Paths are those of the stats, "name", or "armor.<group>.<triangle>".
    """
    if not isinstance(changes, dict) or not changes:
        raise WorkbenchError("There is nothing to save")
    book = modern_edits()
    writes: list[tuple[Path, str]] = []
    odd = before_odd = set(specials())
    for id_, wanted in changes.items():
        checked_tank_id(id_)
        if "special" in wanted:
            wanted = dict(wanted)
            on = wanted.pop("special")
            if not isinstance(on, bool):
                raise WorkbenchError("A tank is either special or not")
            odd = odd | {id_} if on else odd - {id_}
        shape_path, stats_path = TANK_DIR / f"{id_}.json", TANK_DIR / f"{id_}.stats.json"
        shape, stats = read_json(shape_path), read_json(stats_path)
        before = deepcopy(shape), deepcopy(stats)
        if any(p.startswith(("armor.", "layer.")) for p in wanted) and SEEN.get(id_, shape_path.read_bytes()) != shape_path.read_bytes():
            raise WorkbenchError(f"The plates of {shape['name']} have changed on disk. Reload the page and make your armour changes again.", 409)
        mine = book.setdefault(id_, {})
        # What guns were like before they first got another type.
        usual = {}
        for path in wanted:
            if (part := re.fullmatch(r"mounts\.(\d+)\.kind", path)) and int(part[1]) < len(stats["guns"]):
                usual[int(part[1])] = mine[path][2] if path in mine else usual_gun(stats, mine, int(part[1]))
        moves = {}
        for path, value in wanted.items():
            if part := re.fullmatch(r"(armor|layer)\.(\d+)\.(\d+)", path):
                layer = part[1] == "layer"
                if layer and value not in LAYERS:
                    raise WorkbenchError("Armour is either base or spaced")
                value = value if layer else plain_number(value, "Armour")
                if not layer and not 0 < value <= 2000:
                    raise WorkbenchError("Armour has to be between 0 and 2000 mm")
                try:
                    group = shape["armor"][int(part[2])]
                    tri = group["tris"][int(part[3])]
                except IndexError as exc:
                    raise WorkbenchError("This plate is not there any more: reload the page", 409) from exc
                key = f"{part[1]}/{group['node']}"
                note(mine.setdefault(key, {}), edits.plate_key(group, tri), group["layer"] if layer else tri[3], value)
                if not mine[key]:
                    del mine[key]
                if layer:
                    moves[int(part[2]), int(part[3])] = value
                else:
                    tri[3] = value
                continue
            if path == "tier":
                value = checked_value(path, value)
                note(mine, path, shape["tier"], value)
                shape["tier"] = stats["tier"] = value
                continue
            mount = path.startswith("mounts.")
            value, holder = checked_value(path, value), shape if mount or path == "name" else stats
            place = "guns" + path[6:] if mount else path
            try:
                note(mine, path, edits.get(holder, place), value)
                edits.put(holder, place, value)
            except (KeyError, IndexError, TypeError) as exc:
                raise WorkbenchError(f"{id_} has no {path}: reload the page", 409) from exc
        if moves:
            edits.move(shape, moves)
            if not any(g["node"] == "hull" and g["layer"] == "main" for g in shape["armor"]):
                raise WorkbenchError("The hull needs base armour, or nothing could hurt the tank")
        for i, gun in usual.items():
            if f"mounts.{i}.kind" in mine:
                mine[f"mounts.{i}.kind"].append(gun)
                continue
            # Its old type again: only what differs from the old stats is a change.
            for path in [p for p in mine if p.startswith(f"guns.{i}.")]:
                del mine[path]
            for key, value in gun.items():
                if stats["guns"][i][key] != value:
                    mine[f"guns.{i}.{key}"] = [value, deepcopy(stats["guns"][i][key])]
        if stats["tier"] != before[1]["tier"]:
            # The rules say something else about it now.
            note_all(mine, shape, stats)
        validate_tank(id_, shape, stats)
        if shape != before[0]:
            writes.append((shape_path, json_text(shape, shape=True)))
        if stats != before[1]:
            writes.append((stats_path, json_text(stats)))
    if writes:
        writes.append((edits_file(), edits.text(book)))
    if odd != before_odd:
        writes.append((special_file(), json.dumps(sorted(odd), indent=1) + "\n"))
    if not writes:
        return {"tanks": []}
    old = [(path, path.read_bytes() if path.exists() else None) for path, _ in writes]
    try:
        for path, content in writes:
            atomic_write(path, content)
    except Exception:
        put_back(old)
        raise
    UNDO.append(old)
    for id_ in changes:
        SEEN[id_] = (TANK_DIR / f"{id_}.json").read_bytes()
    return {"tanks": [brief(id_) for id_ in changes]}


def put_back(old: list[tuple[Path, bytes | None]]) -> None:
    for path, content in old:
        if content is None:
            path.unlink(missing_ok=True)
        else:
            atomic_write_bytes(path, content, backup=False)


def undo_save() -> dict:
    """Takes back the last save since the workbench was started."""
    if not UNDO:
        raise WorkbenchError("There is no save to take back")
    old = UNDO.pop()
    put_back(old)
    return {"files": len(old)}


def special_file() -> Path:
    return TANK_DIR / "special.json"


def specials() -> list[str]:
    """Tanks that play only where the match rules allow them; class and stats are their own."""
    return read_json(special_file()) if special_file().exists() else []


def tree_file() -> Path:
    return TANK_DIR / "tree.json"


def tree() -> dict:
    """The tech tree: lines of tanks from left to right, each of a nation, and which tank leads to which."""
    return read_json(tree_file()) if tree_file().exists() else {"lines": [], "links": []}


def save_tree(data: Any) -> dict:
    """Checks the tree and writes it. Two of a tier in one line, or tanks in none, stand apart."""
    if not isinstance(data, dict) or not isinstance(data.get("lines"), list) or not isinstance(data.get("links"), list):
        raise WorkbenchError("The tree needs lines and links")
    known, seen, lines, links = set(tank_ids()), set(), [], []
    for line in data["lines"]:
        tanks = line.get("tanks") if isinstance(line, dict) else None
        if not isinstance(tanks, list):
            raise WorkbenchError("Every line needs its tanks")
        nation = line.get("nation", "")
        if not isinstance(nation, str) or len(nation) > 40:
            raise WorkbenchError("A nation needs a name of up to 40 letters")
        for id_ in tanks:
            if not isinstance(id_, str) or id_ not in known:
                raise WorkbenchError(f"There is no tank {id_}")
            if id_ in seen:
                raise WorkbenchError(f"{id_} stands in the tree twice")
            seen.add(id_)
        lines.append({"nation": nation.strip() or "Other nations", "tanks": tanks})
    for link in data["links"]:
        if not isinstance(link, list) or len(link) != 2 or any(not isinstance(i, str) for i in link):
            raise WorkbenchError("A link needs two tanks")
        if link[0] != link[1] and set(link) <= seen and link not in links:
            links.append(link)
    row = lambda items: ",\n".join("  " + json.dumps(i, ensure_ascii=False) for i in items)  # noqa: E731
    text = '{\n "lines": [\n' + row(lines) + '\n ],\n "links": [\n' + row(links) + "\n ]\n}\n"
    old = [(tree_file(), tree_file().read_bytes() if tree_file().exists() else None)]
    atomic_write(tree_file(), text)
    UNDO.append(old)
    return tree()


LOG_LOCK = threading.Lock()
LOG_FULL = 30_000_000  # Bytes; then a new file is begun, and the old one stays.


def log_file() -> Path:
    return RECORD_DIR / "workbench.log"


def log(what: str, about: str, data: Any = None, words: Any = None) -> None:
    """Notes a change, saved or not, with all that is needed to bring it back: a line of JSON each."""
    now = datetime.now().astimezone()
    line = {"at": now.isoformat(timespec="seconds"), "what": what, "about": about, "words": words or [], "data": data}
    with LOG_LOCK:
        path = log_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > LOG_FULL:
            path.rename(path.with_name(f"workbench-{now:%Y%m%d-%H%M%S}.log"))
        with path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")


def logged(count: int = 200) -> list[dict]:
    """The newest lines of the log, the last one first."""
    if not log_file().exists():
        return []
    with LOG_LOCK, log_file().open("rb") as file:
        file.seek(max(0, file.seek(0, 2) - 6_000_000))
        lines = file.read().split(b"\n")
    out = []
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue  # The end, or one cut in two.
        if isinstance(entry, dict):
            out.append(entry)
        if len(out) == count:
            break
    return out


def brief(id_: str) -> dict:
    """All of a tank but its plates."""
    shape, stats = read_json(TANK_DIR / f"{id_}.json"), read_json(TANK_DIR / f"{id_}.stats.json")
    validate_tank(id_, shape, stats)
    guns = [{k: g.get(k) for k in ("kind", "caliber", "turret")} for g in shape["guns"]]
    mine = modern_edits().get(id_, {})
    return {"id": id_, "name": shape["name"], "tier": shape["tier"], "mass": shape["mass"], "guns": guns, "stats": stats, "edits": mine, "special": id_ in specials()}


def everything() -> list[dict]:
    return sorted((brief(id_) for id_ in tank_ids()), key=lambda t: (t["tier"], t["name"]))


def history(id_: str) -> list[dict]:
    """How a tank did in battle, by the state its stats were in, newest first."""
    checked_tank_id(id_)
    import records as record_tool

    battles = list(record_tool.lines(records_paths(True)))
    last: dict[str, float] = {}
    for battle in battles:
        for tank in battle["tanks"]:
            if tank["id"] == id_:
                last[tank["version"]] = max(battle["when"], last.get(tank["version"], 0))
    args = SimpleNamespace(source=None, tier=None, all_versions=True, players=False, bots=False)
    runs = record_tool.gather(battles, args)[0].get(id_, [])
    out = []
    for version in sorted(last, key=last.get, reverse=True):
        for driver in ("bot", "player"):
            part = [r for r in runs if r["version"] == version and (r["driver"] == "bot") == (driver == "bot")]
            if part:
                out.append({"version": version, "when": last[version], "driver": driver, **record_tool.row(id_, part)})
    return clean_json(out)


def arena_lines() -> int:
    path = RECORD_DIR / "arena.jsonl"
    if not path.exists():
        return 0
    with path.open("rb") as file:
        return sum(1 for _ in file)


def armor_summary(shape: dict) -> list[dict]:
    result = []
    for index, group in enumerate(shape.get("armor", [])):
        thickness = []
        for tri in group.get("tris", []):
            try:
                thickness.append(float(tri[3]))
            except (IndexError, TypeError, ValueError):
                pass
        result.append({
            "index": index,
            "node": group.get("node", "?"),
            "layer": group.get("layer", "?"),
            "points": len(group.get("points", [])),
            "triangles": len(group.get("tris", [])),
            "min": min(thickness) if thickness else None,
            "max": max(thickness) if thickness else None,
            "mean": sum(thickness) / len(thickness) if thickness else None,
        })
    return result


def tank_summary(id_: str) -> dict:
    try:
        shape = read_json(TANK_DIR / f"{id_}.json")
        stats = read_json(TANK_DIR / f"{id_}.stats.json")
        validate_tank(id_, shape, stats)
        return {
            "id": id_, "name": shape.get("name", id_), "tier": shape.get("tier"),
            "class": stats.get("class"), "hp": stats.get("hp"), "mass": shape.get("mass"),
            "guns": len(shape.get("guns", [])), "armor_groups": len(shape.get("armor", [])),
            "model": (TANK_DIR / f"{id_}.glb").exists(), "error": None,
        }
    except WorkbenchError as exc:
        return {"id": id_, "name": id_, "tier": None, "class": None, "error": str(exc)}


def roster() -> list[dict]:
    return [tank_summary(id_) for id_ in tank_ids()]


# The plates a page has seen go by number: a file that changed since has other numbers.
SEEN: dict[str, bytes] = {}


def get_tank(id_: str) -> dict:
    checked_tank_id(id_)
    SEEN[id_] = (TANK_DIR / f"{id_}.json").read_bytes()
    checked_tank_id(id_)
    shape = read_json(TANK_DIR / f"{id_}.json")
    stats = read_json(TANK_DIR / f"{id_}.stats.json")
    validate_tank(id_, shape, stats)
    return {
        "id": id_, "shape": shape, "stats": stats, "armor": armor_summary(shape),
        "files": {
            "shape": f"assets/tanks/{id_}.json",
            "stats": f"assets/tanks/{id_}.stats.json",
            "model": f"assets/tanks/{id_}.glb",
            "model_exists": (TANK_DIR / f"{id_}.glb").exists(),
        },
    }


def compact_json(data: Any, level: int = 0, indent: int = 2) -> str:
    """JSON with scalar arrays inline, matching the project's data files."""
    if isinstance(data, dict):
        if not data:
            return "{}"
        pad, child = " " * (indent * level), " " * (indent * (level + 1))
        entries = [f"{child}{json.dumps(key, ensure_ascii=False)}: {compact_json(value, level + 1, indent)}" for key, value in data.items()]
        return "{\n" + ",\n".join(entries) + "\n" + pad + "}"
    if isinstance(data, list):
        if not data:
            return "[]"
        if all(not isinstance(item, (dict, list)) for item in data):
            return json.dumps(data, ensure_ascii=False, allow_nan=False)
        pad, child = " " * (indent * level), " " * (indent * (level + 1))
        entries = [child + compact_json(item, level + 1, indent) for item in data]
        return "[\n" + ",\n".join(entries) + "\n" + pad + "]"
    return json.dumps(data, ensure_ascii=False, allow_nan=False)


def map_json(data: dict) -> str:
    """Keep map objects compact while retaining the generator's head layout."""
    if not isinstance(data, dict) or not isinstance(data.get("objects"), list):
        return json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    head = {key: value for key, value in data.items() if key != "objects"}
    text = json.dumps(head, ensure_ascii=False, indent=1, allow_nan=False)[:-2]
    objects = ",\n".join("  " + json.dumps(item, ensure_ascii=False) for item in data["objects"])
    return text + ',\n "objects": [\n' + objects + "\n ]\n}\n"


def json_text(data: Any, *, shape: bool = False, style: str | None = None) -> str:
    if shape:
        return edits.shape_text(data)
    if style == "map":
        return map_json(data)
    if style == "about":
        return compact_json(data, indent=1)
    if style == "balance":
        return compact_json(data, indent=2) + "\n"
    return json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False) + "\n"


def atomic_write_bytes(path: Path, content: bytes, *, backup: bool = True) -> None:
    """Write bytes beside the destination, then replace it in one operation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if backup and path.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        folder = RECORD_DIR / "workbench-backups" / f"{stamp}-{uuid.uuid4().hex[:8]}"
        destination = folder / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("wb") as file:
            file.write(content)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def atomic_write(path: Path, text: str, *, backup: bool = True) -> None:
    """Write text using the same atomic replacement as binary assets."""
    atomic_write_bytes(path, text.encode("utf-8"), backup=backup)


def map_spatial(data: Any) -> Any:
    """Map geometry is read-only; metadata can still be edited normally."""
    if not isinstance(data, dict):
        return data
    return {key: data.get(key) for key in ("size", "cell", "water", "sun", "teams", "objects", "routes")}


def scale_tank(id_: str, factor: Any) -> dict:
    """Makes a tank larger or smaller, its plates and its model alike. The stats stay."""
    checked_tank_id(id_)
    try:
        factor = scale.check_factor(factor)
    except ValueError as exc:
        raise WorkbenchError(str(exc)) from exc
    shape_path, glb_path = TANK_DIR / f"{id_}.json", TANK_DIR / f"{id_}.glb"
    shape = scale.scale_tank_shape(read_json(shape_path), factor)
    validate_tank(id_, shape, read_json(TANK_DIR / f"{id_}.stats.json"))
    if not glb_path.is_file():
        raise WorkbenchError(f"The model of {id_} is missing", 404)
    old = [(p, p.read_bytes()) for p in (shape_path, glb_path)]
    try:
        glb = scale.scale_glb_bytes(old[1][1], factor)
    except (ValueError, KeyError, IndexError, struct.error) as exc:
        raise WorkbenchError(f"Cannot scale the model: {exc}") from exc
    try:
        atomic_write(shape_path, json_text(shape, shape=True))
        atomic_write_bytes(glb_path, glb)
    except Exception:
        put_back(old)
        raise
    UNDO.append(old)
    return brief(id_)


def map_summary(id_: str) -> dict:
    try:
        checked_map_id(id_)
        data = read_json(MAP_DIR / f"{id_}.json")
        validate_map(id_, data)
        return {
            "id": id_, "name": data.get("name", id_), "about": data.get("about", ""),
            "size": data.get("size"), "cell": data.get("cell"),
            "across": round((data.get("size", 0) - 1) * data.get("cell", 0)),
            "teams": len(data.get("teams", [])), "objects": len(data.get("objects", [])),
            "routes": [r.get("name", "?") for r in data.get("routes", []) if isinstance(r, dict)],
            "error": None,
        }
    except WorkbenchError as exc:
        return {"id": id_, "name": id_, "error": str(exc)}


def maps() -> list[dict]:
    return [map_summary(id_) for id_ in map_ids()]


def get_map(id_: str) -> dict:
    checked_map_id(id_)
    data = read_json(MAP_DIR / f"{id_}.json")
    validate_map(id_, data)
    return {"id": id_, "map": data, "file": f"assets/maps/{id_}.json"}


def validate_map(id_: str, data: Any) -> None:
    if not isinstance(data, dict) or data.get("id") != id_:
        raise WorkbenchError("Map id does not match its filename")
    finite_numbers(data, "map")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        raise WorkbenchError("Map name cannot be empty")
    if isinstance(data.get("size"), bool) or not isinstance(data.get("size"), int) or data["size"] < 2:
        raise WorkbenchError("Map size must be a whole number of at least 2")
    if not isinstance(data.get("cell"), (int, float)) or data["cell"] <= 0:
        raise WorkbenchError("Map cell size must be positive")
    for key in ("teams", "objects", "routes"):
        if not isinstance(data.get(key), list):
            raise WorkbenchError(f"Map {key} must be a list")
    if not isinstance(data.get("ground"), dict):
        raise WorkbenchError("Map ground information is missing")


def save_map(id_: str, data: Any, *, spatial: bool = False) -> dict:
    checked_map_id(id_)
    if spatial:
        raise WorkbenchError("Map geometry is read-only", 409)
    validate_map(id_, data)
    path = MAP_DIR / f"{id_}.json"
    if map_spatial(read_json(path)) != map_spatial(data):
        raise WorkbenchError("Map geometry is read-only", 409)
    atomic_write(path, json_text(data, style="map"))
    return get_map(id_)


def get_document(name: str) -> dict:
    if name not in DOCUMENTS:
        raise WorkbenchError(f"Unknown data document: {name}", 404)
    return {"name": name, "data": read_json(DOCUMENTS[name]), "file": str(DOCUMENTS[name].relative_to(ROOT))}


def save_document(name: str, data: Any) -> dict:
    if name not in DOCUMENTS:
        raise WorkbenchError(f"Unknown data document: {name}", 404)
    if not isinstance(data, dict):
        raise WorkbenchError("This data document must contain a JSON object")
    finite_numbers(data, name)
    if name == "balance_tables" and (not isinstance(data.get("tiers"), dict) or not isinstance(data.get("classes"), dict)):
        raise WorkbenchError("Balance tables need tiers and classes objects")
    atomic_write(DOCUMENTS[name], json_text(data, style="about" if name == "about" else "balance"))
    return get_document(name)


def records_paths(include_archive: bool = False) -> list[Path]:
    paths = [RECORD_DIR] if RECORD_DIR.is_dir() else []
    archive = RECORD_DIR / "archive"
    if include_archive and archive.is_dir():
        paths.extend(sorted(p for p in archive.iterdir() if p.is_dir()))
    return paths


def archive_records() -> dict:
    """Puts the results of all battles so far away, for a fresh start."""
    files = sorted(p for p in RECORD_DIR.glob("*.jsonl") if p.stat().st_size)
    if not files:
        raise WorkbenchError("There are no new battles to put away")
    battles = 0
    for path in files:
        with path.open("rb") as file:
            battles += sum(1 for _ in file)
    folder = RECORD_DIR / "archive" / datetime.now().strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    moved: list[tuple[Path, Path]] = []
    try:
        for path in files:
            path.rename(folder / path.name)
            moved.append((path, folder / path.name))
    except OSError as exc:
        for path, there in moved:
            there.rename(path)
        folder.rmdir()
        raise WorkbenchError("A battle is being written just now. Try again in a moment.", 409) from exc
    return {"battles": battles, "folder": folder.name}


def record_files(paths: list[Path]) -> list[Path]:
    files = []
    for path in paths:
        files.extend(sorted(path.glob("*.jsonl")) if path.is_dir() else [path])
    return files


def clean_json(value: Any) -> Any:
    """JSON has no infinity/NaN; the CLI uses infinity for an unknown error bar."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: clean_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean_json(v) for v in value]
    return value


def analyze_records(*, source: str | None = None, tier: int | None = None,
                    driver: str = "all", all_versions: bool = False,
                    include_archive: bool = False) -> dict:
    if source not in (None, "game", "server", "arena"):
        raise WorkbenchError("Unknown record source")
    if driver not in ("all", "player", "bot", "both"):
        raise WorkbenchError("Unknown driver filter")
    if tier is not None and not 1 <= tier <= 10:
        raise WorkbenchError("Record tier must be from 1 to 10")
    import records as record_tool

    paths = records_paths(include_archive)
    battles = list(record_tool.lines(paths))
    args = SimpleNamespace(
        source=source, tier=tier, all_versions=all_versions,
        players=driver == "player", bots=driver == "bot",
    )
    found, used = record_tool.gather(battles, args)
    if driver == "both":
        found = {id_: [run for run in runs if run.get("driver") == "both"] for id_, runs in found.items()}
        found = {id_: runs for id_, runs in found.items() if runs}
    names = {}
    for id_ in found:
        try:
            names[id_] = read_json(TANK_DIR / f"{id_}.json").get("name", id_)
        except WorkbenchError:
            names[id_] = id_
    rows = [{"id": id_, **clean_json(record_tool.row(names[id_], runs))} for id_, runs in found.items()]
    rows.sort(key=lambda row: (row["tier"], -(row["impact"] or 0), row["tank"]))
    files = []
    for path in record_files(paths):
        try:
            files.append({"path": path.relative_to(ROOT).as_posix(), "lines": sum(1 for _ in path.open(encoding="utf-8")), "bytes": path.stat().st_size})
        except OSError:
            pass
    return {"rows": rows, "battles": used, "files": files, "include_archive": include_archive}


def records_csv(**filters: Any) -> str:
    result = analyze_records(**filters)
    rows = result["rows"]
    if not rows:
        return "tank,tier,battles\n"
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def record_raw(name: str) -> str:
    if not name.endswith(".jsonl") or ".." in Path(name).parts:
        raise WorkbenchError("Invalid record filename")
    path = (ROOT / Path(name)).resolve()
    try:
        path.relative_to(RECORD_DIR.resolve())
    except ValueError as exc:
        raise WorkbenchError("Record path is outside records/") from exc
    if not path.is_file():
        raise WorkbenchError("Record file not found", 404)
    return path.read_text(encoding="utf-8")


STAT_FIELDS = {"hp", "speed", "reverse", "power", "hull_turn", "turret_turn", "view_range"}


def selected_tank_ids(filter_: dict) -> list[str]:
    if not isinstance(filter_, dict):
        raise WorkbenchError("Bulk filter must be an object")
    query = str(filter_.get("query", "")).strip().lower()
    tier = filter_.get("tier")
    if tier not in (None, "", 0, "0"):
        try:
            tier = int(tier)
        except (TypeError, ValueError) as exc:
            raise WorkbenchError("Bulk tier filter must be a whole number") from exc
    class_ = filter_.get("class")
    selected = []
    for item in roster():
        if item.get("error"):
            continue
        if query and query not in item["id"].lower() and query not in item["name"].lower():
            continue
        if tier not in (None, "", 0, "0") and item.get("tier") != tier:
            continue
        if class_ not in (None, "", "all") and item.get("class") != class_:
            continue
        selected.append(item["id"])
    return selected


def validate_project() -> dict:
    issues = []
    ids = tank_ids()
    if ids != sorted(ids):
        issues.append("assets/tanks/index.json is not sorted")
    for id_ in ids:
        try:
            get_tank(id_)
        except WorkbenchError as exc:
            issues.append(f"{id_}: {exc}")
    map_index = map_ids()
    if map_index != sorted(map_index):
        issues.append("assets/maps/index.json is not sorted")
    for id_ in map_index:
        try:
            get_map(id_)
        except WorkbenchError as exc:
            issues.append(f"map {id_}: {exc}")
    for name in DOCUMENTS:
        try:
            get_document(name)
        except WorkbenchError as exc:
            issues.append(f"{name}: {exc}")
    return {"tanks": len(ids), "maps": len(map_index), "issues": issues, "ok": not issues}
