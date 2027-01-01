#!/usr/bin/env python3
"""Gives every tank its stats by the rules of docs/tank-guidelines.md.

    python tools/balance.py            write assets/tanks/<id>.stats.json, print the roster
    python tools/balance.py --doc      also refresh the tables in docs/tank-guidelines.md
    python tools/balance.py --check    write nothing
    python tools/balance.py --tanks D  read and write D instead of assets/tanks

Reads the exports (<id>.json, see docs/design/formats.md) and
tools/balance_tables.json, which holds every number the document shows.
Exit code 1 if a tank is missing from CLASSES or a balance check fails.
"""
import json
import math
import os
import re
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edits  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
T = json.loads((ROOT / "tools/balance_tables.json").read_text("utf-8"))
DOC = ROOT / "docs/tank-guidelines.md"
PHYS, FIT, DUEL, COMBAT, BUDGET = T["physics"], T["fit"], T["duel"], T["combat"], T["budget"]

# Points that every tank gets on top of the budget of its class. They buy as much
# health as rate of fire, and the limits of both move along.
RAISE = BUDGET["raise"]
LIFT = math.exp(RAISE / 200)

# Shells on top of the usual ones, at the end of a main gun's list. They cost no points.
# A gun takes three shells at most: these tanks had a place left.
APHE = ("t3-praga-tt-vz-32-ii", "t4-tatra-tt-vz-35", "t4-verdeja-75-40", "t8-cihla", "t9-hetman", "t10-is-130", "t10-x103d")
HESH = ("t5-cati-90", "t7-barbaros", "t8-tr-60", "t9-mizrak", "t10-tnh-ta-skarab")

# The class of every tank. The rules are in the document, borderline tanks too.
CLASSES = {
    "t2-35m-istvan": "medium",
    "t2-praga-mt-vz-30": "medium",
    "t3-37m-hunyadi": "medium",
    "t3-praga-tt-vz-32-ii": "heavy",
    "t3-shptk-vz-34": "td",
    "t4-bm-38-p": "heavy",
    "t5-shptk-vz-38": "td",
    "t5-t-9": "medium",
    "t6-t-11": "medium",
    "t8-lt-62b-vydra": "light",
    "t10-shkh-vz-64": "spg",
    "t10-t-55a": "medium",
    "t3-lt-vz-28": "heavy",
    "t4-tatra-tt-vz-35": "heavy",
    "t6-tt-vz-41-2": "heavy",
    "t8-bvp-64": "light",
    "t9-bvp-78": "light",
    "t1-ah-iv-r1": "light",
    "t1-tancik-vz-33": "td",
    "t2-khtz-16": "td",
    "t2-ltl": "light",
    "t2-skoda-mu-6-iii": "light",
    "t2-tnh": "light",
    "t3-gazi": "heavy",
    "t3-m5-stuart": "light",
    "t3-pz-39-mod-1941": "light",
    "t3-pzkpfw-38t-ausf-g": "medium",
    "t3-skoda-s-iii": "medium",
    "t2-t-12": "medium",
    "t4-bergepanzer-38t": "spg",
    "t5-char-g1": "heavy",
    "t3-gmc-m67": "td",
    "t4-katzchen-76": "td",
    "t4-pm-1": "medium",
    "t4-praga-v-8-h": "medium",
    "t4-ptbk": "td",
    "t5-105-mm-shh-14-3-540-lp": "spg",
    "t6-jagdpanzer-38t": "td",
    "t4-katzchen-38t-3-7cm": "light",
    "t5-ptbk-2x": "td",
    "t5-tnh-57-900": "light",
    "t7-76-2-mm-shh-6-3-900-lp": "td",
    "t6-katzchen-t40": "light",
    "t6-m5-stuart-90": "light",
    "t6-pz-hb-155": "spg",
    "t5-skoda-t-17": "medium",
    "t6-smk": "heavy",
    "t6-x1a2": "light",
    "t8-100-mm-shptk-16-900-tvp": "td",
    "t7-50-mm-shplk-2-12-1020-lp": "light",
    "t7-holub-2x75": "medium",
    "t7-katzchen-38t": "td",
    "t7-pz-47": "light",
    "t6-skoda-t-25": "medium",
    "t7-skoda-t-40": "medium",
    "t8-152-mm-shkh-435-675-tvp": "spg",
    "t8-akinci": "light",
    "t7-barbaros": "heavy",
    "t8-praga-tj-88": "medium",
    "t8-sipahi": "medium",
    "t8-skoda-t-27": "medium",
    "t10-hancer": "light",
    "t9-mizrak": "td",
    "t9-skoda-t-28": "medium",
    "t9-tnh-ta": "medium",
    "t9-tr-23": "light",
    "t9-tr-38": "medium",
    "t8-tr-60": "heavy",
    "t10-fatih": "heavy",
    "t10-is-130": "heavy",
    "t10-praga-tj-100": "medium",
    "t10-praga-tj-120": "medium",
    "t10-skoda-t-28-86": "medium",
    "t10-skoda-t-60": "medium",
    "t9-praga-sh-250": "spg",
    "t10-sturmkater-25-cm": "spg",
    "t9-vz-77-dana": "spg",
    "t9-tvp-vz-44-futura": "medium",
    "t9-vz-44-futura": "td",
    "t10-t105e1": "heavy",
    "t10-tnh-ta-skarab": "heavy",
    "t9-tvp-115": "heavy",
    "t10-yavuz": "heavy",
    "t2-kosmaj": "light",
    "t3-postolka": "light",
    "t5-krahujec": "light",
    "t7-jestrab": "medium",
    "t9-orel": "medium",
    "t7-triglav": "medium",
    "t8-cotswold": "medium",
    "t9-vercors": "medium",
    "t10-kebne": "medium",
    "t5-avala": "medium",
    "t7-durmitor": "medium",
    "t7-semovente-105-40": "td",
    "t8-t-52": "medium",
    "t8-cihla": "heavy",
    "t9-hetman": "heavy",
    "t10-x103d": "heavy",
    "t1-renault-ft": "medium",
    "t1-lt-vz-25": "medium",
    "t1-praga-mt-vz-27": "medium",
    "t1-4tp": "medium",
    "t1-tks": "td",
    "t2-lt-vz-24": "medium",
    "t2-7tp": "medium",
    "t2-vickers-mk-e": "medium",
    "t2-lt-vz-35": "medium",
    "t2-skoda-s-i-d": "td",
    "t3-lt-vz-38": "medium",
    "t3-lt-10": "medium",
    "t3-skoda-mt-vz-36": "medium",
    "t3-shh-vz-34": "spg",
    "t4-shh-vz-38": "spg",
    "t4-tatra-t-iii": "medium",
    "t5-pz-iv-d": "medium",
    "t5-st-vz-41": "medium",
    "t5-bt-42": "spg",
    "t6-pz-iv-h": "medium",
    "t6-shptk-vz-40": "td",
    "t6-25tp-ksus": "medium",
    "t6-skoda-s-iv-a": "medium",
    "t6-skoda-t-24": "medium",
    "t7-44m-tas": "heavy",
    "t2-verdeja-no-1": "light",
    "t3-verdeja-no-2": "medium",
    "t4-verdeja-75-40": "td",
    "t4-beskid": "heavy",
    "t5-badger": "td",
    "t6-giewont": "heavy",
    "t5-cati-90": "td",
    "t7-acec-cobra-90": "light",
}

# Exceptions to the rules. "shell": the kind loaded first; any other key
# replaces that stat after balancing. Keep it small and say why.
# "reload" and "damage" adjust the main guns after balancing; "autoloader" is
# the shots in a magazine and the seconds between them; "stronger" multiplies
# the damage of its shells before balancing, so that it loads longer for it.
OVERRIDES = {
    # The 82 mm guns are recoilless: their shell is a shaped charge.
    "t4-ptbk": {"shell": "heat"},
    "t5-ptbk-2x": {"shell": "heat"},
    # Below 370 the Bergepanzer destroys it at one blow. At 11 s it did twice the
    # damage of its tier once bots knew how to lay its gun (224 bot battles).
    "t4-katzchen-76": {"hp": 370, "reload": 17.0},
    # Skoda MU-6 III was the strongest tier-2 light; trim its shells.
    "t2-skoda-mu-6-iii": {"damage": {"ap": 50, "he": 65}},
    # From 624 bot battles: this medium did a third more than its tier.
    "t4-praga-v-8-h": {"hp": 450, "reload": 5.9, "damage": {"ap": 68, "apcr": 55}},
    # Howitzers did a quarter to three quarters of their tier's damage.
    # 12 s was far too strong in a player's hands: 3 kills with 9 shots.
    # Below 370 its shell destroys its like at one blow.
    "t4-bergepanzer-38t": {"hp": 370, "reload": 20.0},
    "t8-152-mm-shkh-435-675-tvp": {"reload": 11.2},
    # The glass cannon, on purpose: one hit can destroy its like, two hits destroy it.
    "t9-praga-sh-250": {"hp": 540, "reload": 24.3, "damage": {"he": 1500, "heat": 950}},
    "t10-sturmkater-25-cm": {"reload": 15.4},
    "t9-vz-44-futura": {"shell": "heat"},
    # A fast striker: it drives to a spot, puts three light, exact shells there and leaves.
    "t9-vz-77-dana": {"hp": 1220, "speed": 72, "reverse": 25, "power": 860, "hull_turn": 42, "turret_turn": 28, "autoloader": (3, 2.5), "reload": 18.2,
                      "damage": {"he": 430, "heat": 400}, "pen": {"heat": 230},
                      "gun": {"dispersion": 0.30, "aim_time": 2.2, "gun_turn": 22}, "splash": 3.2},
    # Two shells in 4 s, together a little less than its weakest rival's health.
    # Its HEAT is for the fronts of heavies.
    "t10-shkh-vz-64": {"autoloader": (2, 4.0), "reload": 19.4, "damage": {"heat": 650}, "pen": {"heat": 300}},
    # 1.39 times the damage of its tier in 400 bot battles.
    "t5-shptk-vz-38": {"reload": 8.8},
    # Autoloaders.
    "t5-tnh-57-900": {"autoloader": (3, 1.0)},
    # Did twice the damage of its tier after it came down from tier 6.
    "t5-skoda-t-17": {"autoloader": (6, 3.0), "reload": 58.0, "damage": {"ap": 115, "apcr": 92, "he": 150}},
    "t6-pz-hb-155": {"autoloader": (2, 4.0), "reload": 26.0},
    "t8-sipahi": {"autoloader": (2, 4.0), "stronger": 1.25},
    "t8-skoda-t-27": {"autoloader": (4, 1.5)},
    "t10-hancer": {"autoloader": (5, 1.3)},
    # The drum in its tail; the Kebne has a loading machine too, but one that loads shot by shot.
    "t9-vercors": {"autoloader": (3, 2.5)},
    "t9-skoda-t-28": {"autoloader": (3, 2.5)},
    "t9-tnh-ta": {"autoloader": (4, 1.8)},
    "t8-bvp-64": {"autoloader": (3, 0.8)},
    # Its 30 mm gun is small for the tier: four missiles against armour make up for it.
    "t9-bvp-78": {"rocket": {"shell": "heat", "velocity": 280, "mass": 12.0, "pen": [250, 250], "damage": 260, "burst": 4, "gap": 1.5,
                             "reload": 55.0, "ammo": 12, "dispersion": 0.45, "aim_time": 2.2, "radius": 0}},
    # Moved since. `tier` is where these numbers count.
    # Slow behind its thick plates, as ever.
    "t5-char-g1": {"tier": 3, "speed": 26, "reverse": 11},
    # A tank destroyer that is as quick as the light tank it was.
    "t7-katzchen-38t": {"tier": 6, "speed": 62, "reverse": 22},
    # The scout that sees furthest in its tier.
    "t8-akinci": {"tier": 7, "speed": 69, "reverse": 27, "view_range": 400},
    "t10-fatih": {"tier": 9, "apcr": True},
    "t10-praga-tj-100": {"autoloader": (3, 1.0)},
    "t10-skoda-t-28-86": {"autoloader": (3, 2.5)},
    # Its low-pressure gun fires finned shaped charges.
    "t5-cati-90": {"shell": "heat"},
    # 75 to 80 km/h in truth on 190 hp, and electric motors that turn either way alike.
    # At 5.5 s it did 1.34 times the damage of its tier in 32 bot entries.
    "t7-acec-cobra-90": {"speed": 66, "reverse": 33, "reload": 7.2},
}

# Points more or less than the budget, half in health and half in rate of fire.
# From 120 battles of bots and 17 with two players, all after the raise. Where the
# reload was set by hand only the health moves, so those points are doubled.
# The first number is the tier they were found in; in another they do not count.
POINTS = {
    "t3-gmc-m67": (3, -34),  # 1.60 times with -14, 1.30 with -24.
    "t8-100-mm-shptk-16-900-tvp": (8, -14),  # Balanced around its magazine, so not doubled.
    "t6-jagdpanzer-38t": (5, -12),
    "t8-sipahi": (8, -22),  # Still 1.27 times with -12.
    "t8-152-mm-shkh-435-675-tvp": (8, 14),
    "t3-pzkpfw-38t-ausf-g": (3, 14),
    "t4-katzchen-38t-3-7cm": (4, 26),
    "t4-pm-1": (4, 14),
    "t9-tr-38": (9, 12),
    # 0.81 times the damage of its battles in 69 of them.
    "t9-tr-23": (9, 20),
    # 0.84 times in 95, its first as a tank destroyer.
    "t7-katzchen-38t": (6, 12),
    # From 400 battles of bots on 2026-12-31: the damage of their battles, as a multiple of the tier's.
    "t2-kosmaj": (2, -21),  # Its armour was cut on purpose: health and gun do not make up for it.
    "t2-t-12": (2, 12),  # 0.74
    "t6-smk": (5, -12),  # 1.29
    "t6-shptk-vz-40": (6, -6),  # 1.44
    "t6-pz-hb-155": (6, -10),  # 1.27
    "t6-skoda-s-iv-a": (6, 10),  # 0.80
    "t8-t-52": (8, 10),  # 0.80
    "t9-mizrak": (9, -10),  # 1.21
    "t9-vercors": (9, -10),  # 1.21
    "t9-vz-77-dana": (9, 10),  # 0.79
    "t10-t-55a": (10, -10),  # 1.29
    "t10-skoda-t-28-86": (10, -10),  # 1.26
    "t10-shkh-vz-64": (10, 14),  # 0.70
    # From 592 more that day, in the tiers they were moved to.
    "t2-praga-mt-vz-30": (2, 14),  # 0.72
    "t3-lt-vz-38": (3, 10),  # 0.77
    "t5-shptk-vz-38": (4, -10),  # 1.30
    "t5-pz-iv-d": (4, -14),  # 1.27
    "t6-25tp-ksus": (5, -12),  # 1.40
    "t6-skoda-t-24": (5, 8),  # 0.86
    "t5-krahujec": (5, 8),  # 0.70
    "t4-bergepanzer-38t": (5, 24),  # 0.79, and 0.74 with 12.
    "t8-lt-62b-vydra": (9, 14),  # 0.73
    # From 720 with the lifted cannons; the weak ones only.
    "t3-lt-vz-28": (2, 24),  # 0.76
    "t9-tvp-115": (10, 20),  # 0.78
}

# Changes from the workbench come last and win.
EDITS = edits.load()
CLASSES |= {i: e["class"][1] for i, e in EDITS.items() if "class" in e and i in CLASSES}

# Round 1: SPGs underperform in battle; buff their shell damage on penetration.
SPG_PEN_DAMAGE = 1.25


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


# --- ranges ---------------------------------------------------------------

def span(stat, cls, tier):
    """(lowest, usual, highest) of a stat for a class and tier."""
    low, mid, high = (T["tiers"][stat][tier - 1] * m for m in T["classes"][cls][stat])
    return low, mid, high * LIFT if stat in ("hp", "dpm") else high


def fit(stat, cls, tier, fact, keep):
    """Pull a fact towards the usual value and hold it to the range."""
    lo, mid, hi = span(stat, cls, tier)
    return clamp(mid * (fact / mid) ** keep, lo, hi)


# --- physics ---------------------------------------------------------------

def muzzle_velocity(gun):
    v = PHYS["velocity"]
    d = gun["caliber"]
    return v["factor"] * (gun["propellant"] / d) ** v["propellant"] * (gun["barrel"] * 1000 / d) ** v["barrel"]


def speed_at(v0, mass, d, metres):
    return v0 * math.exp(-PHYS["drag"] * (d / 1000) ** 2 / mass * metres)


def demarre(v, mass, d):
    """Penetration in mm of steel; calibre in mm, mass in kg."""
    k = PHYS["demarre"]
    return 100 * (v / k["k"]) ** k["v"] * mass ** k["m"] / (d / 100) ** k["d"]


def raw_alpha(d):
    return PHYS["alpha"]["at_88"] * (d / 88) ** PHYS["alpha"]["power"]


def usual_calibre(tier):
    """The calibre whose shell does the tier's usual damage."""
    return 88 * (T["tiers"]["alpha"][tier - 1] / PHYS["alpha"]["at_88"]) ** (1 / PHYS["alpha"]["power"])


def engine_kw(e):
    torque = e["litres"] * PHYS["torque_per_litre"] * (0.5 + 0.5 * e["tech"])
    return torque * e["max_rpm"] / 9549


# --- armour ----------------------------------------------------------------

BOX = [(0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6), (0, 1, 3, 2), (4, 6, 7, 5)]


def track(tank):
    """Millimetres that a track costs a shell."""
    return COMBAT["track"] + COMBAT["track_per_tier"] * tank["tier"]


def surfaces(tank):
    """(node, kind, points, triangles) of the armour and of the two tracks."""
    for g in tank["armor"]:
        yield g["node"], g["layer"], g["points"], g["tris"]
    for m in tank["modules"]:
        if m["kind"].startswith("track"):
            lo, hi = m["min"], m["max"]
            points = [[(lo, hi)[i >> 2][0], (lo, hi)[i >> 1 & 1][1], (lo, hi)[i & 1][2]] for i in range(8)]
            tris = [t for a, b, c, d in BOX for t in ((a, b, c, track(tank)), (a, c, d, track(tank)))]
            yield m["node"], m["kind"], points, tris


def look(tank, azimuth):
    """The tank as a shell sees it from `azimuth` degrees off the front: for
    every square of a grid all it meets up to the body, nearest first, as
    (kind, thickness, cosine of the impact angle, metres to the next)."""
    size = DUEL["cell"]
    a = math.radians(azimuth)
    c, s = math.cos(a), math.sin(a)
    place = edits.placed(tank)
    cells = defaultdict(list)
    for node, kind, points, tris in surfaces(tank):
        pts = [(x * c + z * s, y, -x * s + z * c) for x, y, z in (place(node, p) for p in points)]
        for i, j, k, thick in tris:
            (ax, ay, az), (bx, by, bz), (ex, ey, ez) = pts[i], pts[j], pts[k]
            nx = (by - ay) * (ez - az) - (bz - az) * (ey - ay)
            ny = (bz - az) * (ex - ax) - (bx - ax) * (ez - az)
            nz = (bx - ax) * (ey - ay) - (by - ay) * (ex - ax)
            if abs(nz) < 1e-9:
                continue
            # The body from behind only says that what is before it let the shell in.
            what = "inside" if nz > 0 and kind == "main" else kind
            cos = abs(nz) / math.sqrt(nx * nx + ny * ny + nz * nz)
            for ix in range(math.ceil(min(ax, bx, ex) / size - .5), math.floor(max(ax, bx, ex) / size - .5) + 1):
                x = (ix + .5) * size
                for iy in range(math.ceil(min(ay, by, ey) / size - .5), math.floor(max(ay, by, ey) / size - .5) + 1):
                    y = (iy + .5) * size
                    u = ((bx - x) * (ey - y) - (by - y) * (ex - x)) / nz
                    v = ((ex - x) * (ay - y) - (ey - y) * (ax - x)) / nz
                    if u >= 0 and v >= 0 and u + v <= 1:
                        cells[ix, iy].append((u * az + v * bz + (1 - u - v) * ez, thick, cos, what))
    view = {}
    for cell, hits in cells.items():
        way, seen = [], set()
        for hit in sorted(hits):
            depth, _, _, kind = hit
            if kind == "inside" and not any(h[3] == "spaced" for h in way):
                continue
            if kind in seen or (way and depth - way[-1][0] < 1e-4):
                continue  # The far side of a track, or the edge of two triangles.
            if kind.startswith("track"):
                seen.add(kind)
            if kind != "inside":
                way.append(hit)
            if kind in ("main", "inside"):
                gaps = [round(b[0] - a[0], 1) for a, b in zip(way, way[1:])] + [0]
                view[cell] = tuple((h[3], h[1], round(h[2], 2), g) for h, g in zip(way, gaps))
                break
    return view


def plate(thick, cos, kind, calibre):
    """Millimetres a shell must get through, None if it bounces."""
    angle = math.degrees(math.acos(min(1, cos)))
    if kind == "flame":
        return thick
    solid = kind in ("ap", "apcr", "aphe")
    if angle > COMBAT["ricochet"][kind] and not (solid and calibre > COMBAT["no_bounce"] * thick):
        return None
    turn = COMBAT["normalisation"][kind]
    if solid and calibre > COMBAT["overmatch"] * thick:
        turn *= 1.4 * calibre / (COMBAT["overmatch"] * max(1, thick))
    return thick / max(.05, math.cos(math.radians(max(0, angle - turn))))


def rolled(pen, need):
    """Chance that the penetration, after its roll, is at least `need`."""
    spread = COMBAT["roll"] * COMBAT["bell"] * pen
    return 0.5 * (1 + math.erf((pen - need) / spread / 2 ** .5))


def hit_effect(way, shell, calibre, pen):
    """Share of the full damage a hit does on average on its way to the body."""
    kind = shell["kind"]
    if kind == "he":  # Goes off on the first thing it meets.
        what, thick, cos, _ = way[0]
        chance = rolled(pen, plate(thick, cos, kind, calibre)) if what == "main" else 0
        return chance + (1 - chance) * COMBAT["stopped"]["he"]
    outside = COMBAT["stopped"].get(kind, 0)
    need, fade = 0, 0
    for what, thick, cos, gap in way:
        cost = thick if what.startswith("track") else plate(thick, cos, kind, calibre)
        if cost is None:
            return outside
        need += cost * (COMBAT["squash"] if kind == "hesh" and what == "spaced" else 1)
        if kind == "heat":
            fade += COMBAT["heat_fade"] * gap
    chance = rolled(pen * (1 - fade), need) if fade < 1 else 0
    return chance + (1 - chance) * outside


def hit_chance_map(view, shell, calibre, pen):
    """hit_effect for every square; most squares share their plates."""
    known = {way: hit_effect(way, shell, calibre, pen) for way in set(view.values())}
    return {cell: known[way] for cell, way in view.items()}


def open_share(view, pen, calibre):
    """Share of the silhouette a plain AP shell goes through."""
    m = hit_chance_map(view, {"kind": "ap"}, calibre, pen)
    return sum(m.values()) / max(1, len(m))


def plate_at(view, share):
    """Thickness that `share` of the silhouette does not exceed."""
    t = sorted(way[-1][1] for way in view.values())
    return t[int(len(t) * share)]


def blurred(chances, sigma):
    """Mean effect of a shot aimed at each square, with shots spread by `sigma` m."""
    s = sigma / DUEL["cell"]
    reach = int(2.5 * s) + 1
    bell = [math.exp(-d * d / (2 * s * s)) for d in range(-reach, reach + 1)]
    bell = [(d - reach, w / sum(bell)) for d, w in enumerate(bell)]
    for axis in (0, 1):
        out = defaultdict(float)
        for (x, y), value in chances.items():
            if value:
                for d, w in bell:
                    out[(x + d, y) if axis == 0 else (x, y + d)] += value * w
        chances = out
    return chances


def aimed(chances, sigma):
    """Mean effect of a shot: part of them at the best spot, part at the middle."""
    blur = blurred(chances, sigma)
    middle = tuple(round(sum(c[i] for c in chances) / len(chances)) for i in (0, 1))
    return DUEL["careful"] * max(blur.values()) + (1 - DUEL["careful"]) * blur[middle]


# --- stats -----------------------------------------------------------------

def is_auto(gun):
    a = T["autocannon"]
    return gun["kind"] == "cannon" and (gun["caliber"] <= a["max_calibre"] or (
        gun["caliber"] <= a["aa_max_calibre"] and gun["pitch"][1] >= a["aa_min_elevation"]))


def shell(kind, pen, damage, velocity, mass, radius=0):
    return {"kind": kind, "pen": [round(p) for p in pen], "damage": round(damage),
            "module_damage": max(1, round(damage * T["shells"]["module_damage"])),
            "velocity": round(velocity), "mass": float(f"{mass:.3g}"), "radius": round(radius, 1)}


def lifted(tier):
    """How much more than its share of the tier's armour a cannon pierces."""
    return T["cannon_lift"][tier - 1]


def cannon_shells(gun, cls, tier, first):
    d, rules = gun["caliber"], T["shells"]
    v0, mass = muzzle_velocity(gun), PHYS["shell_mass"] * d ** 3
    real = [demarre(speed_at(v0, mass, d, x), mass, d) for x in (100, 500)]
    pen = fit("pen", cls, tier, real[0], FIT["pen"]) * lifted(tier)
    pens = [pen, pen * real[1] / real[0]]
    alpha = fit("alpha", cls, tier, raw_alpha(d), FIT["alpha"])
    if is_auto(gun):
        alpha = T["autocannon"]["alpha"] * min(raw_alpha(d), alpha)
    most = rules["max_alpha_of_hp"] * T["tiers"]["hp"][tier - 1]
    alpha = min(alpha, most)
    he, heat, apcr = rules["he"], rules["heat"], rules["apcr"]
    out = []
    he_damage = alpha if cls == "spg" else min(most, alpha * he["damage"])
    if first == "ap":
        out.append(shell("ap", pens, alpha, v0, mass))
        if apcr["min_calibre"] <= d <= apcr["max_calibre"] and v0 >= apcr["min_velocity"]:
            out.append(shell("apcr", [p * apcr["pen"] for p in pens], alpha * apcr["damage"], v0 * apcr["velocity"], mass * apcr["mass"]))
    elif first == "heat":
        out.append(shell("heat", [pen, pen], alpha, v0, mass * heat["mass"]))
    if d >= he["min_calibre"]:
        p = d * he["pen_per_calibre"]
        out.append(shell("he", [p, p], he_damage, v0 * (1 if cls == "spg" else he["velocity"]), PHYS["he_mass"] * d ** 3, d * he["radius_per_calibre"]))
    if first == "he":
        out.append(shell("heat", [pen, pen], alpha * heat["damage"] * 0.8, v0 * heat["velocity"], mass * heat["mass"]))
    if cls == "spg":
        for s in out:
            if s["kind"] != "he":
                continue  # Buff HE only.
            s["damage"] = round(s["damage"] * SPG_PEN_DAMAGE)
            s["module_damage"] = round(s["module_damage"] * SPG_PEN_DAMAGE)
    return out


def gun_stats(tank, i, cls, tier, first):
    """A gun's stats without its reload, which the budget settles."""
    gun = tank["guns"][i]
    turn = round(clamp(span("turret_turn", cls, tier)[1] * .8, 12, 40))
    if m := T["special_guns"].get(gun["kind"]):
        m = m | exceptions(tank).get(gun["kind"], {})
        return {"reload": m.get("reload", 0), "burst": m["burst"], "burst_gap": m["gap"], "aim_time": m["aim_time"],
                "dispersion": m["dispersion"], "gun_turn": turn, "ammo": m["ammo"],
                "shells": [shell(m["shell"], m["pen"], m["damage"], m["velocity"], m["mass"], m["radius"])]}
    if gun["kind"] != "cannon":
        m = T["machine_guns"][gun["kind"]]
        damage = m["main_damage"] if i == 0 else m["damage"]
        return {"reload": m["reload"], "burst": m["burst"], "burst_gap": m["gap"], "aim_time": m["aim_time"],
                "dispersion": m["dispersion"], "gun_turn": turn, "ammo": m["ammo"],
                "shells": [shell("ap", m["pen"], damage, m["velocity"], m["mass"])]}
    d, usual = gun["caliber"], usual_calibre(tier)
    lo, mid, hi = span("aim_time", cls, tier)
    aim = clamp(mid * (d / usual) ** FIT["aim"], lo, hi)
    lo, mid, hi = span("dispersion", cls, tier)
    length = gun["barrel"] * 1000 / d
    spread = clamp(mid * ((25 if cls == "spg" else 45) / length) ** FIT["dispersion"], lo, hi)
    shells = cannon_shells(gun, cls, tier, first)
    auto = is_auto(gun)
    burst = T["autocannon"]["burst"] if auto else 1
    return {"reload": 0, "burst": burst, "burst_gap": round(d * T["autocannon"]["gap_per_calibre"], 2) if auto else 0,
            "aim_time": round(aim, 1), "dispersion": round(spread, 2), "gun_turn": turn, "ammo": 0, "shells": shells}


def exceptions(tank):
    """What OVERRIDES says about a tank. An id keeps the tier a tank began in; the
    numbers were found by battles there, so in another tier only the kind of gun counts."""
    over = dict(OVERRIDES.get(tank["id"], {}))
    # They were found before the raise, and get their share of it.
    if "hp" in over:
        over["hp"] = int(round(over["hp"] * LIFT / 10) * 10)
    if "reload" in over:
        over["reload"] = round(over["reload"] / LIFT, 1)
    moved = tank["tier"] != over.pop("tier", int(tank["id"].split("-")[0][1:]))
    return {k: v for k, v in over.items() if k in ("shell", "autoloader", "stronger")} if moved else over


def extra(tank):
    """The points of POINTS, as long as the tank is in the tier they were found in."""
    tier, more = POINTS.get(tank["id"], (0, 0))
    return more if tier == tank["tier"] else 0


def build(tank, cls=None):
    """Stats before the budget, and what the budget needs to know."""
    tier, cls = tank["tier"], cls or CLASSES[tank["id"]]
    over = exceptions(tank)
    tons = tank["mass"] / 1000
    kwt = fit("kw_per_t", cls, tier, engine_kw(tank["engine"]) / tons, FIT["kw_per_t"])
    agile = kwt / span("kw_per_t", cls, tier)[1]
    of = lambda stat, keep: fit(stat, cls, tier, span(stat, cls, tier)[1] * agile, keep)
    speed = of("speed", FIT["speed"])
    first = over.get("shell", "he" if cls == "spg" else "ap")
    guns = [gun_stats(tank, i, cls, tier, first) for i in range(len(tank["guns"]))]
    if "autoloader" in over:
        for i in main_guns(tank):
            guns[i]["burst"], guns[i]["burst_gap"] = over["autoloader"]
    if "stronger" in over:
        for i in main_guns(tank):
            for s in guns[i]["shells"]:
                for k in ("damage", "module_damage"):
                    s[k] = round(s[k] * over["stronger"])
    ref = T["tiers"]["alpha"][tier - 1] * T["classes"][cls]["module_hp"]
    kinds = [m["kind"] for m in tank["modules"]]
    lo, mid, hi = span("mass_t", cls, tier)
    return {
        "id": tank["id"], "tier": tier, "class": cls,
        "hp": fit("hp", cls, tier, span("hp", cls, tier)[1] * tons / mid, FIT["hp"]),
        "speed": round(speed), "reverse": round(speed * T["classes"][cls]["reverse"]),
        "power": round(kwt * tons), "hull_turn": round(of("hull_turn", FIT["turn"])),
        "turret_turn": round(span("turret_turn", cls, tier)[1]), "moving_spread": T["moving_spread"]["value"],
        "view_range": round(span("view", cls, tier)[1]), "concealment": concealment(tank, cls), "guns": guns,
        "modules": {k: max(10, int(round(ref * T["modules"][k] / 10) * 10)) for k in T["modules"] if k in kinds},
    }


def concealment(tank, cls):
    """Small tanks and patient classes are hard to see; big guns give them away."""
    c = T["concealment"]
    low, high = tank["bounds"]["min"], tank["bounds"]["max"]
    wide, tall, long = (b - a for a, b in zip(low, high))
    size = tall * (wide + long) / 2 / c["usual_size"][tank["tier"] - 1]
    least, most = c["within"]
    still = min(max(c["still"][cls] * size ** -c["size_keep"], least), most)
    small, large = c["fired"]
    # A flamethrower's jet is seen like a big gun's flash.
    big = 1.0 if tank["guns"][0]["kind"] == "flame" else min(max((tank["guns"][0]["caliber"] - 40) / 110, 0), 1)
    return {"still": round(still, 2), "moving": round(still * c["moving"][cls], 2), "fired": round(still * (small + (large - small) * big), 2)}


def main_guns(tank):
    """Guns that share the damage per minute: the first and its twins."""
    g = tank["guns"]
    same = lambda x: (x["caliber"], x["kind"]) == (g[0]["caliber"], g[0]["kind"])
    return [i for i, x in enumerate(g) if same(x)]


def set_dpm(tank, stats, dpm):
    mains = main_guns(tank)
    for i, g in enumerate(stats["guns"]):
        if i not in mains and tank["guns"][i]["kind"] == "cannon":  # a second, smaller cannon
            g["reload"] = round(g["shells"][0]["damage"] * g["burst"] * 60 / (dpm * T["budget"]["second_cannon"]), 1)
            g["ammo"] = T["ammo"]["max"]
    for i in mains:
        g = stats["guns"][i]
        dose = g["shells"][0]["damage"] * g["burst"]
        g["reload"] = round(dose * 60 * len(mains) / dpm, 1)
        if tank["guns"][i]["kind"] == "cannon":
            a = T["ammo"]
            rounds = a["rounds_kills"] * T["tiers"]["hp"][stats["tier"] - 1] / g["shells"][0]["damage"] / len(mains)
            if is_auto(tank["guns"][i]):
                g["ammo"] = a["autocannon_bursts"] * g["burst"]
            else:
                g["ammo"] = round(clamp(rounds, a["min"], a["max"]))


def retyped(tank, stats, guns, kind, calibre):
    """Stats for guns turned into another type. The main gun keeps its damage per minute."""
    cls, tier = stats["class"], stats["tier"]
    old = main_guns(tank)
    first = stats["guns"][0]
    dpm = first["shells"][0]["damage"] * first["burst"] * 60 * len(old) / first["reload"]
    flame = T["special_guns"]["flame"]["dpm"]
    if tank["guns"][0]["kind"] == "flame":
        dpm /= flame
    tank, stats = json.loads(json.dumps([tank, stats]))
    for i in guns:
        tank["guns"][i] |= {"kind": kind, "caliber": calibre}
    shell_first = OVERRIDES.get(tank["id"], {}).get("shell", "he" if cls == "spg" else "ap")
    for i in guns:
        stats["guns"][i] = gun_stats(tank, i, cls, tier, shell_first)
    fixed = {i: stats["guns"][i]["reload"] for i in range(len(stats["guns"]))}
    set_dpm(tank, stats, dpm * (flame if kind == "flame" and 0 in guns else 1))
    for i in guns:
        g = stats["guns"][i]
        if i not in main_guns(tank):
            g["reload"] = fixed[i] or g["reload"] or round(g["shells"][0]["damage"] * g["burst"] * 60 / (dpm * T["budget"]["second_cannon"]), 1)
        # The reload is the whole cycle: a magazine has to fit into it.
        g["reload"] = max(g["reload"], round(g["burst_gap"] * (g["burst"] - 1) + 1, 1))
    return {i: stats["guns"][i] for i in guns}


def points(value, ref):
    # A gun that pierces nothing in its tier has no logarithm.
    return 100 * math.log(max(value / ref, .01))


def reference_open(profile, tier, pen):
    """Chance that a shell gets through the armour of the tier's usual tank."""
    return sum(rolled(pen, a * T["tiers"]["pen"][tier - 1]) for a in profile) / len(profile)


def share_taken(tier, views):
    """Share of the shells of the tier's weak, usual and strong guns that get
    through, front and side."""
    pen, w = T["tiers"]["pen"][tier - 1], BUDGET["front_share"]
    calibre = usual_calibre(tier)
    guns = [pen * x for x in BUDGET["reference_guns"]]
    front, side = (clamp(sum(open_share(v, p, calibre) for v in views[k] for p in guns) / 2 / len(guns), .08, 1) for k in ("front", "side"))
    return w * front + (1 - w) * side


def budget(tank, stats, taken):
    """Points of each trait against the tier's reference, and the total."""
    tier, w, ref = stats["tier"], BUDGET, {k: v[stats["tier"] - 1] for k, v in T["tiers"].items()}
    mix = lambda f, s: w["front_share"] * f + (1 - w["front_share"]) * s
    usual = mix(*w["reference_open"])
    g, s = stats["guns"][0], stats["guns"][0]["shells"][0]
    n = len(main_guns(tank))
    dpm = s["damage"] * g["burst"] * n * 60 / g["reload"]
    best = 0
    for sh in g["shells"]:
        # All cannons got their lift, so none pays for it.
        pen = sh["pen"][0] / (lifted(tier) if tank["guns"][0]["kind"] == "cannon" and sh["kind"] not in ("he", "hesh") else 1)
        share = mix(reference_open(w["reference_front"], tier, pen), reference_open(w["reference_side"], tier, pen))
        share += (1 - share) * COMBAT["stopped"].get(sh["kind"], 0)
        best = max(best, share * sh["damage"] / s["damage"])
    usual_hit = mix(reference_open(w["reference_front"], tier, ref["pen"]), reference_open(w["reference_side"], tier, ref["pen"]))
    for i, x in enumerate(stats["guns"]):
        if i not in main_guns(tank) and tank["guns"][i]["kind"] == "cannon":
            dpm *= 1 + w["second_cannon"]
    parts = {
        "toughness": points(stats["hp"] / taken, ref["hp"] / usual),
        "firepower": points(dpm * best, ref["dpm"] * usual_hit),
        "volley": points(s["damage"] * g["burst"] ** .5 * n, ref["alpha"]),
        "mobility": (points(stats["speed"], ref["speed"]) + points(stats["power"] / tank["mass"] * 1000, ref["kw_per_t"])) / 2,
        "view": points(stats["view_range"], ref["view"]),
        "handling": -(points(g["aim_time"], ref["aim_time"]) + points(g["dispersion"], ref["dispersion"])) / 2,
    }
    parts = {k: v * w[k] for k, v in parts.items()}
    return parts, sum(parts.values())


def settle(tank, stats, taken):
    """Raise or lower health and rate of fire together until the budget is met
    or both stand at the edge of their range."""
    cls, tier = stats["class"], stats["tier"]
    goal = T["classes"][cls]["budget"] + RAISE
    dpm = span("dpm", cls, tier)[1]
    hp = stats["hp"]
    hp_lo, _, hp_hi = span("hp", cls, tier)
    dpm_lo, _, dpm_hi = span("dpm", cls, tier)
    for _ in range(30):
        stats["hp"] = hp
        set_dpm(tank, stats, dpm)
        parts, total = budget(tank, stats, taken)
        step = math.exp((goal - total) / 200)
        hp, dpm = clamp(hp * step, hp_lo, hp_hi), clamp(dpm * step, dpm_lo, dpm_hi)
    stats["hp"] = int(round(hp / 10) * 10)
    set_dpm(tank, stats, dpm)
    return budget(tank, stats, taken)


# --- one tank, around stats that are to stay -------------------------------

# What the workbench lets one hold: the stats, and those of the main guns.
HOLD = {
    "hp": ["hp"], "speed": ["speed", "reverse"], "power": ["power"], "hull_turn": ["hull_turn"], "turret_turn": ["turret_turn"], "moving_spread": ["moving_spread"],
    "view_range": ["view_range"], "concealment": ["concealment"], "modules": ["modules"],
}
HOLD_GUN = {"reload": ["reload"], "magazine": ["burst", "burst_gap"], "aim_time": ["aim_time"], "dispersion": ["dispersion"], "gun_turn": ["gun_turn"], "ammo": ["ammo"]}
HOLD_SHELL = {"damage": ["damage", "module_damage"], "pen": ["pen"]}
HELD = [*HOLD, *HOLD_GUN, *HOLD_SHELL, "shells", "other_guns"]


def with_held(tank, stats, now, names):
    """`stats` with those that are held as they are `now`."""
    out = json.loads(json.dumps(stats))
    now = json.loads(json.dumps(now))
    for name in names:
        for key in HOLD.get(name, ()):
            out[key] = now[key]
    mains = main_guns(tank)
    for i, (gun, old) in enumerate(zip(out["guns"], now["guns"])):
        if i not in mains:
            if "other_guns" in names:
                out["guns"][i] = old
            continue
        for name in names:
            for key in HOLD_GUN.get(name, ()):
                gun[key] = old[key]
        known = {s["kind"]: s for s in reversed(old["shells"])}
        if "shells" in names:
            usual = {s["kind"]: s for s in gun["shells"]}
            gun["shells"] = [dict(usual.get(s["kind"], s)) for s in old["shells"]]
        for s in gun["shells"]:
            for name in names:
                for key in HOLD_SHELL.get(name, ()):
                    if s["kind"] in known:
                        s[key] = known[s["kind"]][key]
    return out


def dose_of(tank, stats):
    """Damage of all main guns in one cycle."""
    g = stats["guns"][0]
    return g["shells"][0]["damage"] * g["burst"] * len(main_guns(tank))


def rebalance(tank, now, keep=(), ignore=()):
    """Stats by the rules around some that are to stay.

    `keep`: they stay, and the others make up for them. `ignore`: they stay, but
    the others are settled as if the rules had set these, too. Gives the
    stats, their worth in points as settled, and what the rules find right."""
    keep, ignore = [k for k in keep if k not in ignore], list(ignore)
    cls, tier = now["class"], tank["tier"]
    taken = share_taken(tier, looks(tank))
    usual = ruled(tank, cls, taken)
    goal = budget(tank, usual, taken)[1]
    first = with_held(tank, usual, now, keep)
    mains = main_guns(tank)
    cannon = tank["guns"][0]["kind"] == "cannon"
    dpm = dose_of(tank, usual) * 60 / usual["guns"][0]["reload"]
    main = first["guns"][0]
    fair = {"hp": first["hp"], "reload": dpm, "speed": first["speed"], "power": first["power"] / tank["mass"] * 1000, "view_range": first["view_range"],
            "damage": main["shells"][0]["damage"], "aim_time": main["aim_time"], "dispersion": main["dispersion"]}
    names = {"reload": "dpm", "power": "kw_per_t", "view_range": "view", "damage": "alpha"}
    room = {}
    for name, value in fair.items():
        low, _, high = span(names.get(name, name), cls, tier)
        if name == "damage" and (not cannon or is_auto(tank["guns"][0])):
            low, high = value * .6, value * 1.5
        room[name] = (min(1, low / value), max(1, high / value))
    share = dict.fromkeys(fair, 1.0)

    def made():
        out = json.loads(json.dumps(first))
        for name in ("hp", "speed", "reverse", "power", "view_range"):
            f = share["speed" if name == "reverse" else name]
            if f != 1:
                out[name] = round(out[name] * f)
        if share["hp"] != 1:
            out["hp"] = max(10, int(round(first["hp"] * share["hp"] / 10) * 10))
        for i in mains:
            g = out["guns"][i]
            for s in g["shells"]:
                if share["damage"] != 1:
                    for key in ("damage", "module_damage"):
                        s[key] = max(1, round(s[key] * share["damage"]))
            for key in ("aim_time", "dispersion"):
                g[key] = max(.01, round(g[key] * share[key], 1 if key == "aim_time" else 2))
        if "reload" not in keep:
            for i in mains:
                g = out["guns"][i]
                least = g["burst_gap"] * (g["burst"] - 1) + (1 if g["burst"] > 1 else .1)
                g["reload"] = max(round(dose_of(tank, out) * 60 / (dpm * share["reload"]), 1), round(least, 1))
        if cannon and "ammo" not in keep:
            for i in mains:
                g, old = out["guns"][i], usual["guns"][i]
                g["ammo"] = max(g["burst"], round(old["ammo"] * old["shells"][0]["damage"] / g["shells"][0]["damage"]))
        return out

    if not keep:
        out = usual
    else:
        # First health and rate of fire, as always; the rest only if that is not enough.
        for levers in (("hp", "reload"), ("hp", "reload", "damage", "speed", "power", "view_range", "aim_time", "dispersion")):
            free = [k for k in levers if k not in keep]
            for _ in range(80):
                gap = goal - budget(tank, made(), taken)[1]
                if abs(gap) < .5 or not free:
                    break
                for k in free:
                    better = -1 if k in ("aim_time", "dispersion") else 1
                    share[k] = clamp(share[k] * math.exp(better * gap / 250), *room[k])
        out = made()
    worth = budget(tank, out, taken)[1]
    return with_held(tank, out, now, ignore), worth, goal


# --- duels -----------------------------------------------------------------

def damage_per_second(shooter, stats, view, metres):
    """Best shell of the main gun, plus every other gun that hurts."""
    total, shots = 0, 0
    mains = main_guns(shooter)
    for i, (gun, g) in enumerate(zip(shooter["guns"], stats["guns"])):
        if i in mains[1:]:  # The twin of the first gun does the same.
            total += per_main
            continue
        best, dose = 0, 0
        # A shot strays `stray` * radius from the aim on average (root mean square);
        # per axis that is 1/sqrt(2) of it.
        sigma = g["dispersion"] * metres / 100 * COMBAT["bloom"] * COMBAT["stray"] / 2 ** .5
        for sh in g["shells"]:
            near = clamp((metres - 100) / 400, 0, 1)
            pen = sh["pen"][0] + (sh["pen"][1] - sh["pen"][0]) * near
            chances = hit_chance_map(view, sh, gun["caliber"], pen)
            if max(chances.values()) * sh["damage"] <= dose:
                continue  # Even its best square is worse than the shell before.
            effect = aimed(chances, sigma)
            if effect * sh["damage"] > dose:
                dose = effect * sh["damage"]
                best = dose * g["burst"] / g["reload"]
        total += best
        if i == 0:
            shots, per_main = dose, best
    return total, shots


def duel(a, b, side):
    """(shots of the main gun, seconds) a needs to destroy b."""
    out = [damage_per_second(a["tank"], a["stats"], v, DUEL["range"]) for v in b["views"][side]]
    dps, dose = (sum(x) / len(out) for x in zip(*out))
    hp = b["stats"]["hp"]
    if dps <= 0 or dose <= 0:
        return 999, 9999
    first = a["stats"]["guns"][0]
    volley = dose * first["burst"] * len(main_guns(a["tank"]))
    if first["burst_gap"] >= 1:
        # An autoloader: whole magazines, then the shots still needed one by one.
        magazines = math.ceil(hp / volley) - 1
        rest = math.ceil((hp - magazines * volley) / volley * first["burst"] - 1e-6)
        return math.ceil(hp / dose), first["aim_time"] + magazines * first["reload"] + (rest - 1) * first["burst_gap"]
    # The first volley comes after aiming, not after a reload.
    return math.ceil(hp / dose), first["aim_time"] + max(0, hp - volley) / dps


# --- report ----------------------------------------------------------------

def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(head))) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def signed(x):
    return f"{round(x) or 0:+d}"


def n(x):
    return f"{x:.0f}" if x >= 10 else f"{x:.2g}"


def check_facts(e):
    """What the blueprint decided and falls outside the guidelines."""
    tank, st, out = e["tank"], e["stats"], []
    cls, tier = st["class"], st["tier"]
    rules, pen = T["classes"][cls], T["tiers"]["pen"][tier - 1]
    lo, _, hi = span("mass_t", cls, tier)
    tons = tank["mass"] / 1000
    if not lo <= tons <= hi:
        out.append(f"mass {tons:.1f} t, not {lo:.1f} to {hi:.1f}")
    for face in ("front", "side", "rear"):
        a, b = (pen * x for x in rules[face])
        if not a * .95 <= e["plates"][face] <= b * 1.05:
            out.append(f"{face} {e['plates'][face]:.0f} mm, not {a:.0f} to {b:.0f}")
    a, b = rules["open_front"]
    if not a - .02 <= e["open"]["front"] <= b + .02:
        out.append(f"{e['open']['front']:.0%} of the front open, not {a:.0%} to {b:.0%}")
    if e["weak"] < T["weak_spot"]["chance"]:
        out.append(f"no weak spot in front: {e['weak']:.0%} at the best, not {T['weak_spot']['chance']:.0%}")
    down = -tank["guns"][0]["pitch"][0]
    if down < rules["depression"]:
        out.append(f"gun depression {down:.0f}, not {rules['depression']}")
    allow, goal = BUDGET["allow"], rules["budget"] + RAISE + extra(tank)
    if abs(e["total"] - goal) > allow:
        out.append(f"budget {signed(e['total'])}, not {goal:+d} ± {allow}")
    return out


def more_shells(tank, stats):
    """The shells of APHE and HESH, by the main shell of the gun."""
    rules, most = T["shells"], T["shells"]["max_alpha_of_hp"] * T["tiers"]["hp"][stats["tier"] - 1]
    for i in main_guns(tank):
        d, shells = tank["guns"][i]["caliber"], stats["guns"][i]["shells"]
        main = shells[0]
        if tank["id"] in APHE:
            r = rules["aphe"]
            shells.append(shell("aphe", [p * r["pen"] for p in main["pen"]], min(most, main["damage"] * r["damage"]), main["velocity"], main["mass"]))
        if tank["id"] in HESH:
            r = rules["hesh"]
            shells.append(shell("hesh", [d * r["pen_per_calibre"]] * 2, min(most, main["damage"] * r["damage"]), main["velocity"] * r["velocity"],
                                PHYS["he_mass"] * d ** 3, d * r["radius_per_calibre"]))


def ruled(tank, cls, taken):
    """The stats the rules give a tank, without changes made by hand."""
    stats = build(tank, cls)
    settle(tank, stats, taken)
    over = exceptions(tank)
    stats.update({k: v for k, v in over.items() if k not in ("shell", "reload", "damage", "pen", "gun", "splash", "apcr", "autoloader", "stronger")})
    if "reload" in over:
        for i in main_guns(tank):
            stats["guns"][i]["reload"] = over["reload"]
    if tank["guns"][0]["kind"] == "flame":
        # The price for having to go so near.
        stats["guns"][0]["reload"] = round(stats["guns"][0]["reload"] / T["special_guns"]["flame"]["dpm"], 1)
    if "autoloader" in over:
        # After settling, or the budget would pay the lost damage back in health.
        for i in main_guns(tank):
            stats["guns"][i]["reload"] = round(stats["guns"][i]["reload"] * T["autoloader"]["cycle"], 1)
    if "damage" in over:
        for i in main_guns(tank):
            for s in stats["guns"][i]["shells"]:
                if s["kind"] in over["damage"]:
                    s["damage"] = over["damage"][s["kind"]]
    for i in main_guns(tank) if "apcr" in over else ():
        # A shell its calibre does not get by the rules.
        ap, r = stats["guns"][i]["shells"][0], T["shells"]["apcr"]
        stats["guns"][i]["shells"].append(shell("apcr", [p * r["pen"] for p in ap["pen"]], ap["damage"] * r["damage"], ap["velocity"] * r["velocity"], ap["mass"] * r["mass"]))
    for i in main_guns(tank):
        stats["guns"][i].update(over.get("gun", {}))
        for s in stats["guns"][i]["shells"]:
            if s["radius"] and "splash" in over:
                s["radius"] = over["splash"]
    for i in main_guns(tank) if "pen" in over else ():
        for s in stats["guns"][i]["shells"]:
            if s["kind"] in over["pen"]:
                s["pen"] = [round(over["pen"][s["kind"]] * lifted(stats["tier"]))] * 2
    more_shells(tank, stats)
    if extra(tank):
        more = math.exp(extra(tank) / 200)
        stats["hp"] = int(round(stats["hp"] * more / 10) * 10)
        for i in main_guns(tank):
            stats["guns"][i]["reload"] = round(stats["guns"][i]["reload"] / more, 1)
    return stats


def looks(tank):
    return {k: [look(tank, a) for a in DUEL[k]] for k in ("front", "side")}


def entry(path):
    """Everything the report needs about one tank."""
    tank = json.loads(path.read_text("utf-8"))
    tier, views, rear = tank["tier"], looks(tank), look(tank, 180)
    taken = share_taken(tier, views)
    stats = ruled(tank, None, taken)
    mine = edits.apply_stats(EDITS, stats)
    parts, total = budget(tank, stats, taken)
    pen = T["tiers"]["pen"][tier - 1]
    # The front of a tank is judged by its better quarter, its other sides by the middle.
    plates = {"front": plate_at(views["front"][0], .75), "side": plate_at(views["side"][0], .5), "rear": plate_at(rear, .5)}
    opened = {k: sum(open_share(v, pen, usual_calibre(tier)) for v in views[k]) / 2 for k in views}
    weak = hit_chance_map(views["front"][0], {"kind": "ap"}, usual_calibre(tier), pen)
    weak = max(blurred(weak, T["weak_spot"]["spread"]).values(), default=0)
    del tank["armor"]
    return {"edits": mine, "weak": weak, "tank": tank, "stats": stats, "views": views, "parts": parts, "total": total, "plates": plates, "open": opened}


def load(folder, pool):
    ids = json.loads((folder / "index.json").read_text("utf-8"))
    ids.sort(key=lambda i: (int(re.match(r"t(\d+)", i)[1]), i))
    unknown = [i for i in ids if i not in CLASSES]
    if unknown:
        sys.exit(f"Give these a class in CLASSES first: {', '.join(unknown)}")
    return sorted(pool.map(entry, [folder / f"{i}.json" for i in ids]), key=lambda e: e["stats"]["tier"])


def dpm_of(e):
    g = e["stats"]["guns"][0]
    return g["shells"][0]["damage"] * g["burst"] * len(main_guns(e["tank"])) * 60 / g["reload"]


def roster(entries):
    rows = []
    for e in entries:
        s, g = e["stats"], e["stats"]["guns"][0]
        sh = g["shells"][0]
        rows.append([e["tank"]["name"], s["tier"], s["class"], f"{e['tank']['mass'] / 1000:.1f}", s["hp"],
                     "/".join(n(e["plates"][k]) for k in ("front", "side", "rear")), f"{e['open']['front']:.0%}",
                     f"{sh['kind']} {sh['pen'][0]}/{sh['pen'][1]}",
                     f"{g['burst']}x{sh['damage']}" if g["burst"] > 1 else sh["damage"], g["reload"], round(dpm_of(e)),
                     f"{s['speed']}/{s['reverse']}", f"{s['power'] / e['tank']['mass'] * 1000:.0f}", f"{signed(e['total'])}"])
    return table(["Tank", "Tier", "Class", "Mass t", "Health", "Plates mm", "Front open", "Pen", "Damage", "Reload s", "DPM", "Speed", "kW/t", "Budget"], rows)


def slim(e):
    """An attacker without its armour, so little is copied between processes."""
    return {"tank": e["tank"], "stats": e["stats"]}


def fight(job):
    """Results of all `attackers` against one target."""
    attackers, b = job
    return {(a["stats"]["id"], b["stats"]["id"]): {k: duel(a, b, k) for k in ("front", "side")} for a in attackers}


def fights(entries, spread, pool):
    """(attacker, target) -> front and side duel, for tiers up to `spread` apart."""
    near = lambda a, b: a is not b and abs(a["stats"]["tier"] - b["stats"]["tier"]) <= spread
    jobs = [([slim(a) for a in entries if near(a, b)], b) for b in entries]
    out = {}
    for part in pool.map(fight, jobs):
        out.update(part)
    return out


def duels(entries, times):
    """Rows of the summary, and what breaks the rules."""
    rows, wrong = [], []
    for a in entries:
        me = a["stats"]["id"]
        foes = [b["stats"]["id"] for b in entries if b is not a and (me, b["stats"]["id"]) in times and b["stats"]["tier"] == a["stats"]["tier"]]
        if not foes:
            continue
        cell = lambda side: " to ".join(dict.fromkeys(f"{f(times[me, x][side][0] for x in foes)}" for f in (min, max)))
        secs = lambda side: " to ".join(dict.fromkeys(f"{f(times[me, x][side][1] for x in foes):.0f}" for f in (min, max)))
        ratio = {x: times[x, me]["front"][1] / times[me, x]["front"][1] for x in foes}
        won = sum(r >= DUEL["wins"] for r in ratio.values())
        lost = sum(r <= 1 / DUEL["wins"] for r in ratio.values())
        rows.append([a["tank"]["name"], a["stats"]["tier"], a["stats"]["class"], cell("front"), secs("front"), cell("side"), secs("side"), f"{won}/{len(foes) - won - lost}/{lost}"])
        if all(times[me, x]["side"][1] > DUEL["helpless"] or times[me, x]["front"][1] > DUEL["helpless"] * 1.5 for x in foes):
            wrong.append(f"{me} is helpless against its tier")
        if len(foes) > 1 and won > len(foes) / 2:
            wrong.append(f"{me} dominates its tier: {won} of {len(foes)}")
        if len(foes) > 1 and lost == len(foes) and a["stats"]["class"] != "spg":
            wrong.append(f"{me} loses to all of its tier")
    roll = 1 + COMBAT["roll"]
    for a in entries:
        for b in entries:
            top = max(s["damage"] for s in a["stats"]["guns"][0]["shells"]) * roll
            if a["stats"]["tier"] == b["stats"]["tier"] and top >= b["stats"]["hp"]:
                wrong.append(f"{a['stats']['id']} can destroy {b['stats']['id']} with one shell")
    return rows, wrong


DUEL_HEAD = ["Tank", "Tier", "Class", "Shots, front", "Seconds, front", "Shots, side", "Seconds, side", "Won/even/lost"]


def mixed(entries, times):
    """How far apart tiers may be: the lower tank against the higher."""
    rows = []
    for gap in range(0, 5):
        got = {"front": [], "side": []}
        for a in entries:
            for b in entries:
                if a is not b and b["stats"]["tier"] - a["stats"]["tier"] == gap:
                    up, down = (times[p["stats"]["id"], q["stats"]["id"]] for p, q in ((a, b), (b, a)))
                    for k in got:
                        got[k].append((up[k][1], down[k][1]))
        mid = lambda x: sorted(x)[len(x) // 2]
        row = [gap]
        for k in got:
            row += [f"{mid([u for u, _ in got[k]]):.0f}", f"{mid([d for _, d in got[k]]):.0f}"]
        row.append(f"{sum(u > DUEL['helpless'] * 1.5 for u, _ in got['side']) / len(got['side']):.0%}")
        rows.append(row)
    return table(["Tiers apart", "Lower kills higher, front s", "Higher kills lower, front s", "Lower kills higher, side s", "Higher kills lower, side s", "Lower cannot hurt the side"], rows)


# --- tables of the document ---------------------------------------------------

def by_tier(row):
    return table(["Tier", *T["classes"]], [[t] + [row(t, c) for c in T["classes"]] for t in range(1, 11)])


def range_table(stat, digits=0, scale=1.0):
    def row(tier, cls):
        lo, _, hi = span(stat, cls, tier)
        return f"{lo * scale:.{digits}f} to {hi * scale:.{digits}f}"
    return by_tier(row)


def armour_table(face):
    pen = T["tiers"]["pen"]
    return by_tier(lambda t, c: " to ".join(f"{pen[t - 1] * x:.0f}" for x in T["classes"][c][face]))


def calibre_table():
    """Calibres whose shell lands inside the damage range after fitting."""
    def row(tier, cls):
        lo, mid, hi = span("alpha", cls, tier)
        raw = [mid * (x / mid) ** (1 / FIT["alpha"]) for x in (lo, hi)]
        return " to ".join(f"{88 * (x / PHYS['alpha']['at_88']) ** (1 / PHYS['alpha']['power']):.0f}" for x in raw)
    return by_tier(row)


def reload_table():
    def row(tier, cls):
        a, d = span("alpha", cls, tier), span("dpm", cls, tier)
        return f"{a[0] * 60 / d[1]:.0f} to {a[2] * 60 / d[1]:.0f}"
    return by_tier(row)


def module_table():
    kinds = [k for k in T["modules"] if k not in ("about", "track-r")]
    rows = [[t] + [f"{T['tiers']['alpha'][t - 1] * T['modules'][k]:.0f}" for k in kinds] for t in range(1, 11)]
    return table(["Tier", *(k.replace("track-l", "each track") for k in kinds)], rows)


NAMES = [("mass_t", "Mass, t", 1), ("hp", "Health", 0), ("pen", "Penetration at 100 m, mm", 0), ("alpha", "Damage per shot", 0),
         ("dpm", "Damage per minute", 0), ("kw_per_t", "Power, kW/t", 1), ("speed", "Top speed, km/h", 0),
         ("view", "View range, m", 0), ("hull_turn", "Hull turning, °/s", 0), ("turret_turn", "Turret turning, °/s", 0),
         ("aim_time", "Aim time, s", 1), ("dispersion", "Dispersion, m at 100 m", 2)]


def reference_table():
    return table(["The usual medium tank", *(str(t) for t in range(1, 11))],
                 [[name] + [f"{x:g}" for x in T["tiers"][key]] for key, name, _ in NAMES])


def class_table():
    rows = [[name.split(",")[0]] + [f"{c[key][1]:g} ({c[key][0]:g} to {c[key][2]:g})" for c in T["classes"].values()] for key, name, _ in NAMES]
    rows.append(["Reverse, share of top speed"] + [f"{c['reverse']:g}" for c in T["classes"].values()])
    rows.append(["Module health"] + [f"{c['module_hp']:g}" for c in T["classes"].values()])
    return table(["Times the medium tank", *T["classes"]], rows)


def armour_rules():
    faces = [("front", "Front plates"), ("side", "Side plates"), ("rear", "Rear plates")]
    rows = [[name] + [f"{c[k][0]:g} to {c[k][1]:g}" for c in T["classes"].values()] for k, name in faces]
    rows.append(["Open share of the front"] + [f"{c['open_front'][0]:.0%} to {c['open_front'][1]:.0%}" for c in T["classes"].values()])
    rows.append(["Gun depression, at least"] + [f"{c['depression']}°" for c in T["classes"].values()])
    rows.append(["Budget, points"] + [f"{c['budget'] + RAISE:+d}" for c in T["classes"].values()])
    return table(["", *T["classes"]], rows)


def machine_gun_table():
    guns = {k: v for k, v in T["machine_guns"].items() if k != "about"}
    per_minute = lambda g, k: f"{g[k] * g['burst'] * 60 / g['reload']:.0f}"
    rows = [
        ["Penetration at 100 / 500 m, mm"] + ["{} / {}".format(*g["pen"]) for g in guns.values()],
        ["Damage per shot, second / main gun"] + [f"{g['damage']} / {g['main_damage']}" for g in guns.values()],
        ["Burst, shots x gap s"] + [f"{g['burst']} x {g['gap']}" for g in guns.values()],
        ["Whole cycle as second gun, s"] + [f"{g['reload']:g}" for g in guns.values()],
        ["Damage per minute as second gun"] + [per_minute(g, "damage") for g in guns.values()],
        ["Shell speed, m/s"] + [f"{g['velocity']}" for g in guns.values()],
        ["Dispersion, m at 100 m"] + [f"{g['dispersion']:g}" for g in guns.values()],
        ["Rounds"] + [f"{g['ammo']}" for g in guns.values()]]
    return table(["", "Light, 7.92 mm", "Medium, 7.92 mm", "Heavy, 15 mm"], rows)


def velocity_table(entries):
    """The guns whose real speed stands in the tank's name."""
    known = {"t5-105-mm-shh-14-3-540-lp": 540, "t5-tnh-57-900": 900, "t7-76-2-mm-shh-6-3-900-lp": 900,
             "t7-50-mm-shplk-2-12-1020-lp": 1020, "t8-100-mm-shptk-16-900-tvp": 900, "t8-152-mm-shkh-435-675-tvp": 675}
    rows = []
    for e in entries:
        if e["stats"]["id"] in known:
            g, v = e["tank"]["guns"][0], known[e["stats"]["id"]]
            got = muzzle_velocity(g)
            rows.append([e["tank"]["name"], f"{g['caliber']:g}", f"{g['propellant']:g}", f"{g['barrel']:.2f}", v, f"{got:.0f}", f"{got / v - 1:+.0%}"])
    return table(["Gun", "Calibre", "Propellant, mm", "Barrel, m", "Real m/s", "Formula m/s", "Error"], rows)


def budget_table(entries):
    keys = list(entries[0]["parts"])
    return table(["Tank", "Tier", "Class", *(k.capitalize() for k in keys), "Sum"],
                 [[e["tank"]["name"], e["stats"]["tier"], e["stats"]["class"], *(f"{signed(e['parts'][k])}" for k in keys), f"{signed(e['total'])}"] for e in entries])


def fill_document(entries, times):
    """Put fresh tables between the markers of the document."""
    odd = [[e["tank"]["name"], "; ".join(check_facts(e))] for e in entries if check_facts(e)]
    made = {
        "reference": reference_table(), "classes": class_table(), "armour-rules": armour_rules(),
        "machine-guns": machine_gun_table(), "velocity": velocity_table(entries), "budget": budget_table(entries),
        "roster": roster(entries), "duels": table(DUEL_HEAD, duels(entries, times)[0]), "mixed": mixed(entries, times),
        "outside": table(["Tank", "What the blueprint does differently"], odd) if odd else "None.",
        "calibre": calibre_table(), "reload": reload_table(), "modules": module_table(),
        **{f"range-{k}": range_table(k, d) for k, _, d in NAMES}, **{f"range-{f}": armour_table(f) for f in ("front", "side", "rear")},
    }
    text = DOC.read_text("utf-8")
    for name, body in made.items():
        text, count = re.subn(rf"(<!-- table: {name} -->\n).*?(<!-- end -->)", lambda m: m[1] + body + "\n" + m[2], text, flags=re.S)
        if count != 1:
            print(f"{DOC.name}: {count} places for the table '{name}'")
    DOC.write_text(text, "utf-8", newline="\n")


def main():
    args = sys.argv[1:]
    folder = Path(args[args.index("--tanks") + 1]) if "--tanks" in args else ROOT / "assets/tanks"
    if not (folder / "index.json").exists():
        sys.exit(f"{folder}/index.json is missing: run the tank exporter first")
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        entries = load(folder, pool)
        times = fights(entries, 4 if "--doc" in args or "--mixed" in args else 0, pool)
    if "--check" not in args:
        for e in entries:
            (folder / f"{e['stats']['id']}.stats.json").write_text(json.dumps(e["stats"], indent=1) + "\n", "utf-8", newline="\n")
        if any(e["edits"] for e in entries):
            new = edits.load() | {e["stats"]["id"]: e["edits"] for e in entries}
            edits.FILE.write_text(edits.text(new), "utf-8", newline="\n")
    print(roster(entries))
    print("\nOutside the guidelines (decided by the blueprint):")
    odd = [[e["tank"]["name"], "; ".join(check_facts(e))] for e in entries if check_facts(e)]
    for name, what in odd:
        print(f"  {name}: {what}")
    rows, wrong = duels(entries, times)
    print("\nDuels at", DUEL["range"], "m within a tier\n" + table(DUEL_HEAD, rows))
    if "--mixed" in args:
        print("\nTiers apart\n" + mixed(entries, times))
    print("\nBudget\n" + budget_table(entries))
    if "--doc" in args:
        fill_document(entries, times)
    for w in wrong:
        print("WRONG:", w)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
