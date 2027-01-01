"""How each tank is painted, worn and fitted out: one line or two for every tank.

Colours are in sRGB. They are our own choice, near what each country used; the
blueprints' colours are not taken. `kit` names fittings of our own from `fittings.py`
for tanks whose blueprint is plain.
"""

from dataclasses import dataclass


@dataclass
class Look:
    colours: tuple  # The base first, then what lies on it.
    pattern: str = "plain"  # Or patches, splinter, stripes, spots, winter.
    size: float = 1.0  # Of the patches, in metres.
    pull: float = 1.6  # How far patches are drawn out.
    soft: float = 0.010  # Half the width of a blurred edge in metres: 0.01 is a brush, 0.06 a spray gun.
    rare: float = 0.05  # The higher, the more of the base shows.
    wheels: int = 0  # Which colour the wheels have.
    wear: float = 0.40
    dirt: float = 0.42
    gloss: float = 0.10
    mud: str = "brown"
    scars: int = 8  # Hits by small shells and splinters.
    bolts: float = 0.0  # Metres between bolts along the edges, for tanks that lack them.
    kit: tuple = ()
    blocks: bool = False  # Whether the belt is of thick links with open gaps between their ends.


SAND, OCHRE, CREAM = (0.63, 0.53, 0.37), (0.58, 0.46, 0.27), (0.68, 0.62, 0.47)
GREEN, BROWN, UMBER = (0.298, 0.306, 0.212), (0.33, 0.225, 0.155), (0.24, 0.18, 0.13)
YELLOW, OLIVE, RED = (0.56, 0.49, 0.33), (0.308, 0.316, 0.222), (0.37, 0.23, 0.165)
DRAB, BLACK, FIELD = (0.285, 0.275, 0.19), (0.13, 0.13, 0.12), (0.44, 0.39, 0.26)
RUSSIAN, FOREST, GREY = (0.262, 0.285, 0.191), (0.205, 0.24, 0.177), (0.40, 0.42, 0.38)
WHITE, KHAKI, BLUE = (0.74, 0.74, 0.69), (0.36, 0.36, 0.235), (0.27, 0.32, 0.335)

LOOKS = {
    "t1-ah-iv-r1": Look(((0.32, 0.33, 0.20), (0.249, 0.256, 0.178)), "patches", 1.3, soft=0.05, rare=0.25, wear=0.45, dirt=0.50),
    "t1-tancik-vz-33": Look((SAND, GREEN, BROWN), "patches", 0.55, 1.5, wheels=1, wear=0.50, dirt=0.52, scars=3, kit=("shackle*:front", "tools:side", "case:guard", "tail*:rear")),
    "t2-35m-istvan": Look(((0.31, 0.325, 0.224), OCHRE, (0.36, 0.22, 0.14)), "patches", 0.75, 1.4, rare=0.12, wear=0.42, dirt=0.45, kit=("tools:side", "links3:glacis", "lamp*:nose", "tarp6:deck", "shackle*:rear")),
    "t2-khtz-16": Look(((0.282, 0.305, 0.211), (0.33, 0.27, 0.17)), "patches", 1.5, soft=0.08, rare=0.30, wear=0.72, dirt=0.68, mud="dark", scars=14, bolts=0.14, kit=("tools:side", "bin:guard", "case:guard", "shackle*:front", "links3:nose", "tarp6:nose", "shackle*:rear")),
    "t2-ltl": Look(((0.339, 0.346, 0.268), (0.47, 0.43, 0.29)), "stripes", 1.7, rare=0.10, wear=0.40, dirt=0.45),
    "t2-praga-mt-vz-30": Look((GREEN, OCHRE, BROWN), "patches", 0.95, 1.2, rare=0.08, wear=0.45, dirt=0.50, kit=("links3:glacis", "shackle*:rear")),
    "t2-skoda-mu-6-iii": Look((SAND, GREEN, (0.38, 0.24, 0.16)), "patches", 0.70, 1.2, wheels=1, wear=0.40, dirt=0.45, scars=4),
    "t2-t-12": Look(((0.283, 0.314, 0.22),), wear=0.60, dirt=0.52, mud="dark", bolts=0.16, kit=("tools:guard", "jack:guard", "louvres:deck", "shackle*:rear", "lamp:nose")),
    "t2-tnh": Look(((0.55, 0.47, 0.31), (0.35, 0.35, 0.22)), "patches", 1.0, 2.0, soft=0.03, rare=0.10, wear=0.42, dirt=0.50, mud="sand"),
    "t3-37m-hunyadi": Look(((0.292, 0.315, 0.229), (0.55, 0.45, 0.28), (0.35, 0.21, 0.14)), "patches", 0.95, 1.8, rare=0.12, wear=0.40, dirt=0.42, kit=("links:glacis", "tools:guard", "tarp6:deck", "shackle*:rear", "case:guard")),
    "t3-gazi": Look(((0.50, 0.38, 0.24), (0.33, 0.25, 0.16)), "stripes", 2.1, soft=0.03, rare=0.05, wear=0.55, dirt=0.58, mud="sand", bolts=0.15, kit=("links3:glacis", "case:guard", "shackle*:rear")),
    "t3-gmc-m67": Look((DRAB, BLACK), "patches", 0.95, 1.8, soft=0.03, rare=0.22, wear=0.50, dirt=0.50),
    "t3-lt-vz-28": Look(((0.311, 0.335, 0.233), (0.44, 0.40, 0.25)), "patches", 1.1, 1.4, rare=0.18, wear=0.48, dirt=0.50, kit=("tools:guard", "case:guard", "louvres:deck", "shackle*:rear", "lamp:nose")),
    "t3-m5-stuart": Look((DRAB, BLACK, FIELD), "patches", 0.70, 2.0, soft=0.02, rare=0.18, wear=0.45, dirt=0.48),
    "t3-praga-tt-vz-32-ii": Look((OCHRE, GREEN, BROWN), "stripes", 2.0, wheels=1, rare=-0.05, wear=0.45, dirt=0.46, kit=("tools:guard", "jack:guard", "tarp:deck", "shackle*:rear")),
    "t3-pz-39-mod-1941": Look(((0.371, 0.386, 0.324), WHITE, (0.35, 0.29, 0.22)), "patches", 0.70, 1.5, rare=0.08, wear=0.40, dirt=0.42, mud="grey"),
    "t3-pzkpfw-38t-ausf-g": Look((YELLOW, OLIVE, RED), "patches", 0.60, 2.2, soft=0.05, wheels=0, rare=0.06, wear=0.48, dirt=0.50),
    "t3-shptk-vz-34": Look((GREEN, SAND, BROWN), "patches", 0.90, 1.3, rare=0.06, wear=0.45, dirt=0.46, kit=("links:glacis", "tools:guard", "case:guard", "shackle*:rear", "tarp6:deck")),
    "t3-skoda-s-iii": Look(((0.28, 0.296, 0.21), (0.48, 0.46, 0.31), BLACK), "patches", 0.75, 2.0, rare=0.08, wear=0.50, dirt=0.52, kit=("tools:guard", "tarp6:deck", "links3:glacis", "shackle*:front", "lamp:nose")),
    "t4-bergepanzer-38t": Look((YELLOW, (0.28, 0.295, 0.202), (0.40, 0.24, 0.16)), "stripes", 1.7, soft=0.06, rare=0.02, wear=0.52, dirt=0.55, kit=("cable:side", "pick:guard", "jack:deck", "cans:deck", "shackle*:rear", "block:deck")),
    "t4-bm-38-p": Look(((0.273, 0.304, 0.202), (0.20, 0.19, 0.13)), "patches", 1.4, 1.6, soft=0.06, rare=0.18, wear=0.55, dirt=0.58, mud="dark", kit=("tools:guard", "links3:glacis", "case:guard", "shackle*:rear")),
    "t4-katzchen-38t-3-7cm": Look((YELLOW, OLIVE), "patches", 0.75, 2.4, soft=0.07, rare=0.05, wear=0.42, dirt=0.48, kit=("links:glacis", "tools:guard", "shackle*:front")),
    "t4-katzchen-76": Look(((0.59, 0.47, 0.30), BROWN, GREEN), "splinter", 1.35, 1.2, wear=0.42, dirt=0.46, kit=("links:glacis", "pick:guard", "tarp6:deck", "shackle*:front")),
    "t4-pm-1": Look(((0.41, 0.37, 0.26), (0.28, 0.27, 0.17)), "patches", 1.2, 1.4, soft=0.03, rare=0.12, wear=0.50, dirt=0.45, scars=4),
    "t4-praga-v-8-h": Look((GREEN, (0.52, 0.48, 0.32), UMBER), "patches", 1.0, 1.7, rare=0.08, wear=0.46, dirt=0.50),
    "t4-ptbk": Look((BLUE, (0.40, 0.44, 0.43)), "patches", 0.85, 2.2, soft=0.05, rare=0.20, wear=0.45, dirt=0.46, mud="grey", scars=4),
    "t4-tatra-tt-vz-35": Look((SAND, GREEN, BROWN), "stripes", 1.6, wheels=1, rare=0.0, wear=0.45, dirt=0.46),
    "t5-105-mm-shh-14-3-540-lp": Look((SAND, BROWN, GREEN), "patches", 1.05, 1.4, wheels=2, wear=0.42, dirt=0.48, scars=4),
    "t5-char-g1": Look(((0.255, 0.294, 0.232), (0.46, 0.44, 0.31), (0.30, 0.22, 0.16)), "patches", 0.85, 2.6, rare=0.10, wear=0.42, dirt=0.44, bolts=0.17),
    "t5-ptbk-2x": Look(((0.24, 0.285, 0.30), (0.45, 0.47, 0.43)), "stripes", 1.5, soft=0.04, rare=0.15, wear=0.45, dirt=0.48, mud="grey", scars=4),
    "t5-shptk-vz-38": Look((BROWN, SAND, GREEN), "patches", 0.95, 1.3, wheels=2, rare=0.0, wear=0.42, dirt=0.45, kit=("links:glacis", "pick:guard", "jack:guard", "shackle*:front")),
    "t5-skoda-t-17": Look((SAND, GREEN, BROWN), "patches", 0.80, 1.7, wheels=1, wear=0.40, dirt=0.44),
    "t5-t-9": Look((RUSSIAN, (0.32, 0.335, 0.234)), "patches", 1.6, soft=0.09, rare=0.12, wear=0.52, dirt=0.52, mud="dark", kit=("links:glacis", "bin:guard", "shackle*:rear")),
    "t5-tnh-57-900": Look((GREEN, SAND, BROWN), "patches", 0.72, 1.5, wear=0.42, dirt=0.46),
    "t6-jagdpanzer-38t": Look((YELLOW, (0.27, 0.286, 0.2), RED), "patches", 0.55, 2.8, soft=0.045, rare=0.0, wear=0.44, dirt=0.52),
    "t6-katzchen-t40": Look((BROWN, SAND, GREEN), "patches", 1.05, 1.1, wheels=2, rare=0.10, wear=0.40, dirt=0.45),
    "t6-m5-stuart-90": Look(((0.30, 0.29, 0.20), BLACK), "stripes", 1.5, rare=0.15, wear=0.50, dirt=0.52),
    "t6-pz-hb-155": Look(((0.361, 0.377, 0.33), (0.21, 0.24, 0.20), WHITE), "patches", 0.95, 1.8, rare=0.16, wear=0.40, dirt=0.44, mud="grey", scars=4),
    "t6-skoda-t-25": Look((YELLOW, RED, OLIVE), "patches", 0.75, 1.9, soft=0.05, rare=0.05, wear=0.42, dirt=0.46),
    "t6-smk": Look(((0.271, 0.294, 0.193), (0.35, 0.34, 0.21)), "patches", 2.0, soft=0.10, rare=0.22, wear=0.58, dirt=0.52, mud="dark", scars=14, kit=("links5:nose", "cable:guard", "pick:guard", "shackle*:front")),
    "t6-t-11": Look(((0.244, 0.275, 0.197), (0.36, 0.30, 0.19)), "patches", 1.5, 1.5, soft=0.05, rare=0.25, wear=0.54, dirt=0.54, mud="dark", kit=("links5:glacis", "cans2:deck", "cable:guard", "shackle*:rear")),
    "t6-tt-vz-41-2": Look((GREEN, (0.50, 0.46, 0.31), BLACK), "patches", 0.90, 1.5, rare=0.08, wear=0.42, dirt=0.46, kit=("tools:deck", "jack:deck", "tarp:deck", "shackle*:rear")),
    "t6-x1a2": Look(((0.301, 0.325, 0.223), (0.50, 0.41, 0.26)), "patches", 1.15, 2.0, rare=0.10, wear=0.45, dirt=0.50, mud="red"),
    "t7-50-mm-shplk-2-12-1020-lp": Look((YELLOW, OLIVE, RED), "patches", 0.95, 1.5, soft=0.05, wheels=1, wear=0.42, dirt=0.46, scars=4),
    "t7-76-2-mm-shh-6-3-900-lp": Look((GREEN, SAND, BROWN), "stripes", 1.9, wear=0.42, dirt=0.47, scars=4),
    "t7-barbaros": Look(((0.52, 0.41, 0.27), (0.30, 0.225, 0.15), (0.36, 0.35, 0.22)), "patches", 1.05, 2.0, rare=0.08, wear=0.50, dirt=0.52, mud="sand"),
    "t7-holub-2x75": Look(((0.37, 0.30, 0.18), (0.20, 0.17, 0.11), (0.47, 0.40, 0.25)), "patches", 0.75, 1.8, rare=0.10, wear=0.55, dirt=0.58, kit=("pick:deck", "shackle*:rear")),
    "t7-katzchen-38t": Look(((0.338, 0.346, 0.236), YELLOW, RED), "patches", 0.70, 2.0, soft=0.06, rare=0.10, wear=0.42, dirt=0.47, kit=("links5:glacis", "tools:guard", "bin:guard", "cable:side", "louvres:deck", "shackle*:front", "lamp*:nose", "tail*:rear", "cans2:deck")),
    "t7-pz-47": Look(((0.39, 0.397, 0.343), (0.70, 0.70, 0.64), (0.26, 0.23, 0.18)), "splinter", 1.0, 1.4, wear=0.38, dirt=0.42, mud="grey"),
    "t7-skoda-t-40": Look((SAND, GREEN, BROWN), "patches", 1.00, 1.5, wheels=1, rare=0.0, wear=0.42, dirt=0.45),
    "t8-100-mm-shptk-16-900-tvp": Look((SAND, GREEN, (0.29, 0.20, 0.14)), "splinter", 1.55, 1.5, wheels=1, wear=0.40, dirt=0.46, kit=("links5:glacis", "cable:side", "pick:deck", "shackle*:rear")),
    "t8-152-mm-shkh-435-675-tvp": Look((GREEN, (0.58, 0.45, 0.28), BROWN), "patches", 1.15, 1.6, rare=0.03, wear=0.40, dirt=0.48, scars=3),
    "t8-akinci": Look(((0.55, 0.45, 0.31), (0.33, 0.24, 0.155)), "patches", 0.80, 2.4, soft=0.03, rare=0.05, wear=0.45, dirt=0.52, mud="sand", kit=("links:glacis", "cans2:deck", "shackle*:front")),
    "t8-bvp-64": Look(((0.303, 0.334, 0.232), (0.231, 0.246, 0.176)), "patches", 1.5, soft=0.07, rare=0.15, wear=0.38, dirt=0.46),
    "t8-lt-62b-vydra": Look(((0.275, 0.313, 0.22), (0.37, 0.38, 0.24)), "patches", 1.0, 2.4, soft=0.03, rare=0.15, wear=0.36, dirt=0.45),
    "t8-praga-tj-88": Look(((0.33, 0.33, 0.21), (0.17, 0.18, 0.12), (0.42, 0.36, 0.23)), "patches", 0.90, 2.0, rare=0.10, wear=0.42, dirt=0.48, kit=("cable:side", "shackle*:rear")),
    "t8-sipahi": Look(((0.57, 0.48, 0.34), (0.37, 0.27, 0.18)), "stripes", 2.4, rare=0.10, wear=0.42, dirt=0.48, mud="sand", kit=("cable:side", "tarp:bustle", "pick:deck", "shackle*:rear", "aerial:roof")),
    "t8-skoda-t-27": Look((GREEN, BROWN, SAND), "patches", 0.90, 1.6, rare=0.08, wear=0.42, dirt=0.45),
    "t8-tr-60": Look(((0.33, 0.346, 0.26), (0.19, 0.197, 0.151), (0.42, 0.38, 0.27)), "patches", 1.05, 1.8, rare=0.12, wear=0.45, dirt=0.50),
    "t9-bvp-78": Look(((0.283, 0.314, 0.22), (0.36, 0.30, 0.19), BLACK), "patches", 1.05, 2.0, rare=0.20, wear=0.36, dirt=0.46),
    "t9-mizrak": Look(((0.50, 0.40, 0.26), (0.28, 0.21, 0.14), (0.60, 0.52, 0.37)), "splinter", 1.25, 1.6, wear=0.45, dirt=0.52, mud="sand"),
    "t9-praga-sh-250": Look(((0.29, 0.305, 0.212), (0.43, 0.39, 0.25), BLACK), "patches", 1.45, 1.8, rare=0.12, wear=0.42, dirt=0.50, kit=("links5:glacis", "cable:guard", "pick:guard", "bin:guard", "louvres:deck", "lamp*:nose", "shackle*:front", "tail*:rear")),
    "t9-skoda-t-28": Look((GREEN, SAND, BROWN), "patches", 1.05, 1.4, rare=0.02, wear=0.42, dirt=0.46),
    "t9-tnh-ta": Look((SAND, GREEN, BROWN), "splinter", 1.35, 1.3, wheels=1, wear=0.40, dirt=0.45),
    "t9-tr-23": Look(((0.362, 0.385, 0.307), (0.233, 0.256, 0.201), (0.47, 0.48, 0.38)), "splinter", 1.10, 2.0, wheels=1, wear=0.40, dirt=0.46, mud="grey", kit=("links5:glacis", "cable:side", "pick:guard", "hatch:roof", "scope:roof", "smoke*:cheek", "tarp:bustle", "lamp*:nose", "shackle*:front", "tail*:rear", "aerial:roof")),
    "t9-tr-38": Look(((0.342, 0.365, 0.271), (0.211, 0.226, 0.168)), "stripes", 2.0, soft=0.03, wear=0.45, dirt=0.50, kit=("shackle*:front",)),
    "t9-tvp-115": Look(((0.57, 0.42, 0.28), (0.19, 0.26, 0.25), (0.38, 0.27, 0.19)), "splinter", 1.35, 1.6, wheels=1, wear=0.38, dirt=0.45),
    "t9-tvp-vz-44-futura": Look((SAND, (0.262, 0.285, 0.207), BROWN), "patches", 0.85, 2.4, wheels=1, wear=0.38, dirt=0.44),
    "t9-vz-44-futura": Look((GREEN, SAND, UMBER), "splinter", 1.15, 1.8, wear=0.38, dirt=0.44, kit=("links5:glacis", "pick:guard", "cable:side")),
    "t9-vz-77-dana": Look(((0.302, 0.325, 0.231), (0.50, 0.44, 0.29), BROWN), "patches", 1.30, 2.0, rare=0.10, wear=0.36, dirt=0.48, scars=0, kit=("cable:side", "shackle*:rear")),
    "t10-fatih": Look(((0.53, 0.42, 0.27), (0.31, 0.23, 0.15), (0.38, 0.37, 0.24)), "patches", 1.10, 2.4, rare=0.08, wear=0.42, dirt=0.48, mud="sand"),
    "t10-hancer": Look(((0.47, 0.37, 0.24), (0.27, 0.205, 0.14)), "patches", 1.0, 1.6, soft=0.02, rare=0.05, wear=0.50, dirt=0.54, mud="sand"),
    "t10-is-130": Look((RUSSIAN, (0.192, 0.216, 0.153)), "patches", 2.0, soft=0.10, rare=0.18, wear=0.52, dirt=0.50, mud="dark", scars=14, kit=("links5:glacis", "cable:side", "pick:guard", "louvres*:deck", "fan*:deck", "tarp:deck", "hatch:roof", "scope:roof", "rail*:cheek", "shackle*:front", "lamp:nose")),
    "t10-praga-tj-100": Look(((0.332, 0.355, 0.261), (0.18, 0.187, 0.145), (0.43, 0.41, 0.29)), "splinter", 1.30, 2.0, wheels=0, wear=0.38, dirt=0.45, kit=("links5:glacis", "cable:guard", "bin:guard", "rail*:cheek", "tarp:deck", "shackle*:front", "louvres*:deck")),
    "t10-praga-tj-120": Look(((0.31, 0.326, 0.24), (0.16, 0.18, 0.13), (0.42, 0.40, 0.28)), "patches", 1.10, 2.6, rare=0.04, wear=0.38, dirt=0.46, kit=("links5:glacis", "cable:side", "bin:guard", "pick:guard", "smoke*:cheek", "shackle*:front")),
    "t10-shkh-vz-64": Look(((0.311, 0.335, 0.237), (0.21, 0.22, 0.15), (0.45, 0.40, 0.27)), "patches", 1.40, 1.8, rare=0.18, wear=0.36, dirt=0.47, scars=3),
    "t10-skoda-t-28-86": Look((SAND, BROWN, GREEN), "patches", 1.05, 1.8, wheels=2, rare=0.02, wear=0.40, dirt=0.45),
    "t10-skoda-t-60": Look((GREEN, SAND, BROWN), "splinter", 1.60, 1.4, wear=0.38, dirt=0.44, kit=("links5:glacis", "cable:guard", "rail*:cheek", "shackle*:front")),
    "t10-sturmkater-25-cm": Look(((0.25, 0.28, 0.245), (0.145, 0.16, 0.145), (0.36, 0.37, 0.31)), "patches", 1.15, 1.6, rare=0.15, wear=0.50, dirt=0.52, mud="grey"),
    "t10-t-55a": Look(((0.302, 0.329, 0.224),), wear=0.42, dirt=0.50),
    "t10-t105e1": Look((DRAB, (0.155, 0.15, 0.12), FIELD), "patches", 1.05, 2.0, soft=0.02, rare=0.12, wear=0.45, dirt=0.48),
    "t10-tnh-ta-skarab": Look((SAND, BROWN, GREEN), "stripes", 2.3, wheels=2, rare=0.0, wear=0.40, dirt=0.45, kit=("pick:guard", "tarp6:deck", "shackle*:front")),
    "t1-renault-ft": Look(((0.345, 0.365, 0.245), (0.50, 0.42, 0.27), BROWN), "patches", 0.80, 1.4, rare=0.08, wear=0.50, dirt=0.55, bolts=0.14),
    "t1-lt-vz-25": Look((GREEN, OCHRE, BROWN), "patches", 0.85, 1.5, rare=0.10, wear=0.45, dirt=0.50),
    "t1-praga-mt-vz-27": Look((OCHRE, GREEN, BROWN), "patches", 0.90, 1.3, rare=0.05, wear=0.45, dirt=0.50),
    "t1-4tp": Look(((0.50, 0.45, 0.30), (0.285, 0.315, 0.205), (0.33, 0.235, 0.165)), "patches", 0.90, 2.2, soft=0.04, rare=0.05, wear=0.40, dirt=0.46),
    "t1-tks": Look(((0.285, 0.315, 0.205), (0.50, 0.45, 0.30), (0.33, 0.235, 0.165)), "patches", 0.70, 2.2, soft=0.04, rare=0.05, wear=0.45, dirt=0.52, scars=4),
    "t2-lt-vz-24": Look((GREEN, SAND, BROWN), "stripes", 1.4, rare=0.06, wear=0.46, dirt=0.50),
    "t2-7tp": Look(((0.50, 0.45, 0.30), (0.285, 0.315, 0.205), (0.33, 0.235, 0.165)), "patches", 1.10, 2.2, soft=0.04, rare=0.05, wear=0.42, dirt=0.46),
    "t2-vickers-mk-e": Look(((0.275, 0.310, 0.205),), wear=0.44, dirt=0.46),
    "t2-lt-vz-35": Look((GREEN, OCHRE, BROWN), "patches", 0.95, 1.5, rare=0.06, wear=0.42, dirt=0.46),
    "t2-skoda-s-i-d": Look((SAND, GREEN, BROWN), "patches", 0.75, 1.4, wheels=1, wear=0.42, dirt=0.46, scars=4),
    "t3-lt-vz-38": Look((GREEN, (0.52, 0.45, 0.29), BROWN), "patches", 0.85, 1.6, rare=0.06, wear=0.42, dirt=0.46),
    "t3-lt-10": Look(((0.311, 0.335, 0.233), OCHRE), "patches", 1.05, 1.5, rare=0.15, wear=0.46, dirt=0.48),
    "t3-skoda-mt-vz-36": Look((SAND, BROWN, GREEN), "patches", 0.95, 1.5, wheels=2, rare=0.02, wear=0.42, dirt=0.46),
    "t3-shh-vz-34": Look((GREEN, SAND, BROWN), "patches", 0.80, 1.3, rare=0.06, wear=0.42, dirt=0.48, scars=4),
    "t4-shh-vz-38": Look((BROWN, SAND, GREEN), "patches", 0.90, 1.4, wheels=2, rare=0.02, wear=0.42, dirt=0.48, scars=4),
    "t4-tatra-t-iii": Look((GREEN, SAND, BROWN), "stripes", 1.7, rare=0.04, wear=0.44, dirt=0.47),
    "t5-pz-iv-d": Look(((0.255, 0.270, 0.275),), wear=0.44, dirt=0.48, mud="grey"),
    "t5-st-vz-41": Look((SAND, GREEN, BROWN), "patches", 1.00, 1.6, wheels=1, rare=0.02, wear=0.40, dirt=0.45),
    "t5-bt-42": Look(((0.285, 0.315, 0.225), (0.44, 0.44, 0.38), (0.27, 0.215, 0.16)), "patches", 1.10, 1.8, rare=0.04, wear=0.46, dirt=0.50, mud="dark"),
    "t6-pz-iv-h": Look((YELLOW, OLIVE, RED), "patches", 0.80, 2.4, soft=0.06, rare=0.06, wear=0.44, dirt=0.50),
    "t6-shptk-vz-40": Look((GREEN, SAND, BROWN), "splinter", 1.20, 1.4, wear=0.42, dirt=0.46),
    "t6-25tp-ksus": Look(((0.50, 0.45, 0.30), (0.285, 0.315, 0.205), (0.33, 0.235, 0.165)), "patches", 1.40, 2.2, soft=0.04, rare=0.05, wear=0.40, dirt=0.46),
    "t6-skoda-s-iv-a": Look((SAND, BROWN, GREEN), "splinter", 1.20, 1.4, wheels=2, wear=0.40, dirt=0.45),
    "t6-skoda-t-24": Look((GREEN, YELLOW, RED), "patches", 0.95, 1.9, soft=0.05, rare=0.05, wear=0.42, dirt=0.46),
    "t7-44m-tas": Look(((0.300, 0.325, 0.225), (0.56, 0.47, 0.30), (0.35, 0.215, 0.145)), "patches", 1.20, 1.9, rare=0.08, wear=0.40, dirt=0.46),
    # Shaped by hand after pictures, in `designs/`, and painted as they are there.
    "t3-postolka": Look(((0.500, 0.420, 0.265), (0.290, 0.305, 0.200), (0.330, 0.215, 0.145)), "patches", 0.62, 1.5, rare=0.02, wear=0.34, dirt=0.34, scars=5),
    "t5-krahujec": Look(((0.255, 0.275, 0.190), (0.410, 0.355, 0.225)), "stripes", 1.10, soft=0.05, rare=0.30, wear=0.36, dirt=0.40, scars=9),
    "t7-jestrab": Look(((0.300, 0.325, 0.235), (0.150, 0.165, 0.128)), "stripes", 1.05, soft=0.02, rare=0.02, wear=0.28, dirt=0.30, scars=5),
    "t9-orel": Look(((0.290, 0.326, 0.334), (0.150, 0.168, 0.178)), "stripes", 1.24, soft=0.02, rare=-0.03, wear=0.24, dirt=0.22, mud="grey", scars=5),
    "t7-triglav": Look(((0.262, 0.270, 0.170), (0.360, 0.270, 0.170)), "patches", 1.30, 1.7, soft=0.05, rare=0.22, wear=0.40, dirt=0.42, scars=8),
    "t8-cotswold": Look(((0.150, 0.195, 0.145),), wear=0.32, dirt=0.40, mud="grey", scars=5),
    "t9-vercors": Look(((0.300, 0.305, 0.195),), wear=0.24, dirt=0.32, mud="grey", scars=4),
    "t10-kebne": Look(((0.215, 0.255, 0.190), (0.610, 0.620, 0.590)), "splinter", 1.10, 1.5, soft=0.02, rare=0.02, wear=0.26, dirt=0.24, mud="grey", scars=3),
    "t2-kosmaj": Look(((0.318, 0.312, 0.212),), wear=0.44, dirt=0.46),
    "t5-avala": Look(((0.290, 0.288, 0.194),), wear=0.40, dirt=0.46),
    "t7-durmitor": Look(((0.272, 0.276, 0.184),), wear=0.34, dirt=0.44),
    "t7-semovente-105-40": Look(((0.205, 0.236, 0.165),), wear=0.28, dirt=0.38, mud="grey", scars=4),
    "t8-t-52": Look(((0.270, 0.240, 0.150), (0.225, 0.165, 0.122), (0.440, 0.340, 0.205), (0.200, 0.176, 0.146)), "patches", 0.62, 1.35, soft=0.012, rare=0.16, wheels=1, wear=0.18, dirt=0.30, blocks=True),
    "t8-cihla": Look(((0.285, 0.265, 0.225),), wear=0.38, dirt=0.34, scars=10),
    "t9-hetman": Look(((0.455, 0.372, 0.250),), wear=0.16, dirt=0.18, mud="sand", scars=2, blocks=True),
    "t10-x103d": Look(((0.196, 0.222, 0.202), (0.30, 0.29, 0.26)), wheels=1, wear=0.26, dirt=0.34, mud="grey", scars=3),
    "t10-yavuz": Look(((0.49, 0.38, 0.24), (0.34, 0.25, 0.16), (0.60, 0.50, 0.34)), "patches", 1.35, 1.5, rare=0.10, wear=0.48, dirt=0.52, mud="sand", scars=14, kit=("links5:glacis", "cable:side", "smoke*:cheek", "tarp:bustle", "shackle*:front")),
    "t7-acec-cobra-90": Look(((0.212, 0.238, 0.172),), wear=0.22, dirt=0.34, mud="grey", scars=3),
    "t5-cati-90": Look(((0.285, 0.300, 0.205),), wear=0.38, dirt=0.44, scars=4),
    "t2-verdeja-no-1": Look(((0.50, 0.43, 0.28), (0.275, 0.300, 0.195), (0.32, 0.225, 0.150)), "patches", 0.75, 1.8, soft=0.05, rare=0.04, wear=0.36, dirt=0.46, mud="sand", scars=4),
    "t3-verdeja-no-2": Look(((0.395, 0.370, 0.235),), wear=0.36, dirt=0.44, mud="sand", scars=5),
    "t4-verdeja-75-40": Look(((0.335, 0.360, 0.255),), wear=0.34, dirt=0.42, mud="sand", scars=4),
    "t5-badger": Look((DRAB,), wear=0.42, dirt=0.50),
    "t4-beskid": Look(((0.47, 0.40, 0.25), (0.27, 0.29, 0.17), (0.25, 0.18, 0.125)), "patches", 0.85, 1.9, soft=0.05, rare=0.02, wear=0.38, dirt=0.42),
    "t6-giewont": Look(((0.27, 0.29, 0.17), (0.47, 0.40, 0.25), (0.25, 0.18, 0.125)), "patches", 1.0, 2.0, soft=0.05, rare=0.04, wear=0.34, dirt=0.40),
}
