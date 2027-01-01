# Asset formats

The contract between the asset tools (`tools/`), the simulation and the client.
All files are UTF-8 JSON unless noted. Unknown keys are ignored; do not rename
or drop a key without changing every reader.

Units: metres, kilograms, seconds, degrees, millimetres for armour and calibre.
Frame: right-handed, +X right, +Y up, **-Z forward** (Bevy's). Sprocket is
left-handed with +Z forward, so a Sprocket point (x, y, z) becomes (x, y, -z)
and every face's winding is reversed.

Ids are lower case ASCII `[a-z0-9-]`, for example `t7-skoda-t-40`.

## Tanks: `assets/tanks/`

Three files per tank, and `index.json`: a sorted list of all tank ids.

### `<id>.glb`: what is drawn

Written by the exporter. The origin is on the ground under the hull's centre.
Node names, each with its pivot at its own origin:

- `hull` holds everything else.
- `turret-<n>` turns about Y. A tank without a turret has none.
- `gun-<n>` tilts about X; a child of its turret, or of `hull`. Its origin is
  the trunnion axis. The barrel points to -Z.
- `wheel-<l|r>-<n>` rolls about X. Sprockets, idlers and rollers count too.
- `track-<l|r>`: the belt as one closed loop. Its U coordinate runs along the
  belt in metres, so the client scrolls it by moving the UVs.

- `mark-<number|emblem>-<0|1>`: an empty node on a turret or the hull where a
  player's number or emblem goes. X is right, Y up, Z out of the plate; its
  scale is the size in metres.

At most 30,000 triangles and about 3 MB, in 3 materials: `paint` (everything but
the belts, one atlas), `metal` (the belts) and `glass`. The first two have four
pictures. The normal map is an ordinary one, made from a height map. The colour
map is the tank's own paint, worn and dirty as it is. The other two also hold what
`crates/tanks-game/src/paint.wesl` needs to paint it anew:

| Slot in glTF | R | G | B |
|---|---|---|---|
| metallic-roughness | paint: 0 is bare, from 0.3 up painted, 0.3 + 0.7 * tone / 1.6 | roughness | metal |
| occlusion | occlusion | wear: how early paint chips here | dirt: how early it gathers here |

The alpha of `COLOR_0` is a tone too. So the game can lay other colours, wear
and dirt on a tank (`tanks_core::Look`) without a new bake: put `paint::Coat` on
the entity that has the model. `tools/sprocket/bake.py` and `paint.wesl` share
the two formulas for chips and dirt; change them together.

How each tank is painted, worn and fitted out stands in `tools/sprocket/looks.py`,
and the fittings its `kit` can name in `tools/sprocket/fittings.py`.

The running gear of each tank (wheels, links, and the bogies, springs, arms and brackets
that carry them) stands in `tools/sprocket/gears.py`, made of the parts in `gearparts.py`
and `hangs.py`. The exporters put it in; `python tools/sprocket/regear.py [part of an id ...]`
does so for finished tanks, without their blueprints. Links are in the belt's texture,
which the game moves, so they are never geometry. What it adds to the hull is counted in
the mesh's `extras.gear`, and wheels it adds are marked `extras.added`, for the next run.

A tank without a blueprint is shaped by hand in `tools/sprocket/designs/<id>.py`, with `_` for `-`: its `build()`
returns a `Design` of `tools/sprocket/byhand.py`. `python tools/sprocket/byhand.py [part of an id ...]` exports these
tanks just as `export.py` does the others.

### `<id>.json`: the shape the simulation uses

Written by the exporter.

```json
{
  "id": "t7-skoda-t-40", "name": "Skoda T-40", "tier": 7,
  "mass": 32395,
  "bounds": {"min": [-1.6, 0, -3.7], "max": [1.6, 2.7, 3.7]},
  "tracks": {"gauge": 2.3, "width": 0.7, "length": 5.1},
  "engine": {"litres": 35.4, "cylinders": 16, "tech": 1.0, "max_rpm": 2400},
  "turrets": [{"parent": -1, "pos": [0, 1.7, 0.2], "yaw": [-180, 180]}],
  "guns": [{
    "turret": 0, "pos": [0, 0.3, -1.1], "pitch": [-8, 20], "yaw": [0, 0],
    "muzzle": [0, 0, -4.2],
    "caliber": 88, "propellant": 710, "barrel": 3.97, "kind": "cannon"
  }],
  "armor": [{
    "node": "hull", "layer": "main",
    "points": [[0, 0, 0]],
    "tris": [[0, 1, 2, 80]]
  }],
  "modules": [{"kind": "engine", "node": "hull", "min": [0, 0, 0], "max": [1, 1, 1]}]
}
```

- `turrets[].parent`: index of the turret it stands on, or -1 for the hull.
  `pos` of turrets and guns is in the frame of the parent.
- `yaw`/`pitch`: limits [min, max]; positive yaw turns left (about +Y),
  positive pitch raises the gun.
- Sprocket's ornamental roof machine guns are guns too: `mmg`, turning all round.
- `guns[0]` is the main gun: the largest calibre. `muzzle` is in the gun's frame.
  Rockets whose tubes stand far apart also have `tubes`: where each is from the muzzle, `[sideways, up]`.
- `kind`: `cannon`, `lmg`, `mmg`, `hmg`, `flame` or `rocket`. The last two are named by
  tank in `FLAMERS` and `LAUNCHERS` of `tools/sprocket/blueprint.py`. Sprocket has nothing below 20 mm, so
  its 20 mm guns stand for machine guns by propellant length: up to 40 mm `lmg`
  (7.92 mm), up to 80 `mmg` (7.92 mm), above that `hmg` (15 mm). `caliber`
  holds the translated calibre. 24 mm and up stay cannons.
- `armor`: one entry per group of plates. `node` is a glb node name (`hull`,
  `turret-0`, `gun-0`) and points are in its frame. `tris` are three point
  indices, counter-clockwise from outside, and the thickness in mm. `layer`:
  - `main`: the tank's body. Going through it hurts the tank. It is closed, or
    nearly so, seen from any side.
  - `spaced`: skirts, mantlets over a turret's face, boxes and other parts
    outside the body. They cost a shell penetration but take no health. A plate
    of the body with another wall up to 0.4 m behind it counts as well (1.1 m
    across a track), and so does a mudguard, as `tools/sprocket/layers.py` finds out.
- `modules`: boxes in the frame of `node`. Never drawn. Kinds: `engine`,
  `ammo`, `fuel`, `turret-ring`, `gun`, `optics`, `track-l`, `track-r`. No crew.
  Each tank has at least engine, ammo, fuel, gun and both tracks.

### `special.json`: which tanks are special

A list of ids. Special tanks keep their class and stats, but play only where the rule
`special` is on, for players and bots alike; it is off at first. The workbench changes the
list with the tick "Special" on a tank's page.

### `tree.json`: the tech tree

`lines`, from left to right, each its `nation` and the ids of its `tanks`; `links`, pairs of ids
of a tank and one it leads to, which must be of a higher tier. The row is the tank's tier. A line holds one tank a tier; any
more, and tanks in no line, stand apart at the right. Links tell what has to be unlocked before a tank (`economy.rs`).
Game and workbench show a tab for each nation, in the order in which the lines first name them.
The workbench edits it on the page "Tech tree".

### `<id>.stats.json`: how it plays

Written by `tools/balance.py` from the rules in `docs/tank-guidelines.md`, so
that balance can change without exporting models again.

```json
{
  "id": "t7-skoda-t-40", "tier": 7, "class": "medium", "hp": 1200,
  "speed": 45, "reverse": 16, "power": 520, "hull_turn": 38, "turret_turn": 32,
  "moving_spread": 4.2,
  "view_range": 370, "concealment": {"still": 0.19, "moving": 0.11, "fired": 0.06},
  "guns": [{
    "reload": 8.5, "burst": 1, "burst_gap": 0, "aim_time": 2.3,
    "dispersion": 0.36, "gun_turn": 30, "ammo": 60,
    "shells": [{"kind": "ap", "pen": [175, 135], "damage": 240,
                "module_damage": 150, "velocity": 810, "mass": 10.2,
                "radius": 0}]
  }],
  "modules": {"engine": 220, "ammo": 200, "fuel": 160, "turret-ring": 200,
              "gun": 180, "optics": 90, "track-l": 160, "track-r": 160}
}
```

- `class`: `light`, `medium`, `heavy`, `td` or `spg`.
- `speed`/`reverse` in km/h, `power` in kW, turns in degrees per second.
- `moving_spread`: how many times wider the aim is at top speed than at a stand, 1 to 6.
- `concealment`: shares of an enemy's view range that hide the tank in the open.
- `guns` matches the exporter's list one to one and in order.
- `reload` is the whole cycle; `burst` shells leave `burst_gap` s apart.
- `dispersion`: metres of radius at 100 m, fully aimed.
- `shells[].kind`: `ap`, `apcr`, `aphe`, `heat`, `he` or `hesh`, at most three. `pen` in mm at 100 m and at
  500 m. `radius` is the blast radius in metres of `he` and `hesh`, else 0. The first
  shell is the one loaded at the start.

## Upgrades: `assets/upgrades.json`

A list. Without the file there are no upgrades. A mistake in it keeps the game from starting.

```json
{
  "id": "supercharger", "name": "Supercharger", "kind": "engine",
  "needs": "tracks",
  "about": "One sentence.",
  "suits": ["light", "medium"],
  "effects": {"power": 1.2, "engine-hp": 0.6, "hide-moving": 0.85}
}
```

- A tank carries up to three upgrades, one of each `kind`: `engine`, `running`, `hiding`, `sight`,
  `aim`, `loading`, `crew`, `armour` or `weapon`. So the same gain does not add up.
- `needs`, left out if every tank can carry it:
  - `tracks`, `wheels`, `light` (on tracks), `heavy`, `artillery`;
  - `casemate`: the main gun does not turn all the way round;
  - `skirts`: spaced plates of 4 mm or more cover a fifth of the side;
  - `cannon`: the main gun is one; `he`: and has high explosive shells;
  - `autoloader`: the main gun fires several rounds, 0.5 s or more apart;
  - `autocannon`: up to 60 mm, three rounds or more, less than 0.5 s apart;
  - `machine-guns`, `flamethrower`, `rockets`.
- `suits`: the classes whose bots choose it more often.
- `effects`: numbers that multiply. The exceptions add: `drum` (rounds), `traverse` (degrees to each
  side), `mend-to` (share of a module's health); `blow-out` is 1 for yes. All names are in `Effect` in
  `crates/tanks-core/src/upgrades.rs`.
- Effects on guns and shells count for the main guns. With `autoloader`, `autocannon`, `machine-guns`,
  `flamethrower`, `rockets` or `he` they count for those guns only, with `he` for those shells only, and
  with `autocannon` not for high explosive.

The numbers are balanced by bot battles with and without each upgrade (`crates/tanks-sim/examples/upgrades.rs`),
26 for each: tanks with it did 48% to 53% of the damage. The two at the ends, thick skirts and spare
tracks, were changed after that and not measured again.

## Maps: `assets/maps/`

`index.json` lists the map ids. A map is `<id>.json` and `<id>.height`.

`<id>.height`: raw little-endian `f32`, `size * size` heights in metres, row by
row from -Z to +Z, each row from -X to +X.

```json
{
  "id": "village", "name": "Village", "about": "One sentence.",
  "size": 513, "cell": 1.5,
  "water": null,
  "sun": {"yaw": 40, "pitch": 45}, "look": "summer",
  "ground": {"file": "village.ground", "kinds": ["grass", "dirt", "road", "cobble", "field", "rock"]},
  "teams": [
    {"base": {"pos": [-300, 0], "radius": 40},
     "spawns": [{"pos": [-320, 10], "yaw": -90}]}
  ],
  "objects": [{
    "model": "props/farmhouse.glb", "pos": [10, 0, 5], "yaw": 90, "scale": 1,
    "kind": "solid",
    "boxes": [{"center": [0, 2, 0], "half": [4, 2, 3], "yaw": 0}]
  }],
  "routes": [{"name": "Main street", "points": [[-300, 0], [0, 0], [300, 0]]}]
}
```

- The map is centred on the origin and `(size - 1) * cell` metres across.
- `ground.file`: `size * size` bytes in the same order, each an index into `kinds`.
- `look`: light, haze and colours of the ground (`crates/tanks-game/src/mood.rs`): `winter`, `mine`,
  `evening`, `desert` or `night`, when street lamps burn; `summer`, `autumn` and others are plain day.
  In `winter` the kind `rock` is ice.
- `water`: height of the water's surface, or null. Deeper than 1.2 m drowns.
- Two teams, 15 spawns each. `yaw` 0 faces -Z and positive turns left.
- `objects[].model` is relative to `assets/`. `pos` has the real height.
  `boxes` are in the object's own frame before `yaw` and `scale`. Kinds:
  - `solid`: stops tanks and shells.
  - `crush`: fences, hedges, small trees. A tank flattens it; shells pass.
  - `decor`: no collision.
- `objects[].hide`: `light`, `medium` or `dense` for foliage that hides tanks; its boxes are what
  hides, and several boxes of one object count once. Left out for all else. `decor` has boxes only with it.
- `objects[].crown`: boxes, without `yaw`, of a tree's crown. They hide in place of `boxes`, stop nothing
  and do not fell the tree; once it is felled they lie down with it.
- `hides`: places for playing around vision: `kind` (`gun` or `scout`), `team`, `spot` behind the bushes and
  `target`, which it looks at. `tools/maps/land.py` writes them. Bots use them (`bots/nests.rs`).
- `routes`: lanes the bots choose between, from team 0's base to team 1's.
  Every lane must be passable for a tank 3.6 m wide.
