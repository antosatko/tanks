"""The running gear of every tank: its wheels, its links and above all what carries them.

Each entry is a tank's own. `seen` says what it follows: `photo` for pictures or drawings
of the vehicle looked at while it was made, `known` for a real vehicle from what is
generally known of it, `fit` for a tank that never was, with what would suit its country,
years and weight. `regear.py` builds them; the makers named in `hang` are in `hangs.py`.
Widths are shares of the belt's width, and other sizes as in `gearparts.py`.
"""

from dataclasses import dataclass, field


@dataclass
class Road:
    """A road wheel or idler: two discs `half` from the belt's middle, or one if it is 0."""
    half: float
    wide: float
    sides: int = 20
    shift: float = 0.0
    teeth: int = 0
    about: dict = field(default_factory=dict)


@dataclass
class Sprocket:
    half: float
    wide: float
    sides: int = 26
    about: dict = field(default_factory=dict)


@dataclass
class Roller:
    half: float = 0.18
    wide: float = 0.16
    sides: int = 12
    rubber: bool = True
    hub: float = 0.45
    holes: int = 0


@dataclass
class Links:
    count: int  # In a metre.
    out: tuple
    inn: tuple
    gap: float = 0.07
    knuckles: int = 7
    colour: tuple = (0.060, 0.055, 0.050)
    rust: float = 0.35


@dataclass
class Gear:
    seen: str
    drive: str
    groups: tuple
    road: Road
    sprocket: Sprocket
    idler: Road
    roller: Roller
    hang: tuple
    links: Links
    perch: str = "arm"
    casing: dict = field(default_factory=dict)
    tension: dict = field(default_factory=dict)
    scraper: bool = False
    odd: dict = field(default_factory=dict)
    ends: bool = False
    keep: bool = False  # Keep the gear the tank was shaped with, and only change wheels and links.
    outside: bool = False  # Old springs stand outside the belt too, and must go.


def R(half, wide, sides=20, shift=0.0, **about):
    return Road(half, wide, sides, shift, 0, about)


def T(teeth, half, wide, sides=24, **about):
    """An idler with teeth, made as a sprocket is."""
    return Road(half, wide, sides, 0.0, teeth, about)


def S(count, half, wide, sides=26, **about):
    return Sprocket(half, wide, sides, {"count": count, **about})


def O(half=0.18, wide=0.16, rubber=True, sides=12, hub=0.45, holes=0):  # noqa: E743
    return Roller(half, wide, sides, rubber, hub, holes)


def H(maker, **about):
    return maker, about


# --- links --------------------------------------------------------------------
# What stands on a link's outer face, then on its inner one.

def skoda_links(n, tall=0.016, holes=0.19, pads=True):
    """Škoda's cast link: one grouser across, two windows for the teeth, two horns."""
    more = (("bar", -0.26, 0.05, 0.40, 0.006),) if pads else ()
    return Links(n, (("bar", 0.05, 0.13, 0.46, tall), *more, ("hole", 0.20, holes, 0.16, 0.055)), (("path", 0.34, 0.11), ("horn", 0.085, 0.30, 0.035, 0.024), ("hole", 0.20, holes, 0.16, 0.055)), 0.07, 7)


def ckd_links(n, tall=0.015):
    """ČKD's link of LT vz. 38: a narrow bar, webs at right angles to it, open corners."""
    return Links(n, (("bar", 0.02, 0.09, 0.47, tall), ("bar", 0.02, 0.36, 0.045, 0.010, 0.27), ("bar", 0.02, 0.36, 0.045, 0.010, -0.27), ("hole", 0.0, 0.14, 0.28, 0.045)), (("path", 0.0, 0.11), ("path", 0.36, 0.08), ("horn", 0.17, 0.26, 0.03, 0.022)), 0.075, 9)


def small_links(n, tall=0.012, spud=True):
    """The little malleable links of tankettes and carriers."""
    return Links(n, (("bar", 0.0, 0.20, 0.47, tall), ("bar", 0.0, 0.34, 0.05, tall * 0.8, 0.30), ("bar", 0.0, 0.34, 0.05, tall * 0.8, -0.30), ("hole", 0.02, 0.17, 0.30, 0.06)) if spud else (("bar", 0.0, 0.30, 0.44, tall * 0.7), ("hole", 0.0, 0.20, 0.22, 0.07)), (("path", 0.33, 0.12), ("horn", 0.09, 0.32, 0.04, 0.018)), 0.11, 5)


def vickers_links(n):
    """The six-ton tank's: a broad web with a spud at each end and windows in the middle."""
    return Links(n, (("bar", 0.06, 0.16, 0.30, 0.012), ("bar", 0.06, 0.30, 0.10, 0.017, 0.37), ("bar", 0.06, 0.30, 0.10, 0.017, -0.37), ("hole", 0.0, 0.16, 0.26, 0.05)), (("path", 0.34, 0.12), ("horn", 0.0, 0.32, 0.05, 0.026)), 0.08, 7)


def german_links(n, bars=3, ice=False, horn=True):
    """Kgs. 61 and its kind: a centre horn, windows beside it and low cross bars."""
    out = [("bar", 0.24, 0.07, 0.48, 0.014), ("bar", -0.22, 0.05, 0.48, 0.009), ("hole", 0.0, 0.17, 0.12, 0.085), ("bar", 0.0, 0.10, 0.10, 0.011, 0.37), ("bar", 0.0, 0.10, 0.10, 0.011, -0.37)]
    if ice:
        out.append(("slant", 0.06, 0.5, 0.008, 0.46))
    return Links(n, tuple(out[: 3 + bars]), (("path", 0.32, 0.13), ("hole", 0.0, 0.17, 0.12, 0.085), ("horn", 0.0, 0.34, 0.055, 0.032)), 0.07, 11)


def panther_links(n, chevron=True):
    """Broad links with chevrons, as on the Panther."""
    out = (("chevron", 0.055, 0.55, 0.013, 0.48), ("bar", 0.30, 0.07, 0.48, 0.016), ("bar", -0.30, 0.04, 0.48, 0.008)) if chevron else (("bar", 0.28, 0.07, 0.48, 0.016), ("bar", -0.05, 0.05, 0.48, 0.010), ("bar", -0.30, 0.04, 0.48, 0.008))
    return Links(n, (*out, ("hole", 0.02, 0.20, 0.13, 0.04)), (("path", 0.28, 0.14), ("horn", 0.10, 0.28, 0.03, 0.03)), 0.06, 13)


def rubber_links(n, chevron=False, wide=0.36, steel=False):
    """American links: a block on two pins, connectors at both edges."""
    out = [("rim", 0.13, 0.085, 0.016, 0.5), ("rim", 0.13, 0.085, 0.016, -0.5)]
    if steel:
        out = [("bar", 0.0, 0.36, wide, 0.004), ("chevron", 0.10, 0.9, 0.013, wide), *out]
    elif chevron:
        out = [("pad", 0.0, 0.40, wide, 0.006), ("chevron", 0.12, 0.9, 0.012, wide), *out]
    else:
        out = [("pad", 0.0, 0.40, wide, 0.014), *out]
    return Links(n, tuple(out), (("pad", 0.0, 0.40, 0.17, 0.006, 0.22), ("pad", 0.0, 0.40, 0.17, 0.006, -0.22), ("rim", 0.13, 0.085, 0.014, 0.5), ("rim", 0.13, 0.085, 0.014, -0.5), ("horn", 0.44, 0.24, 0.05, 0.028)), 0.10, 0, (0.055, 0.052, 0.050), 0.2)


def centre_links(n, pads=2, chevron=False, rubber=True):
    """Later links: two pins, a horn in the middle, and pads that can be changed."""
    what = "pad" if rubber else "bar"
    out = [(what, 0.0, 0.30, 0.42 / pads - 0.02, 0.015, a) for a in ((-0.235, 0.235) if pads == 2 else (0.0,))]
    if chevron:
        out = [("chevron", 0.10, 0.8, 0.014, 0.44), ("bar", 0.0, 0.38, 0.45, 0.004)]
    return Links(n, (*out, ("rim", 0.12, 0.055, 0.014, 0.5), ("rim", 0.12, 0.055, 0.014, -0.5), ("bar", 0.5, 0.08, 0.06, 0.012), ("bar", -0.5, 0.08, 0.06, 0.012)), (("pad", 0.0, 0.38, 0.15, 0.006, 0.26), ("pad", 0.0, 0.38, 0.15, 0.006, -0.26), ("horn", 0.0, 0.26, 0.05, 0.034), ("rim", 0.12, 0.055, 0.012, 0.5), ("rim", 0.12, 0.055, 0.012, -0.5)), 0.08, 0, (0.056, 0.053, 0.050), 0.22)


def omsh_links(n, rib=True):
    """The T-55's: a flat cast link with low webs, joined by dry pins."""
    return Links(n, (("bar", 0.20, 0.07, 0.49, 0.013), ("bar", -0.16, 0.05, 0.34, 0.009), *((("bar", 0.0, 0.34, 0.035, 0.011, 0.22), ("bar", 0.0, 0.34, 0.035, 0.011, -0.22)) if rib else ()), ("hole", 0.0, 0.42, 0.16, 0.035)), (("path", 0.25, 0.15), ("horn", 0.0, 0.34, 0.055, 0.034), ("hole", 0.0, 0.42, 0.16, 0.035)), 0.065, 11)


def flat_links(n, split=True):
    """Soviet stamped plates: every other link has a horn, all a ridge at each joint."""
    return Links(n, (("bar", 0.36, 0.06, 0.49, 0.013), ("bar", -0.36, 0.05, 0.49, 0.010), ("even-bar", 0.0, 0.06, 0.30, 0.007), *((("odd-slant", 0.05, 0.35, 0.007, 0.42),) if split else ())), (("path", 0.27, 0.15), ("even-horn", 0.0, 0.38, 0.06, 0.040)), 0.05, 7)


def plate_links(n, edge=0.022):
    """Plates riveted on a forged link, a grouser along one edge: the Renault FT's kind."""
    return Links(n, (("bar", 0.33, 0.06, 0.49, edge), ("bar", 0.0, 0.26, 0.48, 0.004), ("bar", -0.05, 0.05, 0.05, 0.008, 0.18), ("bar", -0.05, 0.05, 0.05, 0.008, -0.18), ("bar", -0.05, 0.05, 0.05, 0.008, 0.36), ("bar", -0.05, 0.05, 0.05, 0.008, -0.36)), (("path", 0.15, 0.05), ("horn", 0.15, 0.44, 0.045, 0.022), ("bar", 0.0, 0.30, 0.46, 0.004)), 0.05, 0, (0.065, 0.058, 0.050), 0.45)


def swiss_links(n):
    """Cast steel with a diamond of webs, for snow and rock."""
    return Links(n, (("chevron", 0.07, 0.7, 0.012, 0.48), ("bar", 0.32, 0.06, 0.48, 0.015), ("rim", 0.30, 0.05, 0.012), ("hole", -0.10, 0.28, 0.12, 0.05)), (("path", 0.26, 0.15), ("horn", 0.0, 0.32, 0.055, 0.032)), 0.07, 9)


# --- wheels that whole families share -----------------------------------------

def skoda_road(sides=18, **more):
    return R(0.25, 0.20, sides, **{"tyre": 0.20, "face": ((0.74, 0.55), (0.42, 0.30)), "hub": 0.26, "out": 1.0, "bolts": (6, 0.50, 0.008), **more})


def ckd_road(sides=26, wide=0.34, **more):
    return R(0.0, wide, sides, **{"tyre": 0.13, "split": True, "face": ((0.79, 0.62), (0.70, 0.45), (0.34, 0.34)), "hub": 0.22, "out": 1.12, "nuts": (12, 0.80, 0.012), "bolts": (6, 0.14, 0.009), **more})


def ckd_sprocket(teeth=19, **more):
    return S(teeth, 0.28, 0.06, **{"holes": (8, 0.10, 0.56), "bolts": (12, 0.80, 0.011), "hub": 0.27, **more})


def ckd_idler(**more):
    return R(0.24, 0.14, 22, **{"tyre": 0.0, "holes": (8, 0.11, 0.60), "face": ((0.84, 0.5), (0.36, 0.3)), "hub": 0.22, "out": 1.15, **more})


def dish(half=0.235, wide=0.20, sides=22, **more):
    """A pair of pressed wheels of the forties and later."""
    return R(half, wide, sides, **{"tyre": 0.13, "face": ((0.80, 0.50), (0.44, 0.34)), "hub": 0.25, "out": 1.0, "bolts": (8, 0.33, 0.012), **more})


def gearcase(style="long", **more):
    return {"style": style, **more}


CRANK, DISC, FORK, RAM, SPRING, TRAIL = ({"style": s} for s in ("crank", "disc", "fork", "ram", "spring", "trail"))
DRUM, LONG = {"style": "drum"}, {"style": "long"}


def leafy(seen, drive="front", road=None, sprocket=None, idler=None, links=None, hang=None, **more):
    """ČKD's four large wheels in two pairs."""
    return Gear(seen, drive, more.pop("groups", (2, 2)), road or ckd_road(), sprocket or ckd_sprocket(), idler or ckd_idler(), more.pop("roller", O(0.17, 0.15)), hang or (H("ckd"),), links or ckd_links(10), **{"casing": DRUM, "tension": CRANK, **more})


def barred(seen, count, road, sprocket, idler, links, hang=None, **more):
    """Every wheel on an arm of its own."""
    return Gear(seen, more.pop("drive", "rear"), more.pop("groups", ()), road, sprocket, idler, more.pop("roller", O()), hang or (H("torsion"),), links, **{"casing": LONG, "tension": DISC, **more})


GEARS = {}


# --- tier 1 -------------------------------------------------------------------

KH = dict(tyre=0.16, face=((0.78, 0.5), (0.4, 0.4)), hub=0.28, out=1.1)
GEARS |= {
    # PZInż. 140: pairs of wheels on cranks towards each other, torsion bars and dampers.
    "t1-4tp": Gear("photo", "front", (2, 2), R(0.0, 0.36, 22, tyre=0.15, face=((0.79, 0.45), (0.62, 0.20), (0.36, 0.55)), hub=0.30, out=1.1, holes=(6, 0.075, 0.62), bolts=(6, 0.18, 0.009)), S(20, 0.22, 0.06, 24, holes=(8, 0.09, 0.56), hub=0.28), R(0.0, 0.34, 20, tyre=0.13, face=((0.80, 0.5), (0.36, 0.3)), hub=0.26, spoke=(10, 0.05), lip=0.05), O(0.0, 0.26), (), small_links(13, 0.013), casing=DRUM, tension=CRANK, keep=True),
    # Praga's R-1: pairs on flat leaf springs, a big open sprocket low in front.
    "t1-ah-iv-r1": leafy("photo", road=ckd_road(24, 0.30, nuts=(8, 0.80, 0.011), face=((0.79, 0.55), (0.66, 0.35), (0.30, 0.42)), hub=0.20), sprocket=S(21, 0.25, 0.055, 24, style="open", spoke=(6, 0.075), hub=0.26), idler=R(0.0, 0.36, 20, tyre=0.0, spoke=(6, 0.07), lip=0.07, hub=0.2), links=ckd_links(12, 0.012), hang=(H("ckd", count=8, rise=0.50, big=0.9),), roller=O(0.0, 0.22)),
    # Kolohousenka: three wheels on a rocker under a coil spring, twice, in a frame.
    "t1-lt-vz-25": Gear("known", "rear", (3, 3), R(0.14, 0.16, 16, **KH), S(15, 0.20, 0.08, 28, style="open", spoke=(8, 0.055), hub=0.20, ring_=0.86), R(0.0, 0.66, 26, tyre=0.0, spoke=(8, 0.055), lip=0.055, hub=0.18), O(0.16, 0.16, False), (), plate_links(8, 0.014), perch="fork", casing=DRUM, tension=FORK, keep=True),
    "t1-praga-mt-vz-27": Gear("known", "rear", (3, 3), R(0.14, 0.16, 16, **KH | {"bolts": (5, 0.50, 0.008)}), S(17, 0.20, 0.08, 28, holes=(10, 0.07, 0.62), hub=0.24, ring_=0.84, bolts=(10, 0.44, 0.011)), R(0.0, 0.66, 26, tyre=0.0, spoke=(12, 0.045), lip=0.05, hub=0.2), O(0.16, 0.16, False), (), plate_links(8, 0.014), perch="stub", casing=DRUM, tension=FORK, keep=True),
    # The coil at the front of the beam keeps the upper run tight; the idler is of wood and steel.
    "t1-renault-ft": Gear("known", "rear", (), R(0.0, 0.36, 16, tyre=0.0, face=((0.86, 0.75), (0.5, 0.5)), hub=0.34, out=1.0), S(15, 0.14, 0.09, 24, holes=(6, 0.13, 0.52), hub=0.26, rims=2), R(0.0, 0.34, 28, tyre=0.06, steel=True, spoke=(7, 0.085), lip=0.07, hub=0.24), O(0.10, 0.16, False), (), plate_links(4, 0.026), perch="none", casing=DRUM, tension=FORK, scraper=True, keep=True),
    # The belt slides back on an ash beam with a steel strip; 30 teeth; a sprung idler.
    "t1-tancik-vz-33": Gear("photo", "front", (2, 2), R(0.0, 0.50, 18, tyre=0.20, face=((0.74, 0.5), (0.4, 0.35)), hub=0.30, out=1.1, bolts=(6, 0.52, 0.007)), S(30, 0.0, 0.18, 26, rims=1, style="open", spoke=(6, 0.08), hub=0.28), R(0.0, 0.40, 18, tyre=0.0, holes=(5, 0.14, 0.58), face=((0.84, 0.5), (0.36, 0.3))), None, (H("carden", count=7),), small_links(23, 0.008, False), perch="", casing=DRUM, tension=SPRING, outside=True),
    "t1-tks": Gear("known", "front", (2, 2), R(0.0, 0.52, 18, tyre=0.18, face=((0.76, 0.45), (0.45, 0.55)), hub=0.32, out=1.15, webs=(6,)), S(20, 0.0, 0.18, 26, rims=1, holes=(6, 0.14, 0.56), hub=0.26, bolts=(6, 0.34, 0.010)), R(0.0, 0.46, 20, tyre=0.14, spoke=(5, 0.10), hub=0.24), O(0.0, 0.34), (), small_links(22, 0.010), perch="arm", casing=DRUM, tension=SPRING, keep=True),
}


# --- tier 2 -------------------------------------------------------------------

VICKERS = dict(tyre=0.20, face=((0.72, 0.6), (0.46, 0.3)), hub=0.30, out=1.0)
GEARS |= {
    # Straussler's tanks: pairs on leaf springs, wheels dished deep.
    "t2-35m-istvan": Gear("fit", "rear", (2, 2, 2), R(0.0, 0.42, 20, tyre=0.16, split=True, face=((0.77, 0.5), (0.36, 0.25)), hub=0.26, holes=(6, 0.09, 0.56), out=1.1), S(18, 0.24, 0.06, 24, holes=(6, 0.12, 0.54), hub=0.28), R(0.0, 0.40, 22, tyre=0.0, spoke=(6, 0.09), hub=0.24), O(0.0, 0.26), (), skoda_links(10), casing=DRUM, tension=FORK, keep=True),
    "t2-7tp": Gear("known", "front", (4, 4), R(0.25, 0.22, 18, **VICKERS | {"bolts": (5, 0.56, 0.007)}), S(18, 0.24, 0.07, 24, style="open", spoke=(8, 0.07), hub=0.30), R(0.24, 0.20, 20, tyre=0.14, spoke=(6, 0.10), hub=0.28), O(0.20, 0.18), (H("vickers", count=9, curved=False),), vickers_links(11), perch="arm", casing=DRUM, tension=CRANK),
    # STZ-3's gear: bell cranks that squeeze coils lying between them.
    "t2-khtz-16": Gear("known", "rear", (2, 2), R(0.22, 0.20, 18, tyre=0.0, face=((0.84, 0.7), (0.5, 0.4)), hub=0.34, out=1.1, webs=(6,)), S(13, 0.0, 0.16, 24, rims=1, style="open", spoke=(6, 0.085), hub=0.26), R(0.0, 0.36, 24, tyre=0.0, spoke=(6, 0.075), lip=0.07, hub=0.22), O(0.0, 0.40, False), (H("horstmann", coils=2, size=0.17, peak=1.55, turns=7),), plate_links(6, 0.022), perch="stub", casing=DRUM, tension=SPRING),
    "t2-kosmaj": Gear("fit", "front", (2, 2, 2), skoda_road(18, face=((0.74, 0.4), (0.44, 0.4))), S(22, 0.25, 0.06, 26, holes=(12, 0.06, 0.66), hub=0.40, out=0.2, dish=0.25), R(0.24, 0.18, 22, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.3), O(0.18, 0.16), (H("pair", count=8, peak=2.9, low=0.25),), skoda_links(11), perch="arm", casing=DRUM, tension=CRANK),
    # 1924: coils in the open, nothing covered.
    "t2-lt-vz-24": Gear("fit", "front", (2, 2, 2), R(0.16, 0.16, 16, **KH), S(18, 0.22, 0.07, 26, style="open", spoke=(7, 0.065), hub=0.24), R(0.0, 0.40, 24, tyre=0.0, spoke=(7, 0.06), hub=0.2), O(0.16, 0.16, False), (), plate_links(8, 0.016), perch="fork", casing=DRUM, tension=FORK, keep=True),
    # Two bogies with sloping springs, tied by a bar, and a jockey wheel behind the idler.
    "t2-lt-vz-35": Gear("photo", "rear", (4, 4), skoda_road(), S(19, 0.26, 0.06, 26, bolts=(12, 0.72, 0.014), hub=0.24, dish=0.18, ring_=0.86), R(0.25, 0.14, 26, tyre=0.0, face=((0.90, 0.75), (0.40, 0.55)), hub=0.22, nuts=(12, 0.72, 0.013), out=1.3), O(0.18, 0.16), (H("skoda", rise=3.6, count=10), H("joined", rise=3.6), H("jockey", at=0.50, r=0.15)), skoda_links(10), perch="arm", casing=DRUM, tension=CRANK, scraper=True),
    "t2-ltl": leafy("photo", road=ckd_road(26, 0.32, nuts=(10, 0.80, 0.011)), sprocket=ckd_sprocket(19, holes=(8, 0.085, 0.56)), idler=ckd_idler(holes=(6, 0.14, 0.58)), hang=(H("ckd", count=10, rise=0.55),), links=ckd_links(10, 0.013)),
    "t2-praga-mt-vz-30": Gear("known", "rear", (3, 3), R(0.14, 0.16, 16, **KH | {"webs": (5,)}), S(17, 0.20, 0.08, 28, holes=(8, 0.10, 0.58), hub=0.30, ring_=0.84), R(0.0, 0.66, 26, tyre=0.08, spoke=(10, 0.05), hub=0.2), O(0.16, 0.16, True), (), plate_links(8, 0.014), perch="arm", casing=DRUM, tension=CRANK, keep=True),
    "t2-skoda-mu-6-iii": Gear("photo", "front", (2, 2, 2), skoda_road(16, tyre=0.18, hub=0.30), S(24, 0.0, 0.16, 28, rims=1, holes=(8, 0.085, 0.60), hub=0.30), R(0.0, 0.46, 18, tyre=0.16, spoke=(6, 0.10), hub=0.26), O(0.0, 0.34), (H("pair", count=7, peak=2.2, low=0.22), H("girder", at="mid", low=1.95, high=2.5, front=0.6, rear=0.6, stays=4, thick=0.05)), small_links(18, 0.010), perch="arm", casing=DRUM, tension=SPRING),
    # T-32: a great sprocket with a ring of bolts, leaf springs from hub to hub, and a last
    # pair on struts.
    "t2-skoda-s-i-d": Gear("photo", "front", (2, 2, 2), R(0.22, 0.20, 18, tyre=0.16, face=((0.78, 0.5), (0.44, 0.35)), hub=0.26, out=1.1, holes=(5, 0.07, 0.60)), S(26, 0.24, 0.07, 30, bolts=(12, 0.86, 0.018), ring_=0.90, dish=0.15, hub=0.22, holes=None), R(0.0, 0.42, 22, tyre=0.10, face=((0.82, 0.4), (0.34, 0.3)), holes=(9, 0.10, 0.66), hub=0.3), O(0.0, 0.34, True, 12, 0.4, 5), (H("pair", only=(0, 1), count=6, peak=3.1, low=0.10), H("pair", only=(2,), count=6, peak=2.7, low=0.10, strut=True)), small_links(14, 0.013), perch="stub", casing=DRUM, tension=CRANK),
    # T-24's line: upright springs in tubes, a pair of wheels and a roller to each.
    "t2-t-12": Gear("known", "rear", (2, 2, 2, 2), R(0.20, 0.18, 18, tyre=0.18, face=((0.74, 0.6), (0.42, 0.3)), hub=0.30), S(17, 0.20, 0.07, 26, style="open", spoke=(6, 0.085), hub=0.28), R(0.18, 0.14, 24, tyre=0.0, spoke=(8, 0.06), hub=0.24), O(0.18, 0.16), (H("candles", peak=4.2, size=0.50),), flat_links(6), perch="arm", casing=DRUM, tension=FORK),
    "t2-tnh": leafy("photo", road=ckd_road(26, 0.33, nuts=(12, 0.80, 0.011), face=((0.79, 0.60), (0.62, 0.35), (0.32, 0.36))), sprocket=ckd_sprocket(19, holes=(6, 0.12, 0.54)), idler=ckd_idler(holes=(8, 0.10, 0.62)), hang=(H("ckd", count=12, rise=0.52),), links=ckd_links(10)),
    "t2-verdeja-no-1": Gear("photo", "front", (4, 4), R(0.25, 0.22, 16, **VICKERS | {"tyre": 0.18}), S(20, 0.25, 0.07, 26, holes=(8, 0.09, 0.58), hub=0.30), R(0.24, 0.18, 22, tyre=0.0, holes=(8, 0.11, 0.60), hub=0.24), O(0.20, 0.18), (H("vickers", count=7, rise=2.3, curved=True), H("joined", rise=2.35)), small_links(12, 0.012), perch="arm", casing=DRUM, tension=CRANK),
    # Two bogies of four; the wheels' rockers outside, quarter bows over them.
    "t2-vickers-mk-e": Gear("photo", "front", (4, 4), R(0.25, 0.24, 18, **VICKERS), S(18, 0.26, 0.08, 24, style="open", spoke=(9, 0.065), hub=0.32, out=0.5), R(0.25, 0.22, 20, tyre=0.12, spoke=(9, 0.07), hub=0.28), O(0.22, 0.20, True, 12), (H("vickers", count=8, curved=True, rise=3.4),), vickers_links(11), perch="arm", casing=DRUM, tension=CRANK),
}


# --- tier 3 -------------------------------------------------------------------

AMERICAN = R(0.0, 0.50, 20, tyre=0.14, spoke=(5, 0.13, 0.05), lip=0.07, hub=0.26, out=1.15, bolts=(5, 0.16, 0.010))
HETZER = dict(tyre=0.12, split=True, face=((0.80, 0.62), (0.72, 0.42), (0.32, 0.36)), hub=0.21, out=1.15)
GEARS |= {
    "t3-37m-hunyadi": Gear("fit", "rear", (2, 2, 2), R(0.0, 0.42, 20, tyre=0.15, face=((0.78, 0.55), (0.60, 0.30), (0.34, 0.4)), hub=0.26, nuts=(8, 0.79, 0.010), out=1.1), S(20, 0.24, 0.06, 24, holes=(8, 0.08, 0.60), hub=0.34), R(0.22, 0.16, 22, tyre=0.0, holes=(6, 0.13, 0.58), hub=0.26), O(0.0, 0.28), (), skoda_links(10, 0.014), casing=DRUM, tension=CRANK, keep=True),
    "t3-gazi": Gear("fit", "rear", (4, 4), R(0.22, 0.18, 18, **VICKERS | {"webs": (6,)}), S(17, 0.22, 0.06, 26, holes=(6, 0.13, 0.54), hub=0.30), R(0.22, 0.14, 22, tyre=0.12, spoke=(6, 0.09), hub=0.24), O(0.18, 0.15), (H("vickers", count=8, curved=False, rise=3.6), H("joined", rise=3.7)), vickers_links(10), perch="arm", casing=DRUM, tension=FORK),
    # The test carriages of this class rode on Christie's cranks with coils outside.
    "t3-gmc-m67": Gear("known", "front", (), R(0.0, 0.46, 20, tyre=0.14, holes=(5, 0.11, 0.56, 1.4), face=((0.80, 0.45), (0.36, 0.3)), hub=0.26, out=1.1, bolts=(6, 0.18, 0.010)), S(14, 0.42, 0.06, 24, holes=(8, 0.10, 0.56), hub=0.30, dish=0.20), R(0.0, 0.46, 22, tyre=0.12, spoke=(6, 0.11), hub=0.24), O(0.0, 0.50), (H("christie", spring=True, slot=False, lead=1.0),), rubber_links(7), perch="arm", casing=DRUM, tension=TRAIL),
    "t3-lt-10": Gear("fit", "front", (), R(0.0, 0.46, 22, tyre=0.15, face=((0.79, 0.4), (0.40, 0.45)), hub=0.28, webs=(6,), out=1.1), S(22, 0.0, 0.14, 26, rims=1, holes=(6, 0.14, 0.54), hub=0.26), R(0.0, 0.42, 20, tyre=0.14, holes=(5, 0.13, 0.56), hub=0.26), O(0.0, 0.34), (H("torsion", lead=1.0, size=0.16, lever=True),), small_links(13, 0.012), casing=DRUM, tension=CRANK),
    # 775 mm wheels with split tyres, 14 leaves, 19 teeth, two rollers.
    "t3-lt-vz-38": leafy("photo", sprocket=ckd_sprocket(19), hang=(H("ckd", count=14, rise=0.46),)),
    # Three pairs, each under two packs of springs.
    "t3-lt-vz-28": Gear("fit", "front", (2, 2, 2), R(0.16, 0.16, 16, tyre=0.18, hub=0.3), S(20, 0.22, 0.065, 26, holes=(7, 0.11, 0.56), hub=0.28), R(0.0, 0.40, 24, tyre=0.08, spoke=(6, 0.085), hub=0.22), O(0.16, 0.16), (), skoda_links(9, 0.014, pads=False), perch="arm", casing=DRUM, tension=FORK, keep=True),
    "t3-m5-stuart": Gear("known", "front", (2, 2), AMERICAN, S(14, 0.44, 0.06, 24, holes=(7, 0.11, 0.56), hub=0.32, dish=0.22, bolts=(14, 0.80, 0.011)), R(0.0, 0.48, 24, tyre=0.12, spoke=(6, 0.11, 0.04), lip=0.06, hub=0.22), O(0.0, 0.56, True, 12, 0.5), (H("volutes", peak=2.45, skid=False),), rubber_links(7), perch="arm", casing=DRUM, tension=TRAIL, outside=True),
    "t3-postolka": leafy("fit", road=ckd_road(22, 0.40, nuts=(8, 0.79, 0.010), holes=(6, 0.07, 0.56)), sprocket=S(22, 0.24, 0.06, 24, holes=(10, 0.07, 0.62), hub=0.34), idler=R(0.0, 0.40, 20, tyre=0.0, holes=(6, 0.13, 0.58)), links=ckd_links(12, 0.012), hang=(H("ckd", count=7, rise=0.60, damper=True),), roller=O(0.0, 0.30)),
    # A beam with rows of bolts stands before the bogies and carries the rollers.
    "t3-praga-tt-vz-32-ii": Gear("fit", "rear", (4, 4), skoda_road(16, tyre=0.18), S(26, 0.24, 0.055, 28, holes=(10, 0.085, 0.62), hub=0.30), R(0.0, 0.40, 24, tyre=0.0, spoke=(8, 0.06), hub=0.22), O(0.18, 0.15, False), (H("skoda", arch=True, count=10, rise=3.0),), skoda_links(9), perch="arm", casing=DRUM, tension=FORK, keep=True),
    "t3-pz-39-mod-1941": leafy("photo", road=ckd_road(26, 0.32, nuts=(12, 0.80, 0.010), holes=(4, 0.05, 0.54)), sprocket=ckd_sprocket(19, holes=(8, 0.10, 0.58), hub=0.32), idler=ckd_idler(holes=(8, 0.10, 0.60)), links=ckd_links(10, 0.018), hang=(H("ckd", count=11, rise=0.55),)),
    "t3-pzkpfw-38t-ausf-g": leafy("photo", road=ckd_road(28, 0.34, nuts=(12, 0.80, 0.013)), sprocket=ckd_sprocket(19, bolts=(12, 0.78, 0.012)), hang=(H("ckd", count=14, rise=0.44),), idler=ckd_idler(holes=(8, 0.12, 0.62))),
    "t3-shh-vz-34": Gear("photo", "front", (2, 2), R(0.0, 0.50, 18, tyre=0.20, face=((0.74, 0.5), (0.4, 0.35)), hub=0.30, out=1.1, webs=(5,)), S(30, 0.0, 0.18, 26, rims=1, holes=(6, 0.14, 0.56), hub=0.28), R(0.0, 0.40, 18, tyre=0.0, spoke=(5, 0.10), hub=0.26), None, (H("carden", count=9),), small_links(23, 0.008, False), perch="", casing=DRUM, tension=SPRING, outside=True),
    "t3-shptk-vz-34": Gear("photo", "rear", (4, 4), skoda_road(face=((0.74, 0.5), (0.46, 0.45)), bolts=(5, 0.54, 0.008)), S(19, 0.26, 0.06, 26, holes=(8, 0.065, 0.50), bolts=(12, 0.74, 0.013), hub=0.24, dish=0.22, ring_=0.86), R(0.25, 0.14, 26, tyre=0.0, face=((0.88, 0.7), (0.40, 0.5)), hub=0.22, holes=(8, 0.07, 0.58), out=1.3), O(0.18, 0.16), (H("skoda", rise=3.6, count=11, armour=False), H("joined", rise=3.6, thick=0.03), H("jockey", at=0.50, r=0.15)), skoda_links(10, 0.018), perch="arm", casing=DRUM, tension=CRANK, scraper=True),
    "t3-skoda-mt-vz-36": Gear("fit", "front", (2, 2), skoda_road(18, tyre=0.17, holes=(5, 0.08, 0.56)), S(22, 0.24, 0.07, 26, style="open", spoke=(6, 0.08), hub=0.28), R(0.0, 0.42, 22, tyre=0.12, spoke=(6, 0.09), hub=0.24), O(0.0, 0.32), (H("pair", count=8, peak=2.3, low=0.35),), small_links(14, 0.012), perch="stub", casing=DRUM, tension=SPRING),
    # Šk. Š-III: LT vz. 35's gear a size larger, with long bows.
    "t3-skoda-s-iii": Gear("photo", "rear", (4, 4), skoda_road(18, tyre=0.18), S(21, 0.26, 0.055, 28, bolts=(14, 0.74, 0.015), hub=0.26, dish=0.2, ring_=0.86), R(0.26, 0.12, 28, tyre=0.0, face=((0.88, 0.7), (0.4, 0.5)), nuts=(12, 0.70, 0.014), hub=0.24, out=1.3), O(0.18, 0.15), (H("skoda", arch=True, count=12, rise=3.5), H("joined", rise=3.5), H("jockey", at=0.62, r=0.14)), skoda_links(9, 0.018), perch="arm", casing=DRUM, tension=CRANK, scraper=True),
    "t3-verdeja-no-2": Gear("known", "rear", (4, 4), R(0.25, 0.22, 16, **VICKERS | {"holes": (5, 0.07, 0.56)}), S(20, 0.25, 0.07, 26, style="open", spoke=(8, 0.07), hub=0.32), R(0.24, 0.18, 22, tyre=0.0, spoke=(6, 0.09), hub=0.24), O(0.20, 0.18), (H("vickers", count=8, rise=2.5, curved=True),), small_links(12, 0.012), perch="arm", casing=DRUM, tension=CRANK),
}


# --- tier 4 -------------------------------------------------------------------

V8H = dict(tyre=0.16, face=((0.78, 0.6), (0.44, 0.35)), hub=0.28, out=1.05)
GEARS |= {
    # Hetzer's wheels are larger than LT vz. 38's: first with 32 bolts, then with rivets.
    "t4-bergepanzer-38t": leafy("known", road=R(0.0, 0.36, 28, **HETZER | {"nuts": (16, 0.80, 0.012)}), sprocket=ckd_sprocket(19, holes=(8, 0.10, 0.58), bolts=(12, 0.78, 0.012)), idler=ckd_idler(holes=(6, 0.14, 0.60)), links=ckd_links(10, 0.017), hang=(H("ckd", count=16, rise=0.42, deep=0.06),)),
    "t4-beskid": Gear("fit", "front", (4, 4), skoda_road(16, face=((0.76, 0.5), (0.42, 0.3)), webs=(5,)), S(22, 0.25, 0.055, 28, holes=(10, 0.07, 0.62), hub=0.36), R(0.24, 0.16, 24, tyre=0.0, holes=(8, 0.11, 0.60), hub=0.24), O(0.18, 0.16), (H("skoda", arch=True, count=11, rise=3.1), H("joined", rise=3.1)), skoda_links(9), perch="arm", casing=DRUM, tension=CRANK),
    "t4-bm-38-p": Gear("fit", "rear", (4, 4), R(0.25, 0.20, 16, tyre=0.18, face=((0.76, 0.6), (0.4, 0.3)), hub=0.32, webs=(6,), out=1.1), S(18, 0.24, 0.06, 26, style="open", spoke=(6, 0.09), hub=0.28), R(0.22, 0.16, 20, tyre=0.0, spoke=(6, 0.10), hub=0.26), O(0.18, 0.16), (H("vickers", count=9, rise=2.55, curved=False),), flat_links(7, False), perch="stub", casing=DRUM, tension=FORK),
    "t4-katzchen-38t-3-7cm": leafy("fit", road=R(0.0, 0.36, 26, **HETZER | {"nuts": (12, 0.80, 0.012)}), links=german_links(9, 2), hang=(H("ckd", count=12, rise=0.46, damper=True),), tension=DISC),
    "t4-katzchen-76": leafy("fit", road=R(0.0, 0.36, 28, **HETZER | {"holes": (6, 0.06, 0.52), "nuts": (16, 0.80, 0.010)}), sprocket=S(19, 0.28, 0.06, 26, holes=(10, 0.07, 0.60), hub=0.36), idler=ckd_idler(holes=(5, 0.15, 0.58)), links=german_links(9, 3), hang=(H("ckd", count=14, rise=0.46, damper=True, big=1.2),), tension=DISC),
    "t4-pm-1": leafy("known", road=R(0.0, 0.36, 28, **HETZER | {"nuts": (8, 0.80, 0.014)}), sprocket=ckd_sprocket(19, holes=(8, 0.09, 0.56)), idler=ckd_idler(holes=(4, 0.17, 0.56)), links=ckd_links(10, 0.016), hang=(H("ckd", count=16, rise=0.42, deep=0.06),)),
    # Four pairs of small wheels under long flat springs, a beam to bind them.
    "t4-praga-v-8-h": Gear("photo", "rear", (2, 2, 2, 2), R(0.24, 0.20, 18, **V8H), S(22, 0.26, 0.055, 26, holes=(8, 0.11, 0.58), hub=0.28), R(0.25, 0.14, 24, tyre=0.0, spoke=(8, 0.07), hub=0.24), O(0.18, 0.16), (H("pair", count=8, peak=3.4, low=0.45), H("girder", at="mid", low=2.5, high=3.0, front=-1.0, rear=-1.0, stays=5, thick=0.045)), ckd_links(9), perch="arm", casing=DRUM, tension=CRANK),
    "t4-ptbk": leafy("fit", road=ckd_road(24, 0.34, holes=(5, 0.09, 0.56), nuts=(10, 0.79, 0.010)), sprocket=S(20, 0.27, 0.06, 26, holes=(6, 0.13, 0.55), hub=0.28), idler=ckd_idler(holes=(6, 0.13, 0.58)), links=ckd_links(10, 0.014), hang=(H("ckd", count=9, rise=0.62),)),
    "t4-shh-vz-38": Gear("fit", "front", (2, 2, 2), R(0.16, 0.16, 16, tyre=0.18, holes=(5, 0.075, 0.58)), S(20, 0.22, 0.065, 26, holes=(8, 0.09, 0.58), hub=0.32, bolts=(10, 0.80, 0.013)), R(0.22, 0.14, 24, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.24), O(0.16, 0.16), (), skoda_links(9, 0.016), perch="arm", casing=DRUM, tension=CRANK, keep=True),
    # An armoured beam on posts hides the springs; only the wheels' lower halves show.
    "t4-tatra-t-iii": Gear("photo", "rear", (4, 4), R(0.24, 0.20, 18, tyre=0.18, face=((0.76, 0.6), (0.56, 0.3), (0.38, 0.4)), hub=0.26, nuts=(10, 0.68, 0.007)), S(26, 0.24, 0.055, 30, holes=(10, 0.09, 0.62), hub=0.24), R(0.0, 0.40, 24, tyre=0.0, spoke=(6, 0.085), hub=0.24), O(0.18, 0.15, False, 14, 0.5, 6), (H("skoda", count=9, rise=3.0, cast=False), H("skirt", plate=False, low=0.75, high=3.0, front=3.4, rear=0.6, posts=6, panels=7, nose=0.42)), skoda_links(8, 0.014), perch="fork", casing=DRUM, tension=FORK),
    "t4-tatra-tt-vz-35": Gear("photo", "rear", (4, 4), R(0.24, 0.20, 18, tyre=0.18, face=((0.76, 0.6), (0.56, 0.3), (0.38, 0.4)), hub=0.26, holes=(5, 0.07, 0.58)), S(26, 0.24, 0.055, 30, holes=(8, 0.11, 0.60), hub=0.26), R(0.0, 0.40, 24, tyre=0.06, spoke=(8, 0.07), hub=0.24), O(0.18, 0.15, False, 14, 0.5, 6), (H("skoda", count=10, rise=3.0, cast=False, arch=True), H("skirt", plate=False, low=1.1, high=2.9, front=2.6, rear=0.5, posts=5, panels=5, ports=4, nose=0.34)), skoda_links(8, 0.016), perch="fork", casing=DRUM, tension=FORK),
    "t4-verdeja-75-40": Gear("photo", "front", (4, 4), R(0.25, 0.22, 16, **VICKERS | {"tyre": 0.18, "bolts": (6, 0.52, 0.007)}), S(20, 0.25, 0.07, 26, holes=(10, 0.07, 0.60), hub=0.34), R(0.24, 0.18, 22, tyre=0.0, holes=(6, 0.13, 0.58), hub=0.26), O(0.20, 0.18), (H("vickers", count=9, rise=2.3, curved=True), H("joined", rise=2.3)), small_links(12, 0.013), perch="arm", casing=DRUM, tension=CRANK),
}


# --- tier 5 -------------------------------------------------------------------

P40 = dict(tyre=0.17, face=((0.76, 0.65), (0.5, 0.35)), hub=0.28, out=1.05)
GEARS |= {
    "t5-105-mm-shh-14-3-540-lp": leafy("fit", "rear", road=R(0.22, 0.18, 24, tyre=0.12, face=((0.80, 0.5), (0.38, 0.3)), hub=0.24, holes=(6, 0.09, 0.56), nuts=(12, 0.81, 0.010)), sprocket=S(17, 0.24, 0.055, 26, holes=(8, 0.10, 0.58), hub=0.30), idler=R(0.22, 0.14, 24, tyre=0.0, holes=(6, 0.13, 0.58), hub=0.24), links=skoda_links(8, 0.018), hang=(H("ckd", count=14, rise=0.48, damper=True),), tension=DISC, casing=LONG),
    "t5-avala": Gear("fit", "front", (2, 2, 2, 2), skoda_road(16, face=((0.76, 0.5), (0.44, 0.35)), holes=(5, 0.07, 0.58)), S(22, 0.25, 0.05, 28, holes=(10, 0.08, 0.60), hub=0.34), R(0.24, 0.16, 24, tyre=0.0, spoke=(6, 0.10), hub=0.26), O(0.20, 0.15), (H("pair", count=10, peak=3.1, low=0.25),), skoda_links(8, 0.018), perch="arm", casing=DRUM, tension=CRANK),
    # Of the M4's family: upright volute springs, the later bogie with the skid on top.
    "t5-badger": Gear("fit", "front", (2, 2, 2), R(0.0, 0.54, 20, tyre=0.14, spoke=(5, 0.15, 0.05), lip=0.06, hub=0.28, out=1.1, bolts=(5, 0.17, 0.010)), S(13, 0.42, 0.05, 26, holes=(6, 0.13, 0.57), hub=0.32, dish=0.20, bolts=(13, 0.81, 0.012)), R(0.0, 0.46, 24, tyre=0.0, spoke=(6, 0.12, 0.05), lip=0.07, hub=0.26), O(0.0, 0.54, True, 12, 0.5), (H("volutes", peak=2.5, skid=True),), rubber_links(7), perch="arm", casing=DRUM, tension=RAM),
    # BT-7's gear: Christie's cranks with springs inside, belts of plates.
    "t5-bt-42": Gear("known", "rear", (), R(0.20, 0.30, 26, tyre=0.15, face=((0.80, 0.45), (0.30, 0.25)), hub=0.24, holes=(8, 0.055, 0.44), nuts=(8, 0.72, 0.012), out=0.9), S(13, 0.0, 0.30, 28, rims=1, high=0.02, holes=(6, 0.13, 0.54), hub=0.34, bolts=(6, 0.84, 0.022)), R(0.20, 0.28, 24, tyre=0.0, face=((0.84, 0.5), (0.36, 0.3)), webs=(6,), hub=0.26), O(), (H("christie", lead=0.85, slot=True),), flat_links(6), casing=LONG, tension=CRANK),
    # Loyd's carrier: spoked wheels in pairs, coils between their cranks.
    "t5-cati-90": Gear("photo", "front", (2, 2), R(0.0, 0.50, 20, tyre=0.20, spoke=(5, 0.14, 0.10), lip=0.06, hub=0.28, out=1.1), S(27, 0.0, 0.18, 26, rims=1, holes=(6, 0.12, 0.56), hub=0.30, bolts=(6, 0.36, 0.010)), T(27, 0.0, 0.18, 26, rims=1, holes=(6, 0.12, 0.56), hub=0.30, bolts=(6, 0.36, 0.010)), O(0.0, 0.40), (H("horstmann", coils=1, peak=0.92, size=0.20, turns=7),), small_links(22, 0.010), perch="arm", casing=DRUM, tension=CRANK),
    # Renault's: torsion bars and a row of small twin wheels.
    "t5-char-g1": Gear("photo", "rear", (), R(0.20, 0.18, 16, tyre=0.16, face=((0.76, 0.6), (0.4, 0.3)), hub=0.3), S(19, 0.22, 0.055, 28, holes=(8, 0.09, 0.58), hub=0.32), R(0.20, 0.16, 24, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.26), O(0.18, 0.15, False), (H("torsion", lead=1.2, size=0.24, stops=False, dampers=()),), centre_links(9, 2, False, False), perch="arm", casing=DRUM, tension=FORK, ends=True, keep=True),
    "t5-krahujec": barred("fit", 5, dish(holes=(8, 0.07, 0.54), hub=0.26), S(13, 0.22, 0.06, 26, holes=(6, 0.12, 0.56), hub=0.30), R(0.22, 0.16, 24, tyre=0.0, spoke=(6, 0.09), hub=0.24), centre_links(8, 2)),
    "t5-ptbk-2x": leafy("fit", road=ckd_road(24, 0.36, webs=(6,), nuts=(8, 0.80, 0.011)), sprocket=S(20, 0.27, 0.06, 26, style="open", spoke=(6, 0.09), hub=0.30), idler=ckd_idler(holes=(8, 0.10, 0.62)), links=ckd_links(10, 0.016), hang=(H("ckd", count=11, rise=0.62, damper=True),)),
    # Ausf. D: 38 cm belts, rollers with tyres, open idler of tube.
    "t5-pz-iv-d": Gear("known", "front", (2, 2, 2, 2), R(0.24, 0.21, 20, tyre=0.17, face=((0.78, 0.55), (0.42, 0.45)), hub=0.34, out=1.2, bolts=(6, 0.26, 0.009)), S(20, 0.26, 0.055, 28, holes=(8, 0.12, 0.60), hub=0.34, bolts=(12, 0.84, 0.010), ring_=0.80, out=0.5), R(0.22, 0.10, 26, tyre=0.0, spoke=(7, 0.055), lip=0.045, hub=0.20), O(0.20, 0.18, True, 14), (H("panzer4"),), german_links(8, 2), perch="arm", casing=DRUM, tension=CRANK),
    "t5-shptk-vz-38": leafy("fit", road=ckd_road(26, 0.34, nuts=(12, 0.80, 0.012), face=((0.79, 0.62), (0.58, 0.30), (0.36, 0.4))), sprocket=ckd_sprocket(19, holes=(6, 0.13, 0.56)), idler=ckd_idler(holes=(6, 0.13, 0.60)), hang=(H("ckd", count=15, rise=0.48, damper=False, big=1.15),), links=ckd_links(10, 0.016)),
    "t5-skoda-t-17": leafy("known", "rear", road=R(0.22, 0.18, 24, tyre=0.12, face=((0.80, 0.55), (0.60, 0.35), (0.34, 0.3)), hub=0.24, nuts=(16, 0.81, 0.010)), sprocket=S(17, 0.24, 0.055, 26, holes=(10, 0.08, 0.60), hub=0.34), idler=R(0.22, 0.14, 24, tyre=0.0, spoke=(6, 0.09), hub=0.24), links=skoda_links(8, 0.017), hang=(H("ckd", count=14, rise=0.46),), tension=CRANK, casing=LONG),
    "t5-st-vz-41": Gear("photo", "rear", (2, 2, 2, 2), R(0.24, 0.20, 18, **V8H | {"holes": (5, 0.075, 0.58)}), S(22, 0.26, 0.055, 26, holes=(10, 0.08, 0.60), hub=0.32), R(0.25, 0.14, 24, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.26), O(0.18, 0.16), (H("pair", count=6, peak=3.5, low=0.35, double=True),), ckd_links(9, 0.017), perch="arm", casing=DRUM, tension=CRANK),
    "t5-t-9": Gear("fit", "rear", (4, 4), skoda_road(16, tyre=0.17), S(19, 0.26, 0.055, 26, bolts=(12, 0.72, 0.014), holes=(6, 0.06, 0.48), hub=0.24, dish=0.2, ring_=0.86), R(0.25, 0.14, 22, tyre=0.0, face=((0.88, 0.7), (0.4, 0.5)), holes=(8, 0.08, 0.60), hub=0.24, out=1.2), O(0.18, 0.15), (H("skoda", count=9, rise=2.6), H("joined", rise=2.6)), skoda_links(9, 0.016), perch="arm", casing=DRUM, tension=CRANK),
    "t5-tnh-57-900": leafy("known", road=ckd_road(28, 0.36, nuts=(16, 0.80, 0.011), face=((0.80, 0.62), (0.70, 0.4), (0.34, 0.4))), sprocket=ckd_sprocket(19, holes=(10, 0.07, 0.58), hub=0.32), idler=ckd_idler(holes=(8, 0.10, 0.60)), links=ckd_links(10, 0.018), hang=(H("ckd", count=16, rise=0.44),)),
}


# --- tier 6 -------------------------------------------------------------------

GEARS |= {
    # KSUS's project: pairs of small steel wheels, heavy springs.
    "t6-25tp-ksus": Gear("known", "rear", (2, 2, 2, 2), R(0.24, 0.20, 20, tyre=0.15, face=((0.78, 0.55), (0.5, 0.3)), hub=0.30, webs=(6,), out=1.05), S(17, 0.24, 0.06, 26, holes=(8, 0.10, 0.60), hub=0.32), R(0.24, 0.18, 22, tyre=0.0, spoke=(6, 0.10), hub=0.28), O(0.20, 0.16), (), german_links(7, 3), perch="arm", casing=DRUM, tension=FORK, keep=True),
    "t6-giewont": Gear("fit", "front", (2, 2, 2, 2, 2), R(0.22, 0.18, 18, tyre=0.16, face=((0.78, 0.6), (0.46, 0.35)), hub=0.30, holes=(6, 0.06, 0.58)), S(22, 0.24, 0.05, 30, holes=(10, 0.08, 0.62), hub=0.32), R(0.22, 0.14, 26, tyre=0.0, spoke=(8, 0.07), hub=0.24), O(0.18, 0.15), (H("candles", peak=3.4, size=0.42),), vickers_links(8), perch="stub", casing=DRUM, tension=CRANK),
    "t6-jagdpanzer-38t": leafy("known", road=R(0.0, 0.36, 28, **HETZER | {"nuts": (12, 0.80, 0.011)}), sprocket=ckd_sprocket(19, holes=(8, 0.10, 0.57), bolts=(12, 0.78, 0.012)), idler=ckd_idler(holes=(4, 0.16, 0.58)), links=ckd_links(10, 0.018), hang=(H("ckd", count=16, rise=0.42, deep=0.06),)),
    "t6-katzchen-t40": leafy("fit", road=R(0.0, 0.38, 28, **HETZER | {"webs": (8,), "nuts": (12, 0.80, 0.010)}), sprocket=S(19, 0.28, 0.06, 26, style="open", spoke=(6, 0.10), hub=0.32), idler=ckd_idler(holes=(6, 0.14, 0.60)), links=german_links(9, 3, True), hang=(H("ckd", count=15, rise=0.46, damper=True, big=1.2),), tension=DISC),
    "t6-m5-stuart-90": Gear("fit", "front", (2, 2), R(0.0, 0.52, 20, tyre=0.14, holes=(5, 0.12, 0.57, 1.3), face=((0.80, 0.45), (0.38, 0.35)), hub=0.28, out=1.1, bolts=(5, 0.17, 0.010)), S(14, 0.44, 0.06, 24, holes=(6, 0.13, 0.55), hub=0.32, dish=0.22, bolts=(14, 0.80, 0.011)), R(0.0, 0.50, 24, tyre=0.12, holes=(6, 0.14, 0.57), face=((0.80, 0.4), (0.34, 0.3)), hub=0.24), O(0.0, 0.56, True, 12, 0.5), (H("volutes", peak=2.45, skid=False, late=False),), rubber_links(7, True), perch="arm", casing=DRUM, tension=TRAIL, outside=True),
    # Swiss: every wheel on a stack of disc springs in a drum outside the hull.
    "t6-pz-hb-155": barred("fit", 5, dish(0.235, 0.19, 24, holes=(6, 0.09, 0.56)), S(13, 0.24, 0.055, 26, holes=(6, 0.12, 0.56), hub=0.32), R(0.235, 0.17, 24, tyre=0.0, holes=(6, 0.13, 0.58), hub=0.24), swiss_links(8), (H("torsion", style="disc", lead=1.15, dampers=(), flange=8, stops=False),), drive="front"),
    # Ausf. H: 40 cm belts, steel rollers, cast idler, caps with more bolts.
    "t6-pz-iv-h": Gear("known", "front", (2, 2, 2, 2), R(0.24, 0.21, 20, tyre=0.17, face=((0.78, 0.6), (0.44, 0.45)), hub=0.32, out=1.15, bolts=(8, 0.25, 0.008), nuts=(6, 0.60, 0.009)), S(20, 0.26, 0.055, 28, holes=(8, 0.10, 0.58), hub=0.36, bolts=(16, 0.84, 0.010), ring_=0.80, out=0.45), R(0.22, 0.12, 26, tyre=0.0, spoke=(8, 0.065, 0.1), lip=0.05, hub=0.22), O(0.20, 0.18, False, 14), (H("panzer4", count=9),), german_links(8, 4, True), perch="arm", casing=DRUM, tension=CRANK),
    # After P-II-b: a steel plate covers the spring arms.
    "t6-shptk-vz-40": Gear("photo", "rear", (2, 2, 2, 2), R(0.24, 0.20, 18, **V8H | {"bolts": (6, 0.52, 0.007)}), S(22, 0.26, 0.055, 26, style="open", spoke=(8, 0.085), hub=0.30), R(0.25, 0.14, 24, tyre=0.0, spoke=(8, 0.08), hub=0.26), O(0.18, 0.16, True, 12, 0.45, 5), (H("pair", count=7, peak=3.3, low=0.40), H("skirt", low=1.0, high=2.9, front=-0.3, rear=-0.3, posts=0, panels=4, nose=0.10, tail=0.10)), ckd_links(9, 0.016), perch="arm", casing=DRUM, tension=CRANK),
    # Š-II-c's line: two bogies with long bows, tied by a bar, as on the Turán.
    "t6-skoda-s-iv-a": Gear("photo", "rear", (4, 4), skoda_road(18, tyre=0.16, webs=(6,)), S(18, 0.26, 0.05, 28, holes=(10, 0.055, 0.66), hub=0.36, bolts=(10, 0.46, 0.011), dish=0.25), T(18, 0.26, 0.05, 28, holes=(10, 0.055, 0.66), hub=0.36, bolts=(10, 0.46, 0.011), dish=0.25), O(0.18, 0.15, True, 12, 0.45, 5), (H("skoda", arch=True, count=15, rise=2.7), H("joined", rise=2.7), H("jockey", at=0.62, r=0.12)), skoda_links(9, 0.016), perch="arm", casing=DRUM, tension=CRANK, scraper=True),
    # Drawings show pairs; here the leaf springs some sources give.
    "t6-skoda-t-24": Gear("photo", "rear", (2, 2, 2), R(0.21, 0.19, 24, tyre=0.12, face=((0.82, 0.5), (0.42, 0.3)), hub=0.25, nuts=(16, 0.83, 0.010)), S(17, 0.22, 0.05, 28, holes=(8, 0.10, 0.60), hub=0.34), R(0.20, 0.15, 26, tyre=0.0, spoke=(6, 0.09), hub=0.24), O(0.18, 0.16), (H("ckd", count=15, rise=0.52, damper=False, big=1.1),), panther_links(7), perch="arm", casing=LONG, tension=DISC),
    # 70 cm wheels coupled in twos on twelve torsion bars, no rollers.
    "t6-skoda-t-25": barred("photo", 6, dish(0.23, 0.19, 24, tyre=0.11, face=((0.83, 0.55), (0.66, 0.35), (0.40, 0.3)), nuts=(16, 0.84, 0.010), hub=0.24), S(17, 0.24, 0.05, 28, holes=(8, 0.10, 0.60), hub=0.34, bolts=(16, 0.82, 0.010)), R(0.22, 0.15, 26, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.24), panther_links(7, False), (H("torsion", lead=1.0, turned=(0, 2, 4), dampers=(0, 1, 4, 5), size=0.15, drop=0.20),)),
    # KV's forebear: small steel wheels cushioned inside, torsion bars, tyred rollers.
    "t6-smk": barred("known", 8, R(0.21, 0.18, 22, tyre=0.0, face=((0.86, 0.7), (0.72, 0.45), (0.44, 0.45)), hub=0.34, out=1.1, holes=(8, 0.05, 0.60), bolts=(8, 0.24, 0.010)), S(16, 0.22, 0.05, 28, bolts=(16, 0.82, 0.014), hub=0.40, holes=None, dish=0.30, out=0.5), R(0.20, 0.16, 26, tyre=0.0, spoke=(8, 0.08), hub=0.28), flat_links(6), (H("torsion", lead=1.05, size=0.19, dampers=(), flange=8),), roller=O(0.18, 0.14, True, 16, 0.4), tension=CRANK, scraper=True, perch="arm"),
    "t6-t-11": Gear("known", "rear", (4, 4), skoda_road(16, tyre=0.16, holes=(6, 0.06, 0.58)), S(19, 0.26, 0.055, 26, holes=(8, 0.085, 0.56), hub=0.30), R(0.25, 0.14, 22, tyre=0.0, spoke=(6, 0.10), hub=0.26), O(0.18, 0.15), (H("skoda", arch=True, count=11, rise=2.65), H("joined", rise=2.65, thick=0.028)), skoda_links(9, 0.018), perch="arm", casing=DRUM, tension=CRANK, scraper=True),
    "t6-tt-vz-41-2": Gear("fit", "rear", (4, 4), skoda_road(18, tyre=0.16, webs=(5,)), S(21, 0.26, 0.055, 28, holes=(10, 0.07, 0.62), hub=0.36), R(0.26, 0.12, 28, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.26, out=1.2), O(0.18, 0.15), (H("skoda", arch=True, count=14, rise=3.5), H("joined", rise=3.5, thick=0.03), H("jockey", at=0.62, r=0.14)), skoda_links(8, 0.020), perch="arm", casing=DRUM, tension=DISC, scraper=True),
    # Bogies of the M4 tractor, a Sherman's idler.
    "t6-x1a2": Gear("photo", "front", (2, 2, 2), R(0.0, 0.52, 20, tyre=0.14, spoke=(5, 0.15, 0.06), lip=0.06, hub=0.28, out=1.1, bolts=(5, 0.17, 0.010)), S(13, 0.43, 0.055, 26, holes=(8, 0.10, 0.58), hub=0.30, dish=0.22, bolts=(13, 0.81, 0.012)), R(0.0, 0.46, 24, tyre=0.0, spoke=(6, 0.12, 0.05), lip=0.07, hub=0.26), O(0.0, 0.54, True, 12, 0.5), (H("volutes", peak=2.35, skid=False),), rubber_links(7, True), perch="arm", casing=DRUM, tension=RAM),
}


# --- tier 7 -------------------------------------------------------------------

GEARS |= {
    # After Panzer 38(t) but with dampers; the rim of each wheel has a ring of holes.
    "t7-44m-tas": Gear("photo", "front", (2, 2, 2), R(0.20, 0.17, 26, tyre=0.14, face=((0.80, 0.55), (0.36, 0.3)), hub=0.28, holes=(12, 0.045, 0.66), bolts=(8, 0.42, 0.011)), S(19, 0.22, 0.045, 32, holes=(12, 0.05, 0.66), hub=0.38, bolts=(12, 0.84, 0.013), dish=0.25), R(0.20, 0.13, 28, tyre=0.0, spoke=(6, 0.10), lip=0.055, hub=0.26, nuts=(6, 0.5, 0.01)), O(0.18, 0.14, True, 14, 0.45, 5), (H("ckd", count=7, rise=0.62, damper=False, wrap=2, big=1.25),), panther_links(7, False), perch="arm", casing=LONG, tension=DISC, keep=True),
    "t7-50-mm-shplk-2-12-1020-lp": leafy("fit", "rear", road=R(0.22, 0.18, 24, tyre=0.12, face=((0.81, 0.5), (0.36, 0.35)), hub=0.24, webs=(8,), nuts=(12, 0.81, 0.010)), sprocket=S(17, 0.24, 0.055, 26, style="open", spoke=(6, 0.095), hub=0.32), idler=R(0.22, 0.14, 24, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.24), links=panther_links(8, False), hang=(H("ckd", count=13, rise=0.48, damper=True),), tension=DISC, casing=LONG),
    "t7-76-2-mm-shh-6-3-900-lp": leafy("fit", "rear", road=R(0.22, 0.18, 24, tyre=0.12, face=((0.81, 0.55), (0.62, 0.30), (0.38, 0.4)), hub=0.26, holes=(8, 0.055, 0.56), nuts=(16, 0.81, 0.009)), sprocket=S(17, 0.24, 0.055, 26, holes=(6, 0.14, 0.56), hub=0.32), idler=R(0.22, 0.14, 24, tyre=0.0, spoke=(5, 0.11), hub=0.26), links=panther_links(8), hang=(H("ckd", count=15, rise=0.47, damper=True, big=1.15),), tension=DISC, casing=LONG),
    # Belgium, 1977: torsion bars, aluminium wheels, a light belt with pads.
    "t7-acec-cobra-90": barred("known", 5, dish(0.235, 0.20, 22, tyre=0.14, face=((0.80, 0.4), (0.50, 0.25)), hub=0.32, out=0.8, bolts=(8, 0.40, 0.011)), S(13, 0.25, 0.06, 24, holes=(8, 0.08, 0.58), hub=0.36), R(0.22, 0.17, 22, tyre=0.12, face=((0.80, 0.5), (0.4, 0.3)), hub=0.28, holes=(6, 0.09, 0.56)), centre_links(9, 1), (H("torsion", lead=1.05, size=0.14, dampers=(0, 1, -1), stops=True),), roller=O(0.18, 0.15), tension=RAM, perch="stub"),
    "t7-barbaros": Gear("fit", "rear", (2, 2, 2, 2, 2), R(0.19, 0.17, 18, tyre=0.15, face=((0.78, 0.5), (0.44, 0.35)), hub=0.30, webs=(5,), out=1.05), S(15, 0.38, 0.045, 28, holes=(8, 0.10, 0.60), hub=0.34, dish=0.18), R(0.19, 0.15, 24, tyre=0.0, spoke=(6, 0.11), hub=0.26), O(0.18, 0.14), (H("volutes", peak=3.5, skid=True, wide_=0.70),), rubber_links(7, False, 0.38, True), perch="arm", casing=LONG, tension=RAM),
    "t7-durmitor": Gear("fit", "front", (2, 2, 2, 2, 2), skoda_road(14, face=((0.76, 0.55), (0.44, 0.35)), webs=(5,)), S(22, 0.25, 0.05, 28, holes=(12, 0.06, 0.64), hub=0.38), R(0.24, 0.16, 24, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.26), O(0.20, 0.15), (H("pair", count=6, peak=3.3, low=0.20, double=True, tri=False),), skoda_links(8, 0.020), perch="arm", casing=DRUM, tension=CRANK),
    "t7-holub-2x75": barred("fit", 5, dish(0.22, 0.18, 22, holes=(6, 0.09, 0.57), nuts=(12, 0.81, 0.009)), S(15, 0.23, 0.05, 26, holes=(8, 0.09, 0.58), hub=0.34), R(0.21, 0.15, 24, tyre=0.0, spoke=(6, 0.10), hub=0.26), skoda_links(7, 0.018, 0.14), (H("torsion", lead=1.15, size=0.16, dampers=(0, 1, -1), lever=True),)),
    "t7-jestrab": barred("fit", 6, dish(0.23, 0.19, 22, face=((0.81, 0.45), (0.5, 0.2)), hub=0.34, out=0.75, bolts=(10, 0.42, 0.011)), S(13, 0.24, 0.055, 24, holes=(8, 0.08, 0.60), hub=0.38), R(0.22, 0.16, 22, tyre=0.12, face=((0.8, 0.45), (0.4, 0.3)), holes=(6, 0.09, 0.56), hub=0.28), centre_links(8, 2), (H("torsion", style="hydro", lead=1.0, size=0.14, dampers=()),), tension=RAM),
    "t7-katzchen-38t": leafy("fit", road=R(0.0, 0.36, 28, **HETZER | {"holes": (8, 0.05, 0.56), "nuts": (8, 0.80, 0.013)}), sprocket=ckd_sprocket(19, holes=(8, 0.09, 0.60), hub=0.34), idler=ckd_idler(holes=(4, 0.17, 0.58)), links=german_links(9, 4), hang=(H("ckd", count=16, rise=0.44, damper=True),), tension=DISC),
    "t7-pz-47": barred("fit", 4, dish(0.235, 0.19, 24, face=((0.81, 0.5), (0.62, 0.3), (0.42, 0.4)), hub=0.30, webs=(8,)), S(13, 0.24, 0.055, 26, holes=(8, 0.09, 0.58), hub=0.34), R(0.235, 0.17, 24, tyre=0.0, spoke=(6, 0.10), hub=0.24), swiss_links(8), (H("torsion", style="disc", lead=1.15, dampers=(), flange=10, stops=False, size=0.16),), drive="front"),
    # P26/40's gear: Ansaldo's bow and curved arms, a size larger.
    "t7-semovente-105-40": Gear("photo", "front", (4, 4), R(0.24, 0.20, 18, **P40), S(20, 0.25, 0.05, 28, holes=(8, 0.10, 0.60), hub=0.32, bolts=(10, 0.83, 0.012)), R(0.24, 0.16, 24, tyre=0.0, spoke=(6, 0.09), hub=0.24), O(0.20, 0.17, True, 14), (H("vickers", count=12, rise=2.75, curved=True),), Links(8, (("bar", 0.06, 0.12, 0.47, 0.015), ("bar", 0.0, 0.32, 0.06, 0.012, 0.40), ("bar", 0.0, 0.32, 0.06, 0.012, -0.40), ("hole", 0.0, 0.20, 0.26, 0.055)), (("path", 0.33, 0.12), ("horn", 0.0, 0.32, 0.05, 0.03)), 0.07, 9), perch="stub", casing=DRUM, tension=FORK),
    "t7-skoda-t-40": barred("fit", 6, dish(0.22, 0.17, 24, tyre=0.12, face=((0.82, 0.55), (0.64, 0.35), (0.40, 0.3)), nuts=(16, 0.83, 0.011)), S(17, 0.22, 0.042, 28, holes=(8, 0.10, 0.60), hub=0.34, bolts=(16, 0.82, 0.011)), R(0.20, 0.13, 26, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.25), panther_links(7), (H("torsion", lead=1.0, dampers=(0, 1, 4, 5), size=0.15),), roller=O(0.18, 0.12)),
    # Yugoslavia after T-34-85 and "Vozilo A": large wheels, no rollers.
    "t7-triglav": barred("fit", 5, dish(0.22, 0.20, 26, tyre=0.12, face=((0.82, 0.5), (0.36, 0.25)), hub=0.24, holes=(10, 0.055, 0.62), nuts=(10, 0.45, 0.011)), S(14, 0.0, 0.24, 28, rims=1, holes=(6, 0.12, 0.56), hub=0.34, bolts=(6, 0.84, 0.020), high=0.022), R(0.21, 0.17, 26, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.26), flat_links(6), (H("christie", lead=0.8, slot=True, size=0.16),), tension=CRANK),
}


# --- tier 8 -------------------------------------------------------------------

OT = dict(tyre=0.13, face=((0.80, 0.30), (0.40, 0.55)), hub=0.30, out=1.05)
GEARS |= {
    "t8-100-mm-shptk-16-900-tvp": barred("fit", 6, dish(0.225, 0.17, 24, tyre=0.12, face=((0.82, 0.5), (0.5, 0.3)), nuts=(12, 0.82, 0.011), hub=0.26), S(15, 0.22, 0.045, 28, holes=(8, 0.10, 0.60), hub=0.34), R(0.20, 0.13, 26, tyre=0.0, spoke=(6, 0.10), hub=0.25), panther_links(7, False), (H("torsion", lead=1.05, dampers=(0, 1, -1), size=0.15),), roller=O(0.18, 0.13)),
    "t8-152-mm-shkh-435-675-tvp": barred("fit", 6, dish(0.225, 0.18, 24, tyre=0.12, face=((0.82, 0.55), (0.62, 0.3), (0.42, 0.4)), nuts=(16, 0.82, 0.010), holes=(8, 0.045, 0.56), hub=0.28), S(15, 0.22, 0.045, 28, holes=(6, 0.13, 0.58), hub=0.34), R(0.20, 0.13, 26, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.25), panther_links(7), (H("torsion", lead=1.05, dampers=(0, 1, 2, -1), size=0.17),), roller=O(0.18, 0.13)),
    "t8-akinci": barred("fit", 5, dish(0.225, 0.19, 24, tyre=0.12, face=((0.82, 0.4), (0.52, 0.2)), hub=0.34, out=0.75, bolts=(10, 0.42, 0.012)), S(12, 0.36, 0.05, 26, holes=(8, 0.09, 0.58), hub=0.38, dish=0.2), R(0.22, 0.16, 20, tyre=0.14, face=((0.78, 0.5), (0.4, 0.3)), hub=0.3), centre_links(7, 2), (H("torsion", lead=1.05, dampers=(0, 1, -1), size=0.14),), tension=RAM),
    # The line of carriers: pressed wheels with ribs, arms close to the hull, no rollers.
    "t8-bvp-64": barred("fit", 6, R(0.22, 0.24, 20, **OT, webs=(10,)), S(13, 0.0, 0.28, 22, rims=1, holes=(6, 0.13, 0.54), hub=0.34), R(0.0, 0.42, 18, tyre=0.0, spoke=(6, 0.12), hub=0.3), omsh_links(9, False), (H("torsion", lead=1.0, dampers=(0, -1), size=0.13, flange=5),), tension=CRANK),
    "t8-cihla": barred("fit", 8, dish(0.22, 0.18, 20, face=((0.81, 0.5), (0.44, 0.3)), holes=(6, 0.07, 0.58)), S(14, 0.23, 0.045, 26, holes=(8, 0.10, 0.60), hub=0.36), R(0.21, 0.15, 24, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.26), omsh_links(7), (H("torsion", lead=1.0, dampers=(0, 1, -2, -1), size=0.17, lever=True),)),
    # Centurion's way: three bogies with coils between cranks, bolted to the sides.
    "t8-cotswold": Gear("fit", "rear", (2, 2, 2), dish(0.235, 0.19, 22, tyre=0.13, face=((0.81, 0.5), (0.44, 0.3)), hub=0.30, bolts=(6, 0.20, 0.010), nuts=(10, 0.60, 0.010)), S(12, 0.25, 0.055, 26, style="open", spoke=(6, 0.11), hub=0.34), R(0.22, 0.16, 24, tyre=0.0, spoke=(6, 0.10), hub=0.26), O(0.18, 0.16), (H("horstmann", coils=2, peak=0.86, size=0.11, turns=8, plate=True, outside=True),), centre_links(8, 1, False, False), perch="arm", casing=LONG, tension=CRANK),
    "t8-lt-62b-vydra": barred("fit", 6, R(0.22, 0.24, 20, **OT, holes=(6, 0.07, 0.58)), S(13, 0.0, 0.28, 22, rims=1, holes=(5, 0.15, 0.54), hub=0.34), R(0.0, 0.42, 18, tyre=0.0, holes=(6, 0.12, 0.58), hub=0.3), omsh_links(9), (H("torsion", lead=1.0, dampers=(0, 1, -1), size=0.13, flange=5),), tension=CRANK),
    "t8-praga-tj-88": barred("fit", 4, dish(0.22, 0.17, 28, tyre=0.11, face=((0.83, 0.55), (0.66, 0.35), (0.36, 0.3)), nuts=(16, 0.84, 0.012), hub=0.22), S(17, 0.22, 0.042, 28, holes=(8, 0.10, 0.60), hub=0.32), R(0.20, 0.13, 26, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.25), panther_links(7), (H("torsion", lead=0.95, turned=(0, 2), dampers=(0, 1, 2, 3), size=0.14),)),
    "t8-sipahi": barred("fit", 5, dish(0.235, 0.20, 24, tyre=0.14, face=((0.79, 0.45), (0.46, 0.3)), hub=0.32, bolts=(10, 0.40, 0.012), out=0.9), S(13, 0.37, 0.05, 26, holes=(8, 0.10, 0.58), hub=0.36, dish=0.2), R(0.22, 0.17, 24, tyre=0.13, face=((0.79, 0.5), (0.4, 0.3)), hub=0.3), rubber_links(7, True, 0.37), (H("torsion", lead=1.1, dampers=(0, 1, -1), size=0.14),), tension=RAM, roller=O(0.18, 0.15)),
    "t8-skoda-t-27": barred("fit", 5, dish(0.225, 0.19, 24, tyre=0.12, face=((0.82, 0.55), (0.60, 0.3), (0.38, 0.35)), nuts=(12, 0.82, 0.011), holes=(6, 0.06, 0.56), hub=0.26), S(17, 0.23, 0.05, 26, holes=(8, 0.10, 0.58), hub=0.32), R(0.21, 0.15, 24, tyre=0.0, spoke=(6, 0.09), hub=0.24), skoda_links(7, 0.018, 0.14), (H("torsion", lead=1.1, dampers=(0, 1, -1), size=0.15),), roller=O(0.18, 0.15)),
    "t8-t-52": barred("fit", 6, dish(0.225, 0.19, 22, tyre=0.13, face=((0.81, 0.5), (0.40, 0.45)), webs=(6,), hub=0.28), S(14, 0.23, 0.045, 28, holes=(6, 0.13, 0.58), hub=0.34), R(0.21, 0.15, 26, tyre=0.0, spoke=(5, 0.12), hub=0.26), omsh_links(7), (H("torsion", lead=1.05, dampers=(0, 1, -1), size=0.15, lever=True),), roller=O(0.18, 0.14)),
    "t8-tr-60": barred("fit", 7, dish(0.22, 0.18, 20, tyre=0.14, face=((0.80, 0.5), (0.44, 0.4)), holes=(5, 0.09, 0.57), hub=0.28), S(14, 0.23, 0.045, 26, holes=(8, 0.10, 0.60), hub=0.34), R(0.21, 0.14, 24, tyre=0.0, spoke=(6, 0.11), hub=0.26), omsh_links(7, False), (H("torsion", lead=1.1, dampers=(0, 1, -2, -1), size=0.17, lever=True),), roller=O(0.18, 0.13)),
}


# --- tiers 9 and 10 -----------------------------------------------------------

def modern(**more):
    """Aluminium wheels, flat and with a broad hub, for tanks since the sixties."""
    return dish(0.23, 0.19, 22, **{"tyre": 0.13, "face": ((0.81, 0.40), (0.56, 0.18)), "hub": 0.34, "out": 0.78, "bolts": (10, 0.43, 0.012), **more})


GEARS |= {
    "t9-bvp-78": barred("fit", 6, R(0.22, 0.24, 20, **OT, webs=(8,), bolts=(6, 0.20, 0.010)), S(12, 0.24, 0.07, 22, holes=(6, 0.12, 0.56), hub=0.36), R(0.0, 0.42, 18, tyre=0.12, holes=(6, 0.10, 0.56), hub=0.3), centre_links(9, 2), (H("torsion", lead=1.0, dampers=(0, 1, -1), size=0.13, flange=6),), tension=RAM),
    "t9-hetman": barred("fit", 7, dish(0.22, 0.18, 22, tyre=0.13, face=((0.81, 0.5), (0.5, 0.3)), holes=(8, 0.065, 0.62), hub=0.32), S(14, 0.24, 0.045, 28, holes=(10, 0.08, 0.62), hub=0.36), R(0.21, 0.15, 26, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.26), omsh_links(7), (H("torsion", lead=1.05, dampers=(0, 1, -2, -1), size=0.16),), drive="front", roller=O(0.18, 0.13, True, 14)),
    "t9-mizrak": barred("fit", 5, modern(hub=0.30, bolts=(8, 0.40, 0.012)), S(12, 0.24, 0.055, 24, holes=(6, 0.12, 0.56), hub=0.36), R(0.22, 0.17, 20, tyre=0.14, face=((0.78, 0.4), (0.44, 0.3)), hub=0.32), centre_links(8, 2), (H("torsion", lead=1.1, dampers=(0, 1, -1), size=0.14),), tension=RAM, roller=O(0.18, 0.15)),
    "t9-orel": barred("fit", 7, modern(holes=(6, 0.05, 0.66)), S(13, 0.24, 0.05, 24, holes=(8, 0.09, 0.60), hub=0.38), R(0.22, 0.15, 22, tyre=0.0, spoke=(6, 0.11), hub=0.28), centre_links(7, 2), (H("torsion", style="hydro", lead=1.05, size=0.14, dampers=(0, -1)),), tension=RAM, roller=O(0.18, 0.14)),
    "t9-praga-sh-250": barred("fit", 5, dish(0.225, 0.19, 24, tyre=0.12, face=((0.82, 0.55), (0.62, 0.30), (0.40, 0.4)), nuts=(12, 0.82, 0.011), webs=(6,), hub=0.28), S(17, 0.23, 0.048, 26, style="open", spoke=(6, 0.11), hub=0.34), R(0.21, 0.14, 24, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.26), panther_links(7, False), (H("torsion", lead=1.0, dampers=(0, 1, -2, -1), size=0.17),), casing=LONG),
    "t9-skoda-t-28": barred("fit", 5, dish(0.225, 0.18, 24, tyre=0.12, face=((0.82, 0.5), (0.44, 0.3)), nuts=(16, 0.82, 0.010), hub=0.25), S(17, 0.23, 0.048, 26, holes=(10, 0.08, 0.60), hub=0.34), R(0.21, 0.14, 24, tyre=0.0, holes=(6, 0.14, 0.60), hub=0.25), panther_links(7), (H("torsion", lead=1.1, dampers=(0, 1, -1), size=0.16),), roller=O(0.18, 0.13)),
    "t9-tnh-ta": barred("fit", 6, dish(0.225, 0.17, 24, tyre=0.12, face=((0.82, 0.55), (0.66, 0.35), (0.36, 0.3)), nuts=(12, 0.82, 0.012), hub=0.24), S(19, 0.22, 0.042, 28, holes=(8, 0.10, 0.58), hub=0.30), R(0.20, 0.13, 26, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.25), panther_links(7, False), (H("torsion", lead=1.0, turned=(0, 2, 4), dampers=(0, 1, 4, 5), size=0.15),), roller=O(0.18, 0.13, True, 14, 0.4)),
    "t9-tr-23": barred("fit", 5, modern(face=((0.81, 0.45), (0.6, 0.25), (0.44, 0.35))), S(12, 0.24, 0.045, 26, holes=(8, 0.09, 0.60), hub=0.38), R(0.22, 0.15, 22, tyre=0.12, face=((0.80, 0.4), (0.5, 0.2)), hub=0.32), centre_links(6, 2), (H("torsion", style="hydro", lead=1.05, size=0.15, dampers=()),), drive="front", tension=RAM, roller=O(0.18, 0.13)),
    "t9-tr-38": barred("fit", 6, modern(hub=0.28, out=0.95, webs=(6,)), S(12, 0.24, 0.055, 24, holes=(6, 0.12, 0.58), hub=0.36), R(0.22, 0.16, 22, tyre=0.0, spoke=(6, 0.11), hub=0.28), centre_links(8, 2), (H("torsion", lead=1.1, dampers=(0, 1, -1), size=0.15),), tension=RAM, roller=O(0.18, 0.15)),
    # TVP: torsion bars and double wheels with bolted rims, rollers in between.
    "t9-tvp-115": barred("fit", 6, dish(0.225, 0.18, 22, tyre=0.12, face=((0.82, 0.5), (0.60, 0.35), (0.42, 0.3)), nuts=(12, 0.82, 0.011), holes=(6, 0.05, 0.52), hub=0.28), S(14, 0.23, 0.048, 26, holes=(8, 0.10, 0.60), hub=0.36), R(0.21, 0.14, 24, tyre=0.0, spoke=(6, 0.10), hub=0.26), omsh_links(7), (H("torsion", lead=1.05, dampers=(0, 1, -1), size=0.16),), roller=O(0.18, 0.14, True, 14)),
    "t9-tvp-vz-44-futura": barred("fit", 6, dish(0.22, 0.17, 24, tyre=0.12, face=((0.82, 0.55), (0.62, 0.35), (0.38, 0.3)), nuts=(16, 0.83, 0.010), hub=0.25), S(17, 0.22, 0.042, 28, holes=(10, 0.08, 0.60), hub=0.34, bolts=(16, 0.82, 0.011)), R(0.20, 0.13, 28, tyre=0.0, holes=(6, 0.13, 0.62), hub=0.24), panther_links(7), (H("torsion", lead=1.0, dampers=(0, 1, 4, 5), size=0.16),), roller=O(0.18, 0.12)),
    # France: AMX-30's five wheels of alloy on torsion bars, dampers at the ends.
    "t9-vercors": barred("fit", 5, modern(face=((0.82, 0.45), (0.60, 0.15)), hub=0.28, out=0.85, bolts=(8, 0.36, 0.013), holes=(8, 0.035, 0.66)), S(11, 0.24, 0.05, 26, holes=(6, 0.11, 0.56), hub=0.38), R(0.22, 0.16, 24, tyre=0.12, face=((0.80, 0.45), (0.5, 0.2)), hub=0.3, holes=(8, 0.06, 0.62)), centre_links(7, 1), (H("torsion", lead=1.05, dampers=(0, 1, -2, -1), size=0.14),), tension=RAM, roller=O(0.18, 0.15, True, 12)),
    "t9-vz-44-futura": barred("fit", 6, dish(0.22, 0.18, 24, tyre=0.12, face=((0.82, 0.5), (0.44, 0.3)), nuts=(12, 0.83, 0.012), holes=(8, 0.055, 0.60), hub=0.27), S(17, 0.22, 0.042, 28, holes=(6, 0.13, 0.58), hub=0.34, bolts=(16, 0.82, 0.011)), R(0.20, 0.13, 28, tyre=0.0, spoke=(6, 0.10), hub=0.26), panther_links(7, False), (H("torsion", lead=1.0, dampers=(0, 1, -1), size=0.16, lever=True),), roller=O(0.18, 0.12)),
    # Tatra's lorry: swinging half axles on leaf springs.
    "t9-vz-77-dana": Gear("known", "rear", (), R(0, 0.5), S(12, 0.2, 0.1), R(0, 0.5), O(), (H("halfaxles"),), None),
    "t10-fatih": barred("fit", 6, modern(out=0.9), S(12, 0.24, 0.042, 26, holes=(8, 0.10, 0.60), hub=0.38), R(0.21, 0.15, 24, tyre=0.12, face=((0.80, 0.4), (0.46, 0.25)), hub=0.32), centre_links(6, 2), (H("torsion", lead=1.1, dampers=(0, 1, -2, -1), size=0.16),), tension=RAM, roller=O(0.18, 0.12)),
    "t10-hancer": barred("fit", 5, modern(hub=0.36, holes=(8, 0.04, 0.67)), S(12, 0.24, 0.055, 24, holes=(8, 0.09, 0.58), hub=0.38), R(0.22, 0.17, 20, tyre=0.14, face=((0.78, 0.4), (0.5, 0.2)), hub=0.34), centre_links(8, 1), (H("torsion", style="hydro", lead=1.1, size=0.15, dampers=()),), tension=RAM, roller=O(0.18, 0.15)),
    # After the IS tanks: steel rims, no tyres, arms of cast steel.
    "t10-is-130": barred("fit", 8, R(0.0, 0.34, 22, tyre=0.0, face=((0.86, 0.6), (0.60, 0.3), (0.42, 0.5)), hub=0.32, out=1.05, bolts=(8, 0.24, 0.010)), S(14, 0.23, 0.045, 28, bolts=(14, 0.82, 0.014), hub=0.40, holes=(7, 0.05, 0.60), out=0.45), R(0.22, 0.18, 24, tyre=0.0, face=((0.86, 0.6), (0.4, 0.3)), hub=0.32, webs=(6,)), flat_links(6), (H("torsion", lead=1.0, dampers=(), size=0.18, flange=8),), tension=CRANK, scraper=True),
    # Sweden: torsion bars, links with rubber for ice.
    "t10-kebne": barred("fit", 7, modern(face=((0.81, 0.5), (0.46, 0.25)), hub=0.30, out=0.95, webs=(8,)), S(11, 0.24, 0.045, 26, holes=(8, 0.09, 0.60), hub=0.36), R(0.22, 0.15, 24, tyre=0.0, spoke=(6, 0.11), hub=0.28), centre_links(7, 2, True), (H("torsion", lead=1.05, dampers=(0, 1, -2, -1), size=0.15),), tension=RAM, roller=O(0.18, 0.13)),
    "t10-praga-tj-100": barred("fit", 5, dish(0.22, 0.17, 26, tyre=0.12, face=((0.83, 0.55), (0.66, 0.35), (0.36, 0.3)), nuts=(16, 0.84, 0.011), hub=0.24), S(17, 0.22, 0.042, 28, holes=(8, 0.10, 0.60), hub=0.34), R(0.20, 0.13, 28, tyre=0.0, holes=(6, 0.13, 0.62), hub=0.24), panther_links(7), (H("torsion", lead=1.0, dampers=(0, 1, -2, -1), size=0.16),), roller=O(0.18, 0.12)),
    "t10-praga-tj-120": barred("fit", 5, dish(0.22, 0.17, 26, tyre=0.12, face=((0.83, 0.5), (0.40, 0.3)), nuts=(12, 0.84, 0.012), holes=(8, 0.05, 0.62), hub=0.26), S(17, 0.22, 0.042, 28, holes=(10, 0.08, 0.62), hub=0.36), R(0.20, 0.13, 28, tyre=0.0, spoke=(6, 0.10), hub=0.25), panther_links(7, False), (H("torsion", lead=1.0, dampers=(0, 1, -2, -1), size=0.17, lever=True),), roller=O(0.18, 0.12)),
    "t10-shkh-vz-64": barred("fit", 6, R(0.22, 0.24, 20, **OT, webs=(12,)), S(13, 0.0, 0.28, 22, rims=1, holes=(6, 0.12, 0.56), hub=0.38), R(0.0, 0.42, 18, tyre=0.0, spoke=(5, 0.14), hub=0.32), omsh_links(9), (H("torsion", lead=1.0, dampers=(0, 1, -2, -1), size=0.15, flange=6),), tension=CRANK),
    "t10-skoda-t-28-86": barred("fit", 5, dish(0.225, 0.18, 24, tyre=0.12, face=((0.82, 0.5), (0.5, 0.25)), nuts=(12, 0.82, 0.011), bolts=(10, 0.40, 0.012), hub=0.30), S(15, 0.23, 0.048, 26, holes=(8, 0.10, 0.60), hub=0.36), R(0.21, 0.14, 24, tyre=0.0, holes=(8, 0.10, 0.62), hub=0.26), omsh_links(7), (H("torsion", lead=1.1, dampers=(0, 1, -1), size=0.16, lever=True),), roller=O(0.18, 0.13)),
    "t10-skoda-t-60": barred("fit", 5, modern(hub=0.30, out=0.95, nuts=(10, 0.70, 0.010)), S(14, 0.24, 0.052, 26, holes=(8, 0.10, 0.60), hub=0.36), R(0.22, 0.16, 24, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.28), omsh_links(7, False), (H("torsion", lead=1.15, dampers=(0, 1, -1), size=0.15),), roller=O(0.18, 0.15)),
    "t10-sturmkater-25-cm": barred("fit", 7, R(0.225, 0.18, 22, tyre=0.0, face=((0.86, 0.6), (0.62, 0.35), (0.40, 0.45)), hub=0.30, nuts=(12, 0.74, 0.010), out=1.05), S(18, 0.23, 0.048, 28, holes=(8, 0.10, 0.60), hub=0.36, bolts=(16, 0.82, 0.011)), R(0.21, 0.15, 26, tyre=0.0, holes=(6, 0.13, 0.60), hub=0.26), panther_links(7), (H("torsion", lead=1.1, dampers=(0, 1, -2, -1), size=0.19, flange=8),), roller=O(0.18, 0.13, False), scraper=True),
    # The "starfish" wheel with five broad ribs; the first wheel stands apart.
    "t10-t-55a": barred("known", 5, dish(0.22, 0.20, 26, tyre=0.13, face=((0.81, 0.30), (0.40, 0.45)), hub=0.26, webs=(5,), bolts=(5, 0.18, 0.011), out=1.0), S(13, 0.23, 0.045, 28, holes=(8, 0.085, 0.60), hub=0.40, bolts=(10, 0.84, 0.013)), R(0.20, 0.16, 26, tyre=0.0, holes=(10, 0.07, 0.64), face=((0.86, 0.6), (0.4, 0.3)), hub=0.30), omsh_links(7), (H("torsion", lead=0.95, dampers=(0, -1), size=0.14, lever=True),), tension=CRANK),
    # American heavy tanks: eight wheels on torsion bars, large rollers, dampers all along.
    "t10-t105e1": barred("known", 8, dish(0.23, 0.19, 20, tyre=0.15, face=((0.79, 0.5), (0.44, 0.35)), hub=0.32, bolts=(10, 0.40, 0.010), out=0.95), S(13, 0.38, 0.045, 28, holes=(8, 0.10, 0.60), hub=0.36, dish=0.18, bolts=(13, 0.82, 0.013)), R(0.22, 0.17, 24, tyre=0.13, face=((0.79, 0.5), (0.4, 0.3)), hub=0.3, holes=(6, 0.08, 0.58)), rubber_links(7, False, 0.38, True), (H("torsion", lead=1.1, dampers=(0, 1, 2, -2, -1), size=0.17),), tension=RAM, roller=O(0.18, 0.13, True, 14, 0.4)),
    "t10-tnh-ta-skarab": barred("fit", 6, dish(0.225, 0.17, 24, tyre=0.12, face=((0.82, 0.55), (0.60, 0.30), (0.38, 0.4)), holes=(8, 0.05, 0.54), nuts=(16, 0.83, 0.010), hub=0.26), S(19, 0.22, 0.042, 28, holes=(6, 0.13, 0.58), hub=0.32), R(0.20, 0.13, 26, tyre=0.0, spoke=(6, 0.10), hub=0.26), panther_links(7), (H("torsion", lead=1.0, turned=(0, 2, 4), dampers=(0, 1, 2, 3, 4, 5), size=0.17),), roller=O(0.18, 0.13, True, 14, 0.4)),
    "t10-x103d": barred("fit", 7, dish(0.22, 0.17, 22, tyre=0.14, face=((0.80, 0.45), (0.46, 0.3)), hub=0.34, bolts=(10, 0.42, 0.012), out=0.9), S(11, 0.38, 0.038, 28, holes=(8, 0.10, 0.60), hub=0.36, dish=0.16, bolts=(11, 0.82, 0.016)), R(0.22, 0.15, 24, tyre=0.13, face=((0.79, 0.45), (0.46, 0.3)), hub=0.34), rubber_links(6, True, 0.39), (H("torsion", lead=1.1, dampers=(0, 1, 2, -1), size=0.17),), tension=RAM, roller=O(0.18, 0.11)),
    "t10-yavuz": barred("fit", 7, modern(bolts=(8, 0.42, 0.012), holes=(5, 0.06, 0.64)), S(12, 0.24, 0.04, 26, holes=(10, 0.08, 0.62), hub=0.40), R(0.21, 0.14, 24, tyre=0.12, face=((0.80, 0.4), (0.5, 0.2)), hub=0.34), centre_links(6, 2, True), (H("torsion", style="hydro", lead=1.1, size=0.17, dampers=(0, -1)),), tension=RAM, roller=O(0.18, 0.12)),
}
