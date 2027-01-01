# Combat

The rules a hit goes through. Code: `gunnery.rs`, `armor.rs` and `combat.rs` in
`crates/tanks-sim/src`. The server decides everything; the client uses the same
code for tracers and for the colour of the aiming ring.

## Flight

Shells fall at 9.81 m/s² and lose 6% of their speed per second. A shot strays
within the aiming ring, mostly near its middle.

Driving and turning the hull widen the ring: at top speed it is `moving_spread` times as
wide as at a stand (4.2 for every tank by the rules; the workbench can change it), never more than 6 times.

## Armour

A tank is a set of flat plates in mm, `main` around the body and `spaced` for
skirts and mudguards. The angle between shell and plate makes it thicker:
`thickness / cos(angle)`.

| Shell | Turned towards the plate by | Bounces beyond | Goes off on spaced armour |
|---|---:|---:|---|
| AP | 5° | 70° | no |
| APCR | 2° | 70° | no |
| HEAT | 0° | 85° | yes, then loses half its penetration per metre |
| HE | 0° | never | yes |
| APHE | 0° | 65°, where it bursts instead | no |
| HESH | 0° | never | no, and such plates count for 75% |

- AP, APCR and APHE over 2 times as wide as the plate turn towards it more; over 3
  times, they cannot bounce.
- A track costs a shell 2 mm and 1 more for each tier of the tank, and takes the hit.
- A shell through spaced plates alone hurts the tank if it then comes to the inner
  side of a `main` plate: it is inside. Through a mudguard it flies on.
- Penetration falls with distance. It and damage vary by up to 20%.
- After a bounce a shell keeps half its speed and 60% of its penetration.
- HE and APHE that do not pierce do 40% of their damage and HESH 55%, however thick the
  plate (`burst` in `combat.rs`).
- HE and HESH also hurt whatever else stands within their radius: up to half the damage, less with
  the distance and by 1.1 per mm of armour, and never more than a hit that does not pierce.

## Modules

A shell inside goes on for ten calibres, at least 1 m, and may hurt what it passes.

| Broken | Effect |
|---|---|
| Ammunition rack | the tank blows up |
| Fuel tank | fire |
| Engine | no driving; sometimes fire |
| Track | no driving |
| Turret ring | the turret does not turn |
| Gun | the main gun does not fire; damaged, it aims worse |
| Optics | half the view |

The crew mends broken modules to half. There is no crew to hurt.

## Ramming

Tanks of two teams that meet at 3 m/s or more hurt each other (`Battle::part`, `ram_damage`).
The energy is `½ · m·n / (m + n) · v²` with the masses and the closing speed; each kilojoule is worth
0.3 damage in all. Each tank takes the share of the other one's mass, times 0.8 if it meets the other
with its front and 1.2 if not. From 7 m/s a tank hit in the side also takes the damage on that track.
Pushing on does no more harm; the two must first be apart for a second. Falling onto a tank counts.
Friends only push each other, unless friendly fire is on. `ram_scale` in the rules multiplies it, 0
turns it off.

## Upgrades

Most upgrades (`assets/upgrades.json`) change a tank's figures before the battle, and the battle runs with
that tank (`Assets::equip`). Some change a rule, by `Tank::perks`:

- **Blow-out panels**: a broken ammunition rack costs 35% of full health and half of all rounds
  instead of the tank. Until it is mended the gun loads 1.5 times slower.
- **Repair kit**: modules are mended up to full, not half.
- **Flash hider**: a shot gives the tank away for less than 4 s.
- **Scissors telescope**: the view range is another one while standing (below 0.5 m/s) than while moving.
- **Sticky fuel**: each puff of flame is likelier to set a tank on fire.
- **Ram bow** multiplies what ramming deals and what it takes.
- **Stabiliser** scales what moving and turning add to the aim, **off-road tyres** what soft
  ground takes from wheels.

The rule `upgrades` turns all of them off. Bots draw three (`upgrades::draw`), more often those that suit their
class. Records keep the version of the tank without upgrades and list the upgrades beside it.

## Driving on springs

The rule `sprung` ("Driving" in the lobby, on at first; `--plain` for a hosted test) picks `sprung.rs` over the
plain driving. Engine, brakes, top speed and rate of turn are the same code (`drive::engine`, `drive::steer`).

- The hull stands on five springs a side, more at the ends of the tracks and under the belly, in steps of 1/90 s.
  It dips, leans and rocks, also from the gun's recoil. Things lower than 0.45 m are climbed.
- The springs are firm (0.1 m of sag) and strongly damped, so a tank dips once and is still, and they hardly push back (`REBOUND`, `THUD`), so a landing ends
  with a thud and not with another leap.
- Off the road there are ruts of up to 4 cm (`bump`), as the heights of the maps are too coarse to rock a tank. They
  are reckoned from the place alone, so a client gets the same, and are not drawn.
- Grip grows with the load on the tracks: 0.7 along, 0.95 across and 0.8 once it slides. Fast tanks drift in turns.
- Walls and tanks push at the place where they touch, so they turn and tilt the hull (`strike`, `collide`).
- The middle of mass is kept low enough that no tank tips over by braking or turning. Leaning over 45 degrees
  something helps it up, and it never leans beyond 66.
- `Body` keeps `slide` and `tilt` for it. The client repeats the same steps, as with the plain driving.

`cargo run --release -p tanks-sim --example drives` compares both for every tank and over all maps, `-- battles` in
battles of bots. Top speed and turning on the spot are the same, and it takes 2% longer to stop. A few fast tanks lose
up to a third of their speed in a long turn, and short ones dip by up to 6 degrees when braking hard.
Bots hit about as often, but hide a little less well behind ridges and corners. A client was
off by 4 mm on average after 200 ms. A step takes about 6 us instead of 0.8.

## Leaving the ground

A tank follows the land only as long as that rises or falls no faster than the tank would fly
(`Body::fall`). Over a crest or a drop it flies on, falls at 9.81 m/s² and lands. In the air it cannot
drive, brake or turn. Landing does no harm.

## Sight

An enemy is shown only while someone on the team sees it, and 4 s after. Within 45 m all are seen.
Four times a second (`Battle::sees`), rays go from a tank's two viewpoints, the top of its turret and
the gun, to six points of the enemy: top, gun and the middles of the hull's sides. One ray that gets
through is enough. So there is no fixed concealment: it depends on who looks from where.

- Houses and land stop a ray.
- A ray carries as far as the viewer's `view_range`, times 1 less the enemy's `concealment`: `still`,
  `moving`, or `fired` for 4 s after any shot, machine guns included.
- Foliage on the ray shortens that, and several pieces multiply, down to 12% at the least:

| Foliage | Distance left | Which |
|---|---|---|
| light | 70% | pale bushes with white blossom |
| medium | 50% | green bushes, hedges, vines, crowns of trees |
| dense | 35% | dark bushes with red berries, hop rows |

- Foliage within 15 m of the viewer does not hinder it. The game draws it see-through, of trees the leaves.
- Foliage within 15 m of a tank that fired in the last 4 s does not hide it. Farther off it still does.
- Its boxes are what hides. They follow its shape, and its leaves fill them. Bushes stop nothing and stay; hedges, vines
  and hop rows fall when run over and then no longer hide. Grass, reeds and fences never hide.
- **Trees** hide with their crowns, not their stems. Oaks, ashes, willows and conifers have leaves down to
  a tank's hull; birches and palms are bare below, so that standing ones hide little on level ground.
  A tank fells any of them by its stem, and then the crown **hides on where it lies**. Which way a tree
  falls follows from the map alone (`Ground::fall`): the server, the players and who joins later
  all have it in the same place, knowing only that it was felled. It does not fall into a house
  if another way is free, and it lies along the slope.

On the map, the white circle is the own view range. The yellow one is the distance from which the
enemy with the longest view sees the tank in the open at this moment.
