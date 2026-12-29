# Map design

Rules for maps of this game, and how the three maps follow them. `tools/maps/check.py`
tests the rules marked **[checked]**. Numbers marked *ours* are worked out here from our
tanks; no source gives them, and play should correct them.

## What we design for

3.5 to 53 t, 25 to 60 km/h, up to 3.6 m wide and about 7 m long (9 to 10 m with the gun);
7 to 15 a side; 10 to 15 minutes; one life; one base per team. Off the road a heavy tank
makes about 5.5 m/s and a light one 11 m/s. A tier 7 gun reloads in about 8.5 s and spreads
0.36 m at 100 m, so at 300 m a shot lands within 1.1 m: enough to hit a tank, not to choose
a weak spot.

## Size and time

- **770 to 1030 m square.** World of Tanks' designers settled on about 1 km for 15 a side:
  larger, and teams pass without meeting [1][2]; one of their 800 m maps turned out too small
  for thinly armoured tanks [3]. War Robots chooses 800, 1000 or 1200 m by the range it
  wants and finds a 40 s walk already dull [4]. A dense town can be smaller than open land.
- **First contact after 20 s at the earliest for light tanks, and heavies at every
  contested point within 110 s** [checked, *ours*]. Sooner and slow tanks have no say; later
  and a 10 minute match is a drive.
- **Bases 600 to 860 m apart**, so a medium tank can get back from the middle in about 45 s
  to stop a capture (*ours*).

## Lanes

- **Three lanes at least, truly separate in the middle** (45 m or more apart) [checked].
  Three is what most sources settle on [1][5][6]; more spread the team thin and make a match
  hard to read [1]. Our maps offer five or six routes that bots choose between, but they
  form three groups: side, middle, side.
- **Each lane has a range and a character of its own** [6]. One where the long views are at
  most 250 m, one where they reach 330 m or more [checked, *ours*].
- **Crossings between neighbouring lanes at least every 150 to 200 m**, so that changing
  lane takes a medium under 40 s (*ours*). A lone route jams everyone together [7], and a
  flank without a way back is a trap; a long flank with no crossing is one that players
  learn to avoid [3].
- **At most three ways into any place worth holding.** With more, nobody can defend it [5].
- Contested points lie near the line where the teams meet [5], and can be seen from afar: a
  church, a chimney, a dam. People only use a choice they can see [7][8].

## Sight

| Distance | What it is for |
| --- | --- |
| under 50 m | corners and yards: armour angles and reload decide |
| 50 to 150 m | aiming at weak spots: the heavies' ground |
| 150 to 300 m | mediums, casemates; the gun spreads over half a tank |
| 300 to 450 m | fire support; few such places, each with a way to approach it unseen |
| over 450 m | at most 8% of views from the lanes [checked, *ours*] |

- **Never let a view run the length of a lane.** Bend the road, let it crest, or stand a
  building in it. A street that climbs to its middle by 5 m hides its far end.
- **At most 130 m without something to hide the hull within 40 m** [checked]; aim for 60 m,
  which a heavy crosses in one enemy reload (*ours*).
- More cover makes a place close, more open ground makes it long; choose, do not average [4].

## What a lane is worth to bots

`m.route(..., draw=)` says how much bots like a lane beyond what suits their class: above 0 for
ground that commands others, below 0 for open crossings. `cargo run -p tanks-sim --example where
-- <map>` shows how long bots are in each lane, and the damage and losses it brings them.

## Foliage

Bushes and hedges come from `tools/maps/foliage.py`, in three densities (`docs/design/combat.md`).

- What looks covered must be covered: boxes follow the shape of a bush, and nothing else that is
  green hides.
- `m.ambushes(n)` places pairs of bushes, as many on each side, beside the routes where one sees
  90 to 270 m of a lane. The better the view, the lighter the bush.
- Bushes come last in a map's script, so that they leave the rest of the map as it is.

## Boulders

A script places `rock`; `land.py` picks one of the four shapes of `tools/maps/rocks.py` and the stone
that suits the map's look. Boxes are fitted to each shape in layers, so that a shell that seems to
pass a rock does pass it.

- `python tools/maps/props.py --nature` makes rocks, bushes and their textures anew. Build the maps
  after it: they hold copies of the boxes.
- `python tools/maps/rocks.py` measures how well the boxes fit the rocks and bushes.
- `tanks --host --now --map <id> --boxes --view <x>,<z>,<up>,<yaw>,<pitch> --shots <folder> 8` takes
  a picture from a place, with the boxes drawn in.

## Cover and height

- **Hull-down ground**: a bank 1.2 to 1.6 m above where the tank stands hides the hull and
  shows the turret (*ours*). Its back slope must be no steeper than guns can point down: 4
  to 6 degrees suits everyone, 8 only some. Tanks with little depression were the losers on
  several published redesigns [3][9]. A tank can back out, shift and come up again [10], so
  crests should be 30 m long or more.
- **Low cover 1.1 to 1.6 m, full cover over 3 m**, and few heights between: a player must
  know at a glance whether a wall covers the turret. The rule of measuring cover by the
  tallest vehicle's gun is from [4].
- Give both kinds: heavies and casemates need full cover to reload behind, artillery must
  still reach part of what hides there.
- **If one team has a strong crest near its base, so has the other** [2].
- Every strong place has a price: a dam sees all and hides nothing, a knoll is open to two
  sides, a pit is safe from afar and helpless from its rim.

## Houses and streets

- **Streets 11 to 13 m wide**: two tanks of 3.6 m pass with room to spare. Village lanes and
  tracks 8 to 10 m. A single gateway 7 m, never under 6 (*ours*).
- **Junctions leave a circle of 12 m**, for a tank turning with its gun out (*ours*). A long
  gun may not traverse in a narrow street, as the army manuals warn [11].
- **Gaps between solid things are under 1.6 m or over 4.4 m** [checked, up to 12 exceptions,
  *ours*]. Between those a small tank slips in, a big one jams.
- Blocks are 55 to 80 m, with a yard one can enter from two sides. Yards turn a street
  duel into a flanking one; a yard with one way in is a camping hole.
- Tall houses stop fire right through a town. Published fixes added them for this [9], and
  removed some where the centre had become a fortress where only heavies had a job [9].

## Places for each class

| Class | Needs | Chmelnice | Cihelna | Výlov |
| --- | --- | --- | --- | --- |
| light | room to run, soft cover, ways round | hop gardens | pit rim, gardens | pond floor, forest |
| medium | hills to flank from, crossings | orchard hill | works, clay pit | shores, quarry passes |
| heavy | short views, solid corners | village street | market, terraces | hamlet, quarry |
| casemate | long lane, cover, a way out | swells by the base, back lane | swells, kiln yard | shoulders above the ponds |
| artillery | depth behind the base, targets not all under roofs | behind the swell | behind the swell | behind the brow |

The needs follow [2].

## Bases and spawns

- **No spawn sees an enemy spawn, and none can be seen from the enemy's half of a lane
  nearer than 330 m** [checked]. Players' sharpest complaints about other tank games are of
  spawns under fire from a hill or an objective [12]. A swell 5 to 7 m high 60 to 90 m in
  front of the base does it, and gives defenders a crest.
- Spawns level (under 9 degrees), dry, 5 m clear, 11 m apart [checked].
- Three ways or more lead out of every base, so that one gun cannot shut it in.
- A base stands open enough that a capturing tank can be hit from two sides.

## Fairness

**Mirror the time, vary the looks.** True symmetry is easy to balance, asymmetry more
interesting, and even symmetric maps need not be mirror images [2]. Lanes, heights and
distances of ours match on both sides; houses and boulders differ. Both teams' travel times
to each key point differ by less than 10% [checked]; ours stay within 3%. Watching heat maps
and win rates per side is how others find what is left [1][2]: record both.

## What makes bots stick

- Corridors barely wider than the tank: navigation keeps a margin from every wall, so a
  narrow gap closes or, worse, stays open and jams [13]. Routes keep 2.2 m from their middle
  to anything solid [checked].
- Slopes at the limit. Routes stay under 30 degrees [checked]; aim for 15.
- Pits one can fall into and not climb out of [checked].
- Low things that stop a tank but look passable. Fences, hedges, field walls and trees are
  `crush`; what stops a tank is at least 1.1 m high.

## The maps

Drawn in `docs/maps/`; `python tools/maps/build.py --check --draw` remakes all three.

- **Chmelnice** (896 m, west against east). A street village round a green, an orchard hill
  north of it, hop gardens beyond a brook south of it. *Idea: two kinds of hiding.* Walls
  stop shells; rows of hops only stop the eye, and passing tanks wear them away, so the
  light tanks' lane opens up as the match goes on. The hill sees into the village and has
  banks to fight hull-down from, with three ways up; so the village is dense, with tall houses
  on its green and crags on the slope, and not the same in west and east. The back lane was a corridor of
  500 m that one gun at its end could farm; now six barns stand across it by turns from the
  south and the north, and the lane winds round them.
- **Cihelna** (768 m, north against south). A brickworks town and the hole its bricks came
  from. *Idea: height without hills.* The pit lies 13 m down, the works beside it, and the
  streets climb to a market place whose town hall stands in the middle and closes every
  street's view. The four levels are the four lanes.
- **Výlov** (1024 m, corner against corner). A valley of fishponds on the day one is drained
  for its harvest. *Idea: the ways across are the ponds' dams.* They are high, narrow and
  seen by all; the empty pond is a low floor before everyone's guns. A quarry at one end, a
  hamlet and forest at the other offer close fighting. The straight way between the bases
  cost more tanks than any other lane and won nothing, so the middle dam now bends round a
  fishery and a barn on an island, which together shut every line from shore to shore, with banks along its edges, and barns stand before both its ends.

- **Themed maps.** None is mirrored. In the first three the teams do not even get the same kind
  of ground. `themes.py` makes their models, `themed.py` their cover; `solve.py` finds the points
  equally far from both teams (in metres and in a heavy tank's seconds) and pairs of hidden
  angles, for `KEYS` and `ANGLES`.
  - **Hradby** (768 m, evening). Besiegers in trenches to the west, a walled town and its castle
    to the east. *Idea: storm or hold.* Wood, town gate, breach, mill stream. No lane is long
    (typical long view 291 m), so `check.py` fails it on that rule.
  - **Uhelná** (896 m, mine). One team starts at the bottom of an opencast pit with four ramps
    out, the other in the streets of the miners' colony. *Idea: depth.* It misses the same rule by
    9 m.
  - **Zimník** (896 m, winter). One team on a mountain by a sanatorium, the other in the lowland
    by a frozen lake. *Idea: the shortest way is the barest.*
  - **Přístav** (768 m, night). Nine blocks cut apart by canals; only bridges cross. *Idea: choose
    the bridge.* No long lane (249 m): it fails the same rule.
  - **Vrty** (1024 m, desert). A dry river bed and an oil road cross at a ford, with an adobe
    town on one side and dunes on the other. *Idea: two diagonals.*

Bot battles with every line-up played from both sides (`cargo run -p tanks-sim --example where`),
wins of team 1 and team 2: Uhelná 53:47, Zimník 53:47, Přístav 47:53, Vrty 55:45, Hradby 89:71. The
besiegers of Hradby stay slightly ahead; moving the wall and lowering their mounds changed nothing.

None takes its layout, name or landmarks from another game's map.

## Sources

Worked from page summaries made for this study, not from close reading; [4] was cut short
and [12] is one page of a longer thread. Two sources wanted for real sight distances in
Central Europe (DTIC reports) could not be opened, so those numbers are ours. [3] and [9] describe repairs of maps that failed, which taught
the most.

1. [How maps are made in World of Tanks](https://80.lv/articles/how-maps-are-being-created-in-world-of-tanks), 80.lv interview
2. [Berlin: behind the scenes](https://worldoftanks.eu/en/news/general-news/berlin-map-development/), Wargaming
3. [Level design improvements, part 1](https://worldoftanks.eu/en/news/general-news/921-hd-maps/), Wargaming
4. [Designing maps that complement game mechanics](https://gamedeveloper.com/design/designing-maps-that-complement-game-mechanics), D. Kozin, War Robots
5. [Analyzing level layouts in competitive FPS](https://gamedeveloper.com/design/analyzing-level-layouts-to-improve-level-design-in-competitive-fps), C. Gaunt
6. [The Last of Us multiplayer level design](https://80.lv/articles/the-last-of-us-multiplayer-level-design-process/), D. Ballard
7. [Combat congestion and traffic](https://www.gamedeveloper.com/design/level-design-lesson-7-combat-congestion-and-traffic), R. Benefield
8. [Anatomy of a combat zone](https://www.gamedeveloper.com/pc/feature-anatomy-of-a-combat-zone), J. Bridge (summary only)
9. [Level design improvements, part 2](https://worldoftanks.eu/en/news/general-news/wot-10-maps-part2/), Wargaming
10. [Armoured vehicle tactics](https://unitedtaskforce.net/training/sop/cavalry/armored-vehicle-tactics), UNITAF (an Arma 3 group)
11. [FM 3-06.11, Combined Arms Operations in Urban Terrain](https://ia802603.us.archive.org/33/items/milmanual-fm-3-06.11-combined-arms-operations-in-urban-terrain/fm_3-06.11_combined_arms_operations_in_urban_terrain.pdf) (search extract only)
12. [Map design](https://forum.warthunder.com/t/map-design/69993?page=2), War Thunder players' forum
13. [Navmesh for tight spaces](https://forums.unrealengine.com/t/navmesh-for-tight-spaces/2159510), Unreal forum (search extract only)

## Asymmetry and hidden angles

Added for the fourth map, Sklepy. All limits here are *ours* and wait for play.

- The two halves may differ in everything but the way to go. Whatever serves both teams
  alike (a shared strong point, or a pair such as each side's hill) lies equally far by
  the shortest drivable way from both teams' spawns: within 4 %, measured in metres from
  the middle of each team's spawns.
- Different places of equal worth, not copies: a gully for one side, a ruin for the other,
  each reaching the same square.
- A hidden angle must work: reachable, the shot clear of ground and buildings, the gun no
  more than 8 degrees down.
- It must surprise: more than 35 degrees off the lane it strikes, or 5 m above or below,
  or a slit less than 24 degrees wide.
- It must have a price: less than 30 % of the lane within 250 m can see it, and it sees
  little besides its target.
- Both sides own as many of them, in pairs equally far from their spawns.

`ANGLES` in a map's script lists them; `check.py` tests each and `draw.py` marks them.
