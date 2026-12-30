"""Tanks from the other factions of the game folder. Their files carry working
names, so this table gives each its tier, by docs/tank-guidelines.md, and its name.

(faction, file): (tier, name)
"""

# Tanks that were resized in the workbench, which changes only the exported files:
# each export has to do it again.
SIZES = {"t9-tr-38": 0.9}

ROSTER = {
    ("robin", "Tančík vz.33"): (1, "Tančík vz. 33"),
    ("murica", "M5"): (3, "M5 Stuart"),
    ("robin", "Škoda Š-III"): (3, "Škoda Š-III"),
    ("russia", "T-12"): (3, "T-12"),
    ("turkey", "Turkey N.1"): (3, "Gazi"),
    ("kopie", "KOP39"): (4, "Char G1"),
    ("robin", "Praga V-8-H"): (4, "Praga V-8-H"),
    ("murica", "M67 Dracula"): (4, "GMC M67"),
    ("murica", "M5X1A"): (6, "M5 Stuart 90"),
    ("russia", "SMK"): (6, "SMK"),
    ("murica", "X1A2 prototype"): (6, "X1A2"),
    ("swiz", "ct1"): (6, "Pz Hb 155"),
    ("swiz", "ct lt"): (7, "Pz 47"),
    ("misc", "Fat Pigeon"): (7, "Holub 2x75"),
    ("turkey", "Márnice"): (8, "Barbaros"),
    ("kopie", "KOP76-s"): (8, "Praga TJ-88"),
    ("turkey", "T7"): (8, "Sipahi"),
    ("turkey", "Živý mrtvý chodící děti"): (8, "Akıncı"),
    ("kopie", "DND131"): (9, "TR-38"),
    ("kopie", "KOP71"): (9, "TR-23"),
    ("kopie", "dacia 60lg"): (9, "TR-60"),
    ("turkey", "Ryba"): (9, "Mızrak"),
    ("turkey", "Rybí prsty"): (9, "Hançer"),
    ("turkey", "Miat Fultipla"): (10, "Yavuz"),
    ("kopie", "KOP37"): (10, "T105E1"),
    ("kopie", "TJK (tank jak kralik)"): (10, "Praga TJ-100"),
    ("kopie", "TJK (tank jak krava)"): (10, "Praga TJ-120"),
    ("kopie", "TVP vz. 115-2"): (10, "TVP 115"),
    ("misc", "KhTZ-16 tractor"): (2, "KhTZ-16"),
    ("misc", "nevim1"): (9, "Praga SH-250"),
    ("Czechoslovakia", "vz. 77 DANA"): (9, "vz. 77 DANA"),
    ("Czechoslovakia", "TVP vz. 34 FUTURA"): (9, "TVP vz. 44 FUTURA"),
    ("Czechoslovakia", "vz. 34 FUTURA"): (9, "vz. 44 FUTURA"),
    ("misc", "SturmCat"): (10, "Sturmkater 25 cm"),
    ("russia", "T6"): (10, "IS-130"),
    ("turkey", "tuk55"): (10, "Fatih"),
    ("downloads", "35M István"): (2, "35M István"),
    ("downloads", "Praga MT vz. 30"): (2, "Praga MT vz. 30"),
    ("downloads", "37M Hunyadi"): (3, "37M Hunyadi"),
    ("downloads", "Praga TT vz. 32-II"): (3, "Praga TT vz. 32-II"),
    ("downloads", "SHPTK vz. 34"): (3, "ShPTK vz. 34"),
    ("downloads", "BM-38 (p)"): (4, "BM-38 (p)"),
    ("downloads", "SHPTK vz. 38"): (5, "ShPTK vz. 38"),
    ("downloads", "T-9"): (5, "T-9"),
    ("downloads", "T-11"): (6, "T-11"),
    ("downloads", "LT-62B Vydra"): (8, "LT-62B Vydra"),
    ("downloads", "ShkH vz.64"): (10, "ShKH vz. 64"),
    ("downloads", "T-55A"): (10, "T-55A"),
    ("downloads", "Lt vz. 28"): (3, "Lt vz. 28"),
    ("downloads", "Tatra TT vz. 35"): (4, "Tatra TT vz. 35"),
    ("downloads", "BVP-64"): (8, "BVP-64"),
    ("downloads", "BVP-78"): (9, "BVP-78"),
    ("Czechoslovakia", "TT vz.41-2"): (6, "TT vz. 41-2"),
    ("downloads", "Renault FT"): (1, "Renault FT"),
    ("downloads", "LT vz. 25"): (1, "LT vz. 25"),
    ("downloads", "Praga MT vz. 27"): (1, "Praga MT vz. 27"),
    ("downloads", "4TP"): (1, "4TP"),
    ("downloads", "TKS"): (1, "TKS"),
    ("downloads", "Lt vz. 24"): (2, "Lt vz. 24"),
    ("downloads", "7TP"): (2, "7TP"),
    ("downloads", "Vickers Mk. E"): (2, "Vickers Mk. E"),
    ("downloads", "LT vz. 35"): (2, "LT vz. 35"),
    ("downloads", "Škoda Š-I-D"): (2, "Škoda Š-I-D"),
    ("downloads", "LT vz. 38"): (3, "LT vz. 38"),
    ("downloads", "LT-10"): (3, "LT-10"),
    ("downloads", "Škoda MT vz. 36"): (3, "Škoda MT vz. 36"),
    ("downloads", "SHH vz. 34"): (3, "ShH vz. 34"),
    ("downloads", "SHH vz. 38"): (4, "ShH vz. 38"),
    ("downloads", "Tatra T-III"): (4, "Tatra T-III"),
    ("downloads", "Pz. IV D"): (5, "Pz. IV D"),
    ("downloads", "St vz. 41"): (5, "St vz. 41"),
    ("downloads", "BT-42"): (5, "BT-42"),
    ("downloads", "Pz. IV H"): (6, "Pz. IV H"),
    ("downloads", "SHPTK vz. 40"): (6, "ShPTK vz. 40"),
    ("downloads", "25TP K.S.U.S"): (6, "25TP KSUS"),
    ("downloads", "Š-IV-A"): (6, "Škoda Š-IV-A"),
    ("downloads", "Škoda T-24 hist."): (6, "Škoda T-24"),
    ("downloads", "44M Tas"): (7, "44M Tas"),
}
# Tanks moved since, so that every class has some in most tiers: this counts, not
# the table above or the tier in a file's name.
MOVED = {
    "TVP 115": 9,
    "TR-60": 8,
    "Barbaros": 7,
    "Char G1": 5,
    "Kätzchen 38t 3.7cm": 4,
    "Hançer": 10,
    "100 mm ShPTK 16 900-TVP": 8,
    "76,2 mm ShH 6,3 900-LP": 7,
    "Jagdpanzer 38(t)": 6,
    "GMC M67": 3,
    "T-12": 2,
    "Skoda T-17": 5,
    "Skoda T-25": 6,
}
# Taken out of the game, though a file in cz-tree still bears a tier.
REMOVED = {"Tatra TT vz. 34"}
# Parts of our own for what a blueprint leaves open: by the tank's name, the
# start of the model's GUID in parts.py, and where it lies on the hull.
ADDED = {"T-12": [("deck0000", (0.0, 1.18, -1.38))]}
# Plates that a blueprint's hull lacks: by the tank's name, the hull's points,
# in order as seen from outside, and the thickness in mm.
MENDED = {"St vz. 41": [((42, 6, 104, 43), 40)]}  # The left wall over the track; the right one has it.
