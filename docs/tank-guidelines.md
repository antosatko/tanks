# Tank guidelines

How strong a tank may be, by tier and class, and how to add a new one.

You shape the tank in Sprocket: its armour, gun, engine and weight. These rules
turn that into health, rate of fire, speed and the rest, so that every tank has
a fair chance against others of its tier. You need no code to follow them.

**Where the numbers live.** Every table between `<!-- table -->` marks is
written by `tools/balance.py` from `tools/balance_tables.json`. Change numbers
in the JSON file, never here, then run `python tools/balance.py --doc`.

## 1. In short

1. Pick a tier (1 to 10) and let the design decide the class (section 2).
2. Keep mass, armour and calibre in the ranges of section 9.
3. Leave a weak spot in front (section 6).
4. Pay for what is outstanding with something else (section 5).
5. Run the tool. It sets the remaining stats, fights the duels and names what is
   out of range (section 8).

## 2. Class and tier

### Class

Go down the list and stop at the first line that fits.

| Class | The design |
|---|---|
| **spg** | A howitzer or gun of 100 mm or more that fires mainly high explosive: the gun raises to 45° or more, or the shell is slower than 450 m/s. A full turret does not change this. |
| **td** | The main gun is not in a turret that turns all round. Or it is, but the gun is of the next tier while the armour is no better than a medium's. |
| **light** | Up to 0.75 times the mass of the tier's medium. Up to 0.85 if its engine gives at least 1.15 times the medium's power per tonne. |
| **heavy** | From 1.4 times the mass of the tier's medium. From 1.2, only if at least half of its front stops the tier's usual gun. |
| **medium** | Everything else. |

### Tier

The designer chooses the tier. The design should agree in at least two of three:

- **Gun:** its damage per shot lies in the range of the class and tier.
- **Armour:** the front plates lie in the range of the class and tier.
- **Mass:** it lies in the range of the class and tier.

If two of them point to another tier, move the tank there. A single trait two
tiers ahead can stay, and has to be paid for (section 5).

### Borderline tanks of today

| Tank | Class | Why |
|---|---|---|
| Kätzchen 76 (4) | td | The gun sits in the hull and swings 8° each way. The turret only holds the commander. |
| 76,2 mm ShH 6,3 900-LP (6) | td | A full turret on the hull of the T-17, but a 900 m/s gun that out-penetrates the tier. Called a howitzer, it does not raise far enough to work as one. |
| 105 mm ShH (5), 152 mm ShKH (8) | spg | Full turrets, but howitzers that raise to 70°. |
| 50 mm ShPLK (7) | light | An anti-aircraft autocannon at 0.75 of a medium's mass. |
| PzKpfw 38(t) Ausf. G (3) | medium | A light tank in its day. At 0.87 of the mass of a tier 3 medium it does a medium's work, slower than the Pz. 39. |
| PM-1 (4) | medium | At 0.79 of a medium's mass it could be light, but its engine gives only 1.12 times the medium's power per tonne. |
| TNH 57/900 (5), Kätzchen T40 (6) | light | Both just under 0.75 of a medium's mass, with more power per tonne. |
| Tatra TT vz. 35 (4) | heavy | Half as heavy again as its tier, three turrets, slow. |
| Lt vz. 28 (2) | heavy | Light by name only: a heavy's mass and side armour for its tier, and 32 km/h. |
| BVP-78 (9) | light | Lighter and thinner than any light should be. Its missiles and its speed have to pay for that. |
| Skoda T-40 (7) | medium | 1.38 times the usual medium's mass, but most of its front lets the tier's shells through. |
| Skoda T 60 (10) | medium | The turret front is a heavy's, but at 37 t the hull is not. |

## 3. How a stat is made

Each tier has a reference: its usual medium tank. Each class multiplies it.

> usual value = reference of the tier × usual factor of the class
> lowest and highest = reference × lowest and highest factor of the class

<!-- table: reference -->
| The usual medium tank | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mass, t | 5.5 | 7 | 9.5 | 12 | 14.5 | 19 | 23.5 | 29 | 34 | 39 |
| Health | 180 | 270 | 370 | 490 | 640 | 820 | 1040 | 1280 | 1560 | 1880 |
| Penetration at 100 m, mm | 25 | 38 | 55 | 80 | 100 | 120 | 145 | 175 | 205 | 240 |
| Damage per shot | 15 | 45 | 62 | 90 | 115 | 150 | 185 | 230 | 275 | 330 |
| Damage per minute | 450 | 560 | 740 | 930 | 1180 | 1440 | 1740 | 2050 | 2420 | 2820 |
| Power, kW/t | 9 | 10 | 11 | 12 | 14.5 | 16 | 17.5 | 18.5 | 19.5 | 19.5 |
| Top speed, km/h | 40 | 41 | 42 | 44 | 45 | 46 | 48 | 49 | 50 | 50 |
| View range, m | 300 | 310 | 320 | 330 | 340 | 350 | 360 | 370 | 380 | 390 |
| Hull turning, °/s | 40 | 40 | 40 | 40 | 40 | 41 | 42 | 43 | 44 | 45 |
| Turret turning, °/s | 36 | 36 | 36 | 36 | 37 | 38 | 39 | 40 | 41 | 42 |
| Aim time, s | 1.8 | 1.9 | 2 | 2.1 | 2.1 | 2.2 | 2.2 | 2.3 | 2.3 | 2.3 |
| Dispersion, m at 100 m | 0.46 | 0.45 | 0.44 | 0.43 | 0.41 | 0.4 | 0.38 | 0.37 | 0.36 | 0.35 |
<!-- end -->

Usual factor, with lowest and highest in brackets:

<!-- table: classes -->
| Times the medium tank | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| Mass | 0.65 (0.42 to 0.85) | 1 (0.75 to 1.4) | 1.6 (1.2 to 2.1) | 0.95 (0.45 to 1.6) | 1.05 (0.6 to 1.7) |
| Health | 0.82 (0.68 to 1) | 1 (0.85 to 1.2) | 1.2 (0.95 to 1.4) | 0.88 (0.62 to 1.1) | 0.78 (0.62 to 1) |
| Penetration at 100 m | 0.92 (0.8 to 1.08) | 1 (0.87 to 1.15) | 1.05 (0.9 to 1.2) | 1.15 (1 to 1.3) | 0.9 (0.75 to 1.05) |
| Damage per shot | 0.85 (0.6 to 1.25) | 1 (0.7 to 1.35) | 1.15 (0.85 to 1.5) | 1.25 (0.85 to 1.85) | 2.2 (1.6 to 3.2) |
| Damage per minute | 0.9 (0.7 to 1.15) | 1 (0.8 to 1.25) | 0.93 (0.7 to 1.15) | 1.05 (0.65 to 1.4) | 0.8 (0.6 to 1.15) |
| Power | 1.25 (0.95 to 1.6) | 1 (0.75 to 1.3) | 0.7 (0.5 to 0.95) | 0.95 (0.65 to 1.3) | 0.85 (0.6 to 1.15) |
| Top speed | 1.25 (1.05 to 1.4) | 1 (0.8 to 1.15) | 0.72 (0.55 to 0.85) | 0.88 (0.65 to 1.1) | 0.8 (0.6 to 1) |
| View range | 1.06 (1 to 1.1) | 1 (0.96 to 1.04) | 0.97 (0.92 to 1) | 0.95 (0.9 to 1) | 0.88 (0.84 to 0.92) |
| Hull turning | 1.2 (1.05 to 1.35) | 1 (0.85 to 1.15) | 0.7 (0.55 to 0.85) | 0.8 (0.65 to 1) | 0.7 (0.55 to 0.85) |
| Turret turning | 1.2 (1 to 1.4) | 1 (0.8 to 1.2) | 0.7 (0.5 to 0.9) | 0.55 (0.35 to 0.75) | 0.4 (0.25 to 0.55) |
| Aim time | 0.9 (0.75 to 1.1) | 1 (0.85 to 1.2) | 1.15 (1 to 1.4) | 0.95 (0.8 to 1.2) | 1.8 (1.5 to 2.2) |
| Dispersion | 1.05 (0.95 to 1.2) | 1 (0.9 to 1.15) | 1.08 (1 to 1.2) | 0.88 (0.78 to 1) | 1.45 (1.25 to 1.7) |
| Reverse, share of top speed | 0.4 | 0.38 | 0.36 | 0.32 | 0.3 |
| Module health | 0.9 | 1 | 1.2 | 1 | 0.9 |
<!-- end -->

The blueprint then pulls the stat away from the usual, but only part of the way:

> stat = usual × (real ÷ usual) ^ keep, held to the lowest and highest

| Stat | Real value | Keep |
|---|---|---:|
| Penetration | DeMarre formula | 0.4 |
| Damage per shot | From calibre | 0.6 |
| Power per tonne | Engine formula | 0.5 |
| Top speed | Power per tonne | 0.5 |
| Hull turning | Power per tonne | 0.4 |
| Aim time | Calibre against the tier's usual; larger is slower | 0.3 |
| Dispersion | Barrel length in calibres; longer is better | 0.25 |
| Health, first guess | Mass | 0.2 |

Health and damage per minute are then settled together by the budget
(section 5). View range and turret turning are the usual values of the class,
because Sprocket says nothing useful about them.

### Concealment

The share of an enemy's view range that hides the tank in the open. It comes from the class and from
the size of the model, side and front averaged, against the usual size of its tier:

> still = class × (size ÷ usual size) ^ −0.7, held to 0.05 to 0.45

| | Light | Medium | Heavy | TD | SPG |
|---|---:|---:|---:|---:|---:|
| Standing still, usual size | 0.32 | 0.24 | 0.14 | 0.36 | 0.24 |
| Moving, part of it left | 85% | 60% | 50% | 50% | 40% |

For 4 s after a shot 45% of it is left with a 40 mm gun, falling to 12% at 150 mm and for flame.
The numbers are in `tools/balance_tables.json`. A low, narrow tank is hard to see: build it so if it
is to scout or to wait in ambush.

### Formulas

With calibre *d* in mm, propellant *p* in mm, barrel *L* in mm, shell mass *m*
in kg and speed *v* in m/s:

| What | Formula |
|---|---|
| Muzzle speed | *v* = 214 × (*p* ÷ *d*)^0.26 × (*L* ÷ *d*)^0.22 |
| Shell mass | *m* = 0.0000145 × *d*³; high explosive 0.0000124 × *d*³ |
| Speed after *x* metres | *v* × e^(−0.144 × (*d* ÷ 1000)² ÷ *m* × *x*) |
| Penetration (DeMarre) | 100 × (*v* ÷ 2000)^1.43 × *m*^0.71 ÷ (*d* ÷ 100)^1.07 |
| Damage from calibre | 230 × (*d* ÷ 88)^1.9 |
| Engine power, kW | litres × 110 × (0.5 + 0.5 × tech) × rpm ÷ 9549 |
| Reload, s | damage × shells per burst × 60 ÷ damage per minute |

Penetration at 500 m keeps the ratio to 100 m that the formula gives, about 0.93
for a 75 mm shell and 0.8 for a 24 mm one. The muzzle speed was fitted to the
guns whose real speed is known:

<!-- table: velocity -->
| Gun | Calibre | Propellant, mm | Barrel, m | Real m/s | Formula m/s | Error |
|---|---:|---:|---:|---:|---:|---:|
| 105 mm ShH 14,3 540-LP | 105 | 255 | 2.80 | 540 | 555 | +3% |
| TNH 57 900 | 57 | 495 | 3.30 | 900 | 917 | +2% |
| 50 mm ShPLK 2,12 1020-LP | 50 | 750 | 2.65 | 1020 | 1036 | +2% |
| 76,2 mm ShH 6,3 900-LP | 76 | 770 | 3.30 | 900 | 896 | -0% |
| 152 mm ShKH 435 675 - TVP | 152 | 755 | 3.80 | 675 | 659 | -2% |
| 100 mm ShPTK 16 900-TVP | 100 | 700 | 5.07 | 900 | 842 | -6% |
<!-- end -->

## 4. Guns

### Shells

| Shell | Penetration | Damage | Speed | Who has it |
|---|---|---|---|---|
| AP | by the rules above | 1 | 1 | every cannon but howitzers and recoilless guns |
| APCR | × 1.2 | × 0.8 | × 1.2 | 37 to 105 mm, from 650 m/s |
| HEAT | the same at any distance | 1 as main shell, 0.72 on an spg | 0.9 on an spg | recoilless guns, and the spg as second shell |
| HE | 0.3 × calibre | × 1.3; 1 on an spg | × 0.9; 1 on an spg | from 37 mm; main shell of an spg |

- HE has a blast radius of 0.03 m per mm of calibre. Where it does not get
  through, it does half its damage less 1.1 per mm of armour.
- No shell may do more than half the health of the tier's reference tank. With
  the 20 % roll no tank dies to one shell of its own tier.
- Damage to modules is 0.65 of the damage.
- Two equal main guns count as one: each reloads twice as long.
- A second, smaller cannon gets 0.3 of the main gun's damage per minute, and the
  main gun gives up as much.
- A tank carries shells for 7 times the reference health, 20 to 120 rounds.

### Autocannons

Up to 30 mm a cannon is always automatic. Up to 57 mm it is if the mount raises
to 45° or more, as on anti-aircraft guns. It fires bursts of 5, one shell every
0.008 s per mm of calibre, does 0.7 of the damage per shell, and carries 45
bursts. Damage per minute stays that of the class. The gain is a full burst into
a gap; the price is less penetration and staying in view while firing.

### Autoloaders

Some tanks have a magazine of 2 to 6 shells. They leave 1 to 4 s apart, then the
whole magazine is loaded. The full cycle is 5 % longer than for as many shots from
a single loader, so damage per minute is 5 % lower: the price of the quick shots.
`OVERRIDES` in `tools/balance.py` lists these tanks with their shots and times.

### Flamethrowers and rockets

`special_guns` in `tools/balance_tables.json` holds their numbers. Flame (PM-1) reaches 75 m and
ignores slopes. Behind plates over 40 mm it does 35 % of its damage, and each puff that hurts may
set the tank on fire. Its damage per minute is 1.5 times that of its class. Rockets
(Holub 2x75) are a second gun: a salvo of 16 HE rockets every 45 s.

### Machine guns

Sprocket's 20 mm guns stand for machine guns: up to 40 mm of propellant for the
light one, up to 80 mm for the medium one, more for the heavy one.

<!-- table: machine-guns -->
|  | Light, 7.92 mm | Medium, 7.92 mm | Heavy, 15 mm |
|---|---:|---:|---:|
| Penetration at 100 / 500 m, mm | 9 / 3 | 11 / 3 | 28 / 10 |
| Damage per shot, second / main gun | 1 / 2 | 1 / 2 | 2 / 2 |
| Burst, shots x gap s | 60 x 0.11 | 80 x 0.09 | 30 x 0.14 |
| Whole cycle as second gun, s | 12 | 12.5 | 9.5 |
| Damage per minute as second gun | 300 | 384 | 379 |
| Shell speed, m/s | 755 | 800 | 880 |
| Dispersion, m at 100 m | 0.7 | 0.6 | 0.5 |
| Rounds | 2400 | 3200 | 1500 |
<!-- end -->

- As a second gun they scare thin side armour and cost no budget. They do not
  grow with the tier.
- As a main gun they suit tiers 1 and 2 only. Then the reload follows from the
  damage per minute of the class, like any other gun. Above that they no longer
  get through anything.

## 5. The budget

Whatever a tank does better than the reference, it must do something else worse.
Each trait earns points against the tier's reference:

> points = 100 × ln(value ÷ reference) × weight

Close to the reference this simply means **1 % better is 1 point**; twice as good
is 69 points.

| Trait | Value | Weight |
|---|---|---:|
| Toughness | health ÷ share of the tier's shells that get through (front 0.8, side 0.2) | 1 |
| Firepower | damage per minute × chance to get through the tier's armour | 1 |
| Volley | damage per shot; × √shells in a burst, × number of main guns | 0.15 |
| Mobility | mean of top speed and power per tonne | 0.4 |
| View | view range | 0.5 |
| Handling | mean of aim time and dispersion, less is better | 0.2 |

The sum must come to the budget of the class, give or take 10. It is the last row here;
the rows above it are the armour rules of section 6, with plates as multiples of the
tier's reference penetration:

<!-- table: armour-rules -->
|  | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| Front plates | 0.15 to 0.6 | 0.25 to 0.8 | 0.45 to 1.1 | 0.1 to 1.2 | 0.05 to 0.7 |
| Side plates | 0.08 to 0.4 | 0.12 to 0.45 | 0.2 to 0.65 | 0.05 to 0.45 | 0.04 to 0.35 |
| Rear plates | 0.05 to 0.35 | 0.08 to 0.4 | 0.12 to 0.6 | 0.04 to 0.4 | 0.03 to 0.35 |
| Open share of the front | 45% to 100% | 35% to 85% | 25% to 70% | 25% to 100% | 40% to 100% |
| Gun depression, at least | 8° | 6° | 6° | 5° | 3° |
| Budget, points | +17 | +20 | +20 | +10 | -30 |
<!-- end -->

- The last row already holds the raise: `raise` in `tools/balance_tables.json`, points
  that every tank gets on top. They buy as much health as rate of fire, so 20 points
  are 10 % more of each, and the upper limits of both move along.
- An spg gets less because it hits from where nobody hits back.
- A tank destroyer gets less because its penetration also works on higher tiers.
- Armour is given by the blueprint, so the tool moves health and rate of fire
  together until the sum is right, or until both reach their limits. A tank that
  reaches both limits needs another shape, gun or tier.

**What one trait costs.** To keep the sum, give up one of these:

| Outstanding trait | Points | Paid for by, for example |
|---|---:|---|
| Shells get through half as often | +69 | 30 % less health and 30 % less damage per minute |
| 20 % more health | +18 | 17 % less damage per minute |
| 30 % more damage per shot | +4 | 4 % less damage per minute |
| 25 % faster with 25 % more power per tonne | +9 | 9 % less health |
| 6 % more view range | +3 | 3 % less health |
| 15 % better aim time and dispersion | +3 | 3 % less damage per minute |

The tanks of today:

<!-- table: budget -->
| Tank | Tier | Class | Toughness | Firepower | Volley | Mobility | View | Handling | Sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AH-IV-R1 | 1 | light | +11 | -6 | -5 | +15 | +3 | +2 | +20 |
| LT vz. 25 | 1 | light | +20 | -13 | +4 | +8 | +3 | -2 | +20 |
| Praga MT vz. 27 | 1 | light | +25 | -25 | +4 | +12 | +3 | -2 | +16 |
| Renault FT | 1 | light | -3 | +11 | +4 | +10 | +3 | -2 | +22 |
| Tančík vz. 33 | 1 | td | -8 | +8 | +6 | +6 | -3 | +2 | +11 |
| TKS | 1 | td | -13 | +21 | +6 | +6 | -3 | +3 | +20 |
| 4TP | 2 | light | -4 | +49 | -10 | +16 | +3 | +3 | +56 |
| 35M István | 2 | light | +23 | -17 | -1 | +10 | +3 | +0 | +18 |
| KhTZ-16 | 2 | td | -27 | +86 | +12 | -6 | -9 | -3 | +54 |
| Kosmaj | 2 | light | -5 | +5 | -1 | +16 | +3 | +0 | +19 |
| Lt vz. 24 | 2 | medium | +1 | +23 | +0 | +0 | +0 | -1 | +21 |
| LT vz. 35 | 2 | light | +1 | +8 | -1 | +10 | +3 | -1 | +20 |
| LTL | 2 | light | -14 | +11 | +2 | +12 | +3 | +3 | +17 |
| Praga MT vz. 30 | 2 | light | +19 | +1 | -1 | +9 | +3 | -1 | +30 |
| Skoda MU-6 III | 2 | light | -21 | +16 | +2 | +7 | +3 | -1 | +6 |
| Škoda Š-I-D | 2 | td | -17 | +21 | +1 | +6 | -3 | +2 | +11 |
| T-12 | 2 | medium | +10 | +16 | +3 | +6 | +0 | -2 | +33 |
| TNH | 2 | light | -9 | +13 | -1 | +11 | +3 | +0 | +16 |
| Vickers Mk. E | 2 | medium | -5 | +22 | +4 | +0 | +0 | -2 | +20 |
| Gazi | 2 | heavy | +128 | -33 | +6 | -12 | -1 | -4 | +83 |
| LT-10 | 2 | medium | +204 | -21 | +4 | +0 | +0 | -2 | +185 |
| Lt vz. 28 | 2 | heavy | +131 | -33 | +5 | -8 | -1 | -4 | +89 |
| Poštolka | 2 | light | -21 | +17 | +3 | +16 | +3 | -1 | +17 |
| ShH vz. 34 | 2 | spg | -33 | +1 | +20 | +1 | -6 | -13 | -30 |
| 7TP | 3 | light | -12 | +16 | -4 | +15 | +3 | +1 | +19 |
| 37M Hunyadi | 3 | light | +12 | -6 | +0 | +8 | +3 | +0 | +17 |
| GMC M67 | 3 | td | -47 | +16 | +9 | +0 | -3 | -1 | -25 |
| LT vz. 38 | 3 | light | -2 | +14 | -4 | +16 | +3 | +1 | +28 |
| M5 Stuart | 3 | light | -1 | -3 | -4 | +23 | +4 | +2 | +20 |
| Praga TT vz. 32-II | 3 | heavy | +26 | +0 | +6 | -5 | -2 | -4 | +21 |
| Pz. 39 mod 1941 | 3 | light | -3 | +8 | +0 | +8 | +3 | -1 | +15 |
| PzKpfw 38(t) Ausf. G | 3 | light | +18 | +1 | -4 | +7 | +3 | +9 | +34 |
| ShPTK vz. 34 | 3 | td | -7 | +20 | +2 | -2 | -3 | +1 | +11 |
| Škoda MT vz. 36 | 3 | medium | +22 | -2 | +1 | +1 | +0 | -1 | +21 |
| Škoda Š-III | 3 | medium | +6 | +10 | +1 | +6 | +0 | -1 | +21 |
| ShH vz. 38 | 3 | spg | +8 | +24 | +24 | +1 | -5 | -13 | +39 |
| Char G1 | 3 | heavy | +136 | -24 | +6 | -14 | -1 | -5 | +98 |
| BM-38 (p) | 4 | heavy | +22 | +13 | +4 | -14 | -2 | -4 | +20 |
| Kätzchen 38t 3.7cm | 4 | light | +19 | +44 | -6 | +16 | +3 | +7 | +83 |
| Kätzchen 76 | 4 | td | +55 | -41 | +7 | +2 | -2 | +1 | +22 |
| PM-1 | 4 | medium | +48 | +56 | -11 | +2 | +0 | -6 | +90 |
| Praga V-8-H | 4 | medium | +12 | +23 | -4 | +6 | +0 | +0 | +37 |
| PTBK | 4 | td | -36 | +34 | +9 | +6 | -2 | -3 | +6 |
| Tatra T-III | 4 | heavy | +17 | +17 | -1 | -9 | -2 | -3 | +20 |
| Tatra TT vz. 35 | 4 | heavy | +6 | +23 | +4 | -8 | -2 | -4 | +20 |
| BT-42 | 4 | spg | +5 | +5 | +22 | +6 | -5 | -13 | +20 |
| Pz. IV D | 4 | medium | -9 | +6 | +5 | +8 | +0 | -2 | +8 |
| ShPTK vz. 38 | 4 | td | -12 | +6 | +7 | +1 | -2 | +0 | +0 |
| Bergepanzer 38(t) | 5 | spg | +10 | -18 | +19 | -9 | -6 | -13 | -18 |
| 105 mm ShH 14,3 540-LP | 5 | spg | +8 | +11 | +17 | +1 | -5 | -2 | +31 |
| Avala | 5 | medium | +12 | -2 | +3 | +8 | +0 | -1 | +20 |
| Krahujec | 5 | light | +5 | +5 | -2 | +16 | +3 | +0 | +27 |
| PTBK 2x | 5 | td | -41 | +38 | +17 | +6 | -3 | +7 | +24 |
| St vz. 41 | 5 | medium | +17 | -1 | +3 | +1 | +0 | -1 | +19 |
| T-9 | 5 | medium | +2 | +12 | +3 | +4 | +0 | -1 | +19 |
| TNH 57 900 | 5 | light | -15 | +3 | +6 | +15 | +3 | +1 | +13 |
| 25TP KSUS | 5 | medium | +2 | +6 | +3 | -4 | +0 | -1 | +7 |
| Jagdpanzer 38(t) | 5 | td | -13 | +13 | +5 | -4 | -3 | +1 | -1 |
| Škoda T-24 | 5 | medium | +12 | +9 | +3 | +5 | +0 | -1 | +28 |
| SMK | 5 | heavy | +24 | -5 | +5 | -9 | -1 | -4 | +9 |
| TT vz. 41-2 | 5 | heavy | +74 | -32 | +4 | -7 | -1 | -3 | +34 |
| Skoda T-17 | 6 | light | -47 | +20 | +16 | +16 | +5 | +3 | +13 |
| Kätzchen T40 | 6 | light | +2 | +5 | +0 | +7 | +3 | +0 | +17 |
| M5 Stuart 90 | 6 | light | -25 | +25 | +4 | +13 | +3 | -1 | +18 |
| Pz Hb 155 | 6 | spg | -7 | -5 | +24 | -10 | -6 | -11 | -16 |
| Pz. IV H | 6 | medium | -3 | +17 | +1 | +4 | +0 | -1 | +19 |
| ShPTK vz. 40 | 6 | td | -3 | +7 | +4 | -1 | -3 | +1 | +5 |
| Škoda Š-IV-A | 6 | medium | +11 | +16 | +1 | +0 | +0 | +0 | +29 |
| Skoda T-25 | 6 | medium | +5 | +8 | +1 | +6 | +0 | +0 | +20 |
| T-11 | 6 | medium | +9 | +9 | +1 | +0 | +0 | +0 | +20 |
| Kätzchen 38t | 6 | td | -11 | +27 | +2 | +11 | -3 | +2 | +29 |
| Pz 47 | 6 | light | -4 | +11 | +0 | +8 | +3 | +1 | +18 |
| X1A2 | 7 | light | -23 | +17 | +1 | +11 | +3 | -1 | +8 |
| 44M Tas | 7 | heavy | +41 | -9 | +1 | -11 | -2 | -2 | +19 |
| 50 mm ShPLK 2,12 1020-LP | 7 | td | -36 | +43 | -7 | +7 | +0 | +14 | +21 |
| 76,2 mm ShH 6,3 900-LP | 7 | td | -24 | +35 | +1 | +6 | -3 | +2 | +16 |
| Barbaros | 7 | heavy | +62 | -9 | +6 | -18 | -2 | -4 | +36 |
| Durmitor | 7 | medium | +11 | +0 | +2 | +8 | +0 | -1 | +20 |
| Holub 2x75 | 7 | medium | +16 | +18 | +9 | +1 | +0 | -1 | +43 |
| Jestřáb | 7 | medium | +16 | -2 | -1 | +8 | +0 | -1 | +21 |
| Skoda T-40 | 7 | medium | +4 | +12 | +2 | +9 | +1 | +0 | +28 |
| Triglav | 7 | medium | +14 | +0 | +2 | +4 | +0 | -1 | +19 |
| Akıncı | 7 | light | -22 | +16 | +3 | +17 | +5 | +0 | +19 |
| Semovente 105/40 | 8 | td | -35 | -18 | +3 | +0 | -4 | +0 | -53 |
| 152 mm ShKH 435 675 - TVP | 8 | spg | -16 | +17 | +17 | +2 | -6 | -11 | +2 |
| BVP-64 | 8 | light | +12 | -9 | +1 | +3 | +3 | +2 | +12 |
| Cihla | 8 | heavy | +44 | -14 | +6 | -11 | -2 | -4 | +20 |
| Cotswold | 8 | medium | +20 | -2 | -1 | +1 | +0 | +0 | +19 |
| Praga TJ-88 | 8 | td | -30 | +29 | +1 | +16 | +8 | +3 | +26 |
| Sipahi | 8 | medium | +0 | -18 | +11 | +1 | +0 | +0 | -7 |
| Skoda T 27 | 8 | medium | +2 | +5 | +10 | +6 | +0 | +0 | +23 |
| T-52 | 8 | medium | +29 | -6 | +2 | +4 | +0 | -1 | +29 |
| TR-60 | 8 | heavy | +57 | -34 | +6 | -5 | -2 | -4 | +20 |
| BVP-78 | 8 | light | -3 | +40 | -24 | +18 | +4 | +4 | +38 |
| TR-38 | 8 | medium | +20 | -3 | +2 | +1 | +1 | -2 | +19 |
| TVP vz. 44 FUTURA | 8 | heavy | +50 | -25 | +4 | -11 | -2 | -4 | +13 |
| vz. 44 FUTURA | 8 | spg | +3 | +47 | +14 | -21 | +0 | -11 | +31 |
| Yavuz | 8 | heavy | +57 | -28 | +4 | -8 | -2 | -3 | +20 |
| 100 mm ShPTK 16 900-TVP | 9 | td | -32 | -14 | +1 | +4 | -10 | +1 | -51 |
| LT-62B Vydra | 9 | light | -16 | +19 | +0 | +15 | +3 | +0 | +21 |
| Hetman | 9 | heavy | +70 | -34 | +5 | -11 | -1 | -2 | +26 |
| Mızrak | 9 | td | +20 | -23 | +9 | -2 | -3 | -1 | +0 |
| Orel | 9 | medium | +13 | -1 | +1 | +8 | +0 | -1 | +20 |
| Praga SH-250 | 9 | spg | -121 | -7 | +25 | -9 | -6 | -13 | -131 |
| Skoda T-28 | 9 | medium | -5 | +7 | +7 | +6 | +0 | +0 | +15 |
| TNH Ta | 9 | medium | -1 | -2 | +11 | +7 | +0 | +0 | +15 |
| TR-23 | 9 | light | +7 | +9 | +5 | +11 | +3 | +2 | +38 |
| Vercors | 9 | medium | +1 | -7 | +9 | +2 | +0 | +0 | +5 |
| vz. 77 DANA | 9 | spg | -42 | +37 | +15 | +12 | -6 | -7 | +9 |
| Fatih | 9 | heavy | +74 | -35 | +5 | -9 | -1 | -3 | +30 |
| T105E1 | 9 | heavy | +85 | -51 | +2 | -12 | -1 | -2 | +20 |
| TVP 115 | 10 | heavy | +80 | -35 | +2 | -9 | -2 | -2 | +35 |
| Hançer | 10 | light | -22 | +6 | +10 | +15 | +3 | +1 | +12 |
| IS-130 | 10 | heavy | +88 | -38 | +4 | -12 | -2 | -3 | +37 |
| Kebne | 10 | medium | +11 | +9 | +0 | +1 | +0 | +0 | +21 |
| Praga TJ-100 | 10 | medium | -9 | +12 | +7 | +5 | +0 | +1 | +15 |
| Praga TJ-120 | 10 | heavy | +30 | -1 | +3 | -7 | -2 | -2 | +20 |
| ShKH vz. 64 | 10 | spg | -15 | +40 | +19 | -4 | -6 | -10 | +23 |
| Skoda T-28 86 | 10 | medium | -3 | -3 | +8 | +3 | +0 | +0 | +6 |
| Skoda T 60 | 10 | heavy | +59 | +5 | +1 | -8 | -5 | -2 | +50 |
| Sturmkater 25 cm | 10 | spg | +41 | -23 | +19 | -8 | -6 | -13 | +10 |
| T-55A | 10 | medium | +20 | -6 | -1 | -3 | +0 | -1 | +10 |
| TNH Ta skarab | 10 | heavy | +40 | -14 | +3 | -6 | -2 | -3 | +19 |
| X103D | 10 | heavy | +58 | -34 | +6 | -5 | -2 | -3 | +20 |
<!-- end -->

## 6. Armour and weak spots

How thick plates may be stands in the table of section 5 and, in mm, in section 9. "Front
plates" means the thickness that three quarters of the front do not exceed; for
sides and rear it is the middle value. Sloped plates count for more: a plate
struck at 60° is worth twice its thickness, less the shell's normalisation.

What counts in the end is the **open share**: the part of the front, seen from 0°
and 20°, that the usual gun of the same tier gets through.

Every tank must have:

| Weak spot | How large | How weak |
|---|---|---|
| One in front, reachable by aiming | at least 0.5 × 0.5 m in one piece | a shell of the tier's usual gun aimed at it gets through at least half the time |
| The front as a whole | the open share of the class | the tier's usual gun gets through |
| The sides | at least half of the side, seen square on | 0.65 × the tier's penetration or less |
| The rear | at least half | 0.6 × the tier's penetration or less |

Good weak spots are the lower front plate, a hull machine gun, the driver's hatch,
the cupola and the edge of the turret ring. Do not hide the only one behind the
gun or below 0.5 m, where any bump covers it.

Spaced armour (skirts, boxes, mantlets over a turret face) costs a shell its
thickness and does no harm to the tank when hit. It may cover a weak spot only if
both together stay as weak as the table asks.

A plate is spaced when another wall of the same part stands up to 0.4 m behind it
(1.1 m at the sides of the hull, across the track), or when it is a mudguard with only
the track below. The innermost wall is the base. Grilles of thin slats stay base. `tools/sprocket/layers.py` decides
this on export, and the Armour tab of the workbench can overrule it for each plate.

### Hit rules used here

These are the rules of the simulation. If they change, change `combat` in
the JSON file and run the tool again.

| Rule | AP | APCR | HEAT | HE |
|---|---:|---:|---:|---:|
| Turned towards the plate by | 5° | 2° | 0° | 0° |
| Bounces off from | 70° | 70° | 85° | never |

- AP and APCR over 2 times the plate's thickness turn in further, by
  1.4 × calibre ÷ (2 × thickness). Over 3 times they never bounce.
- A track costs a shell 15 mm. HEAT loses half its penetration per metre behind
  the first thing it strikes. HE goes off on the first thing it strikes.
- Penetration and damage stray by up to 20 %, mostly much less.

## 7. Matches of mixed tiers

Admins may allow any tiers and any spread. These limits keep that playable:

| Limit | Value | Why |
|---|---|---|
| Health from one tier to the next | at most × 1.5 up to tier 3, × 1.35 above | One tier up is an advantage, not a wall. |
| Penetration from one tier to the next | at most × 1.55 up to tier 4, × 1.25 above | The same. |
| Side plates | at most 0.65 × the tier's penetration | A gun two tiers lower still gets through a flank. |
| Damage per shot | at most half the tier's reference health | Nobody of the same tier dies to one shell. |
| View range, turning, speed | grow by a third or less over all ten tiers | A low tank can still scout, flank and capture. |
| HE | half damage even where it does not get through | There is always something to shoot. |

What a gap in tiers does, from duels of all tanks of today at 150 m (middle
values, in seconds):

<!-- table: mixed -->
| Tiers apart | Lower kills higher, front s | Higher kills lower, front s | Lower kills higher, side s | Higher kills lower, side s | Lower cannot hurt the side |
|---|---:|---:|---:|---:|---:|
| 0 | 33 | 33 | 29 | 29 | 0% |
| 1 | 50 | 23 | 38 | 20 | 0% |
| 2 | 79 | 17 | 52 | 14 | 0% |
| 3 | 116 | 11 | 66 | 9 | 2% |
| 4 | 165 | 7 | 94 | 6 | 5% |
<!-- end -->

Advice for admins:

- **Spread 1** (the default) suits every match.
- **Spread 2** works in teams. A tank two tiers down should flank and not trade
  shots in front.
- **Spread 3 or more** is for fun. The lower tanks live by scouting, capturing
  and shooting sides; give both teams the same mix of tiers.
- Always give both teams about the same sum of tiers, and the same number of spgs,
  at most 2 per 7 tanks.

## 8. Adding a tank from Sprocket

What comes from where:

| From the blueprint | From these rules |
|---|---|
| Tier, in the file name `T<tier> - <name>` | Class (section 2, entered by hand) |
| Mass | Health |
| Every plate, its thickness and slope | Penetration, damage and shells, starting from the gun |
| Calibre, propellant, barrel length, number of guns | Reload, bursts, aim time, dispersion, ammunition |
| Gun depression, elevation and traverse limits | Turret, gun and hull turning |
| Engine size, technology and speed | Engine power, top and reverse speed |
| Where engine, ammunition, fuel and turret ring sit | Health of the modules |
| Size, tracks and looks | View range, concealment |

Before exporting:

- [ ] The file is called `T<tier> - <name>.blueprint`.
- [ ] Class and tier agree with section 2.
- [ ] Mass, plates and calibre lie in the ranges of section 9.
- [ ] The body is closed: no gaps between plates, seen from any side.
- [ ] Skirts, boxes and mantlets are parts of their own, not of the body.
- [ ] There is a weak spot in front as large as section 6 asks.
- [ ] The gun lowers as far as section 6 asks for the class.
- [ ] Engine, ammunition and fuel are inside the body.
- [ ] Machine guns are 20 mm guns with the propellant length of section 4.

After exporting to `assets/tanks/`:

- [ ] Add the tank's id and class to `CLASSES` in `tools/balance.py`.
- [ ] Run `python tools/balance.py --doc`. It writes the stats of all tanks and the
      tables here.
- [ ] Read "Outside the guidelines". Change the blueprint, or accept it knowingly.
- [ ] There is no line starting with `WRONG`. It means that a tank is helpless in
      its tier, dominates it, or dies to one shell.
- [ ] Only if a rule cannot fit the tank: add a line to `OVERRIDES` and say why.

A new tank does not change the stats of the others.

## 9. Ranges by tier and class

### Mass, t
<!-- table: range-mass_t -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 2.3 to 4.7 | 4.1 to 7.7 | 6.6 to 11.6 | 2.5 to 8.8 | 3.3 to 9.3 |
| 2 | 2.9 to 6.0 | 5.2 to 9.8 | 8.4 to 14.7 | 3.1 to 11.2 | 4.2 to 11.9 |
| 3 | 4.0 to 8.1 | 7.1 to 13.3 | 11.4 to 19.9 | 4.3 to 15.2 | 5.7 to 16.1 |
| 4 | 5.0 to 10.2 | 9.0 to 16.8 | 14.4 to 25.2 | 5.4 to 19.2 | 7.2 to 20.4 |
| 5 | 6.1 to 12.3 | 10.9 to 20.3 | 17.4 to 30.5 | 6.5 to 23.2 | 8.7 to 24.6 |
| 6 | 8.0 to 16.1 | 14.2 to 26.6 | 22.8 to 39.9 | 8.6 to 30.4 | 11.4 to 32.3 |
| 7 | 9.9 to 20.0 | 17.6 to 32.9 | 28.2 to 49.4 | 10.6 to 37.6 | 14.1 to 39.9 |
| 8 | 12.2 to 24.6 | 21.8 to 40.6 | 34.8 to 60.9 | 13.1 to 46.4 | 17.4 to 49.3 |
| 9 | 14.3 to 28.9 | 25.5 to 47.6 | 40.8 to 71.4 | 15.3 to 54.4 | 20.4 to 57.8 |
| 10 | 16.4 to 33.1 | 29.2 to 54.6 | 46.8 to 81.9 | 17.6 to 62.4 | 23.4 to 66.3 |
<!-- end -->

### Front plates, mm
<!-- table: range-front -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 4 to 15 | 6 to 20 | 11 to 28 | 2 to 30 | 1 to 18 |
| 2 | 6 to 23 | 10 to 30 | 17 to 42 | 4 to 46 | 2 to 27 |
| 3 | 8 to 33 | 14 to 44 | 25 to 61 | 6 to 66 | 3 to 38 |
| 4 | 12 to 48 | 20 to 64 | 36 to 88 | 8 to 96 | 4 to 56 |
| 5 | 15 to 60 | 25 to 80 | 45 to 110 | 10 to 120 | 5 to 70 |
| 6 | 18 to 72 | 30 to 96 | 54 to 132 | 12 to 144 | 6 to 84 |
| 7 | 22 to 87 | 36 to 116 | 65 to 160 | 14 to 174 | 7 to 102 |
| 8 | 26 to 105 | 44 to 140 | 79 to 193 | 18 to 210 | 9 to 122 |
| 9 | 31 to 123 | 51 to 164 | 92 to 226 | 20 to 246 | 10 to 144 |
| 10 | 36 to 144 | 60 to 192 | 108 to 264 | 24 to 288 | 12 to 168 |
<!-- end -->

### Side plates, mm
<!-- table: range-side -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 2 to 10 | 3 to 11 | 5 to 16 | 1 to 11 | 1 to 9 |
| 2 | 3 to 15 | 5 to 17 | 8 to 25 | 2 to 17 | 2 to 13 |
| 3 | 4 to 22 | 7 to 25 | 11 to 36 | 3 to 25 | 2 to 19 |
| 4 | 6 to 32 | 10 to 36 | 16 to 52 | 4 to 36 | 3 to 28 |
| 5 | 8 to 40 | 12 to 45 | 20 to 65 | 5 to 45 | 4 to 35 |
| 6 | 10 to 48 | 14 to 54 | 24 to 78 | 6 to 54 | 5 to 42 |
| 7 | 12 to 58 | 17 to 65 | 29 to 94 | 7 to 65 | 6 to 51 |
| 8 | 14 to 70 | 21 to 79 | 35 to 114 | 9 to 79 | 7 to 61 |
| 9 | 16 to 82 | 25 to 92 | 41 to 133 | 10 to 92 | 8 to 72 |
| 10 | 19 to 96 | 29 to 108 | 48 to 156 | 12 to 108 | 10 to 84 |
<!-- end -->

### Rear plates, mm
<!-- table: range-rear -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 1 to 9 | 2 to 10 | 3 to 15 | 1 to 10 | 1 to 9 |
| 2 | 2 to 13 | 3 to 15 | 5 to 23 | 2 to 15 | 1 to 13 |
| 3 | 3 to 19 | 4 to 22 | 7 to 33 | 2 to 22 | 2 to 19 |
| 4 | 4 to 28 | 6 to 32 | 10 to 48 | 3 to 32 | 2 to 28 |
| 5 | 5 to 35 | 8 to 40 | 12 to 60 | 4 to 40 | 3 to 35 |
| 6 | 6 to 42 | 10 to 48 | 14 to 72 | 5 to 48 | 4 to 42 |
| 7 | 7 to 51 | 12 to 58 | 17 to 87 | 6 to 58 | 4 to 51 |
| 8 | 9 to 61 | 14 to 70 | 21 to 105 | 7 to 70 | 5 to 61 |
| 9 | 10 to 72 | 16 to 82 | 25 to 123 | 8 to 82 | 6 to 72 |
| 10 | 12 to 84 | 19 to 96 | 29 to 144 | 10 to 96 | 7 to 84 |
<!-- end -->

### Health
<!-- table: range-hp -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 122 to 199 | 153 to 239 | 171 to 279 | 112 to 219 | 112 to 199 |
| 2 | 184 to 298 | 230 to 358 | 256 to 418 | 167 to 328 | 167 to 298 |
| 3 | 252 to 409 | 314 to 491 | 352 to 572 | 229 to 450 | 229 to 409 |
| 4 | 333 to 542 | 416 to 650 | 466 to 758 | 304 to 596 | 304 to 542 |
| 5 | 435 to 707 | 544 to 849 | 608 to 990 | 397 to 778 | 397 to 707 |
| 6 | 558 to 906 | 697 to 1087 | 779 to 1269 | 508 to 997 | 508 to 906 |
| 7 | 707 to 1149 | 884 to 1379 | 988 to 1609 | 645 to 1264 | 645 to 1149 |
| 8 | 870 to 1415 | 1088 to 1698 | 1216 to 1980 | 794 to 1556 | 794 to 1415 |
| 9 | 1061 to 1724 | 1326 to 2069 | 1482 to 2414 | 967 to 1896 | 967 to 1724 |
| 10 | 1278 to 2078 | 1598 to 2493 | 1786 to 2909 | 1166 to 2285 | 1166 to 2078 |
<!-- end -->

### Calibre, mm
Calibres that suit a single-shot gun. For machine guns and autocannons see section 4.

<!-- table: calibre -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 14 to 27 | 15 to 27 | 17 to 28 | 17 to 33 | 24 to 44 |
| 2 | 25 to 48 | 27 to 49 | 31 to 51 | 30 to 59 | 43 to 78 |
| 3 | 30 to 57 | 32 to 57 | 36 to 60 | 35 to 70 | 51 to 93 |
| 4 | 36 to 69 | 39 to 70 | 44 to 73 | 43 to 85 | 62 to 113 |
| 5 | 41 to 79 | 45 to 80 | 50 to 83 | 49 to 97 | 70 to 129 |
| 6 | 48 to 90 | 51 to 91 | 58 to 95 | 56 to 111 | 80 to 148 |
| 7 | 53 to 101 | 57 to 102 | 65 to 107 | 63 to 124 | 90 to 165 |
| 8 | 60 to 113 | 64 to 115 | 73 to 120 | 71 to 140 | 101 to 185 |
| 9 | 65 to 124 | 71 to 126 | 80 to 131 | 78 to 153 | 111 to 203 |
| 10 | 72 to 137 | 78 to 138 | 88 to 145 | 85 to 169 | 122 to 224 |
<!-- end -->

### Penetration at 100 m, mm
At 500 m expect 0.93 of this from 75 mm up, 0.85 at 37 mm. For an spg this is its HEAT
shell, which loses nothing.

<!-- table: range-pen -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 20 to 27 | 22 to 29 | 22 to 30 | 25 to 32 | 19 to 26 |
| 2 | 30 to 41 | 33 to 44 | 34 to 46 | 38 to 49 | 28 to 40 |
| 3 | 44 to 59 | 48 to 63 | 50 to 66 | 55 to 72 | 41 to 58 |
| 4 | 64 to 86 | 70 to 92 | 72 to 96 | 80 to 104 | 60 to 84 |
| 5 | 80 to 108 | 87 to 115 | 90 to 120 | 100 to 130 | 75 to 105 |
| 6 | 96 to 130 | 104 to 138 | 108 to 144 | 120 to 156 | 90 to 126 |
| 7 | 116 to 157 | 126 to 167 | 130 to 174 | 145 to 188 | 109 to 152 |
| 8 | 140 to 189 | 152 to 201 | 158 to 210 | 175 to 228 | 131 to 184 |
| 9 | 164 to 221 | 178 to 236 | 184 to 246 | 205 to 266 | 154 to 215 |
| 10 | 192 to 259 | 209 to 276 | 216 to 288 | 240 to 312 | 180 to 252 |
<!-- end -->

### Damage per shot
<!-- table: range-alpha -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 9 to 19 | 10 to 20 | 13 to 22 | 13 to 28 | 24 to 48 |
| 2 | 27 to 56 | 31 to 61 | 38 to 68 | 38 to 83 | 72 to 144 |
| 3 | 37 to 78 | 43 to 84 | 53 to 93 | 53 to 115 | 99 to 198 |
| 4 | 54 to 112 | 63 to 122 | 76 to 135 | 76 to 166 | 144 to 288 |
| 5 | 69 to 144 | 80 to 155 | 98 to 172 | 98 to 213 | 184 to 368 |
| 6 | 90 to 188 | 105 to 202 | 128 to 225 | 128 to 278 | 240 to 480 |
| 7 | 111 to 231 | 130 to 250 | 157 to 278 | 157 to 342 | 296 to 592 |
| 8 | 138 to 288 | 161 to 310 | 196 to 345 | 196 to 426 | 368 to 736 |
| 9 | 165 to 344 | 192 to 371 | 234 to 412 | 234 to 509 | 440 to 880 |
| 10 | 198 to 412 | 231 to 446 | 280 to 495 | 280 to 610 | 528 to 1056 |
<!-- end -->

### Damage per minute
<!-- table: range-dpm -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 315 to 572 | 360 to 622 | 315 to 572 | 292 to 696 | 270 to 572 |
| 2 | 392 to 712 | 448 to 774 | 392 to 712 | 364 to 866 | 336 to 712 |
| 3 | 518 to 941 | 592 to 1022 | 518 to 941 | 481 to 1145 | 444 to 941 |
| 4 | 651 to 1182 | 744 to 1285 | 651 to 1182 | 604 to 1439 | 558 to 1182 |
| 5 | 826 to 1500 | 944 to 1630 | 826 to 1500 | 767 to 1826 | 708 to 1500 |
| 6 | 1008 to 1830 | 1152 to 1989 | 1008 to 1830 | 936 to 2228 | 864 to 1830 |
| 7 | 1218 to 2211 | 1392 to 2404 | 1218 to 2211 | 1131 to 2692 | 1044 to 2211 |
| 8 | 1435 to 2605 | 1640 to 2832 | 1435 to 2605 | 1332 to 3172 | 1230 to 2605 |
| 9 | 1694 to 3076 | 1936 to 3343 | 1694 to 3076 | 1573 to 3744 | 1452 to 3076 |
| 10 | 1974 to 3584 | 2256 to 3896 | 1974 to 3584 | 1833 to 4363 | 1692 to 3584 |
<!-- end -->

### Reload, s
For single shots at the usual damage per minute.

<!-- table: reload -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 1 to 3 | 1 to 3 | 2 to 3 | 2 to 4 | 4 to 8 |
| 2 | 3 to 7 | 3 to 7 | 4 to 8 | 4 to 8 | 10 to 19 |
| 3 | 3 to 7 | 4 to 7 | 5 to 8 | 4 to 9 | 10 to 20 |
| 4 | 4 to 8 | 4 to 8 | 5 to 9 | 5 to 10 | 12 to 23 |
| 5 | 4 to 8 | 4 to 8 | 5 to 9 | 5 to 10 | 12 to 23 |
| 6 | 4 to 9 | 4 to 8 | 6 to 10 | 5 to 11 | 12 to 25 |
| 7 | 4 to 9 | 4 to 9 | 6 to 10 | 5 to 11 | 13 to 26 |
| 8 | 4 to 9 | 5 to 9 | 6 to 11 | 5 to 12 | 13 to 27 |
| 9 | 5 to 9 | 5 to 9 | 6 to 11 | 6 to 12 | 14 to 27 |
| 10 | 5 to 10 | 5 to 9 | 6 to 11 | 6 to 12 | 14 to 28 |
<!-- end -->

### Aim time, s
<!-- table: range-aim_time -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 1.4 to 2.0 | 1.5 to 2.2 | 1.8 to 2.5 | 1.4 to 2.2 | 2.7 to 4.0 |
| 2 | 1.4 to 2.1 | 1.6 to 2.3 | 1.9 to 2.7 | 1.5 to 2.3 | 2.8 to 4.2 |
| 3 | 1.5 to 2.2 | 1.7 to 2.4 | 2.0 to 2.8 | 1.6 to 2.4 | 3.0 to 4.4 |
| 4 | 1.6 to 2.3 | 1.8 to 2.5 | 2.1 to 2.9 | 1.7 to 2.5 | 3.2 to 4.6 |
| 5 | 1.6 to 2.3 | 1.8 to 2.5 | 2.1 to 2.9 | 1.7 to 2.5 | 3.2 to 4.6 |
| 6 | 1.7 to 2.4 | 1.9 to 2.6 | 2.2 to 3.1 | 1.8 to 2.6 | 3.3 to 4.8 |
| 7 | 1.7 to 2.4 | 1.9 to 2.6 | 2.2 to 3.1 | 1.8 to 2.6 | 3.3 to 4.8 |
| 8 | 1.7 to 2.5 | 2.0 to 2.8 | 2.3 to 3.2 | 1.8 to 2.8 | 3.4 to 5.1 |
| 9 | 1.7 to 2.5 | 2.0 to 2.8 | 2.3 to 3.2 | 1.8 to 2.8 | 3.4 to 5.1 |
| 10 | 1.7 to 2.5 | 2.0 to 2.8 | 2.3 to 3.2 | 1.8 to 2.8 | 3.4 to 5.1 |
<!-- end -->

### Dispersion, m of radius at 100 m
<!-- table: range-dispersion -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 0.44 to 0.55 | 0.41 to 0.53 | 0.46 to 0.55 | 0.36 to 0.46 | 0.58 to 0.78 |
| 2 | 0.43 to 0.54 | 0.41 to 0.52 | 0.45 to 0.54 | 0.35 to 0.45 | 0.56 to 0.77 |
| 3 | 0.42 to 0.53 | 0.40 to 0.51 | 0.44 to 0.53 | 0.34 to 0.44 | 0.55 to 0.75 |
| 4 | 0.41 to 0.52 | 0.39 to 0.49 | 0.43 to 0.52 | 0.34 to 0.43 | 0.54 to 0.73 |
| 5 | 0.39 to 0.49 | 0.37 to 0.47 | 0.41 to 0.49 | 0.32 to 0.41 | 0.51 to 0.70 |
| 6 | 0.38 to 0.48 | 0.36 to 0.46 | 0.40 to 0.48 | 0.31 to 0.40 | 0.50 to 0.68 |
| 7 | 0.36 to 0.46 | 0.34 to 0.44 | 0.38 to 0.46 | 0.30 to 0.38 | 0.47 to 0.65 |
| 8 | 0.35 to 0.44 | 0.33 to 0.43 | 0.37 to 0.44 | 0.29 to 0.37 | 0.46 to 0.63 |
| 9 | 0.34 to 0.43 | 0.32 to 0.41 | 0.36 to 0.43 | 0.28 to 0.36 | 0.45 to 0.61 |
| 10 | 0.33 to 0.42 | 0.32 to 0.40 | 0.35 to 0.42 | 0.27 to 0.35 | 0.44 to 0.59 |
<!-- end -->

### Shell speed, m/s
Not tied to the tier. The muzzle speed formula decides.

| Gun | AP | HE |
|---|---:|---:|
| Howitzer or short gun, barrel under 30 calibres | 350 to 700 | 300 to 650 |
| Tank gun, 30 to 50 calibres | 700 to 900 | 650 to 800 |
| Long gun or autocannon | 850 to 1200 | 750 to 1050 |

### Power, kW per t
<!-- table: range-kw_per_t -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 8.5 to 14.4 | 6.8 to 11.7 | 4.5 to 8.5 | 5.9 to 11.7 | 5.4 to 10.3 |
| 2 | 9.5 to 16.0 | 7.5 to 13.0 | 5.0 to 9.5 | 6.5 to 13.0 | 6.0 to 11.5 |
| 3 | 10.4 to 17.6 | 8.2 to 14.3 | 5.5 to 10.4 | 7.2 to 14.3 | 6.6 to 12.6 |
| 4 | 11.4 to 19.2 | 9.0 to 15.6 | 6.0 to 11.4 | 7.8 to 15.6 | 7.2 to 13.8 |
| 5 | 13.8 to 23.2 | 10.9 to 18.9 | 7.2 to 13.8 | 9.4 to 18.9 | 8.7 to 16.7 |
| 6 | 15.2 to 25.6 | 12.0 to 20.8 | 8.0 to 15.2 | 10.4 to 20.8 | 9.6 to 18.4 |
| 7 | 16.6 to 28.0 | 13.1 to 22.8 | 8.8 to 16.6 | 11.4 to 22.8 | 10.5 to 20.1 |
| 8 | 17.6 to 29.6 | 13.9 to 24.1 | 9.2 to 17.6 | 12.0 to 24.1 | 11.1 to 21.3 |
| 9 | 18.5 to 31.2 | 14.6 to 25.4 | 9.8 to 18.5 | 12.7 to 25.4 | 11.7 to 22.4 |
| 10 | 18.5 to 31.2 | 14.6 to 25.4 | 9.8 to 18.5 | 12.7 to 25.4 | 11.7 to 22.4 |
<!-- end -->

### Top speed, km/h
Reverse is a fixed share of it, by class (section 3).

<!-- table: range-speed -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 42 to 56 | 32 to 46 | 22 to 34 | 26 to 44 | 24 to 40 |
| 2 | 43 to 57 | 33 to 47 | 23 to 35 | 27 to 45 | 25 to 41 |
| 3 | 44 to 59 | 34 to 48 | 23 to 36 | 27 to 46 | 25 to 42 |
| 4 | 46 to 62 | 35 to 51 | 24 to 37 | 29 to 48 | 26 to 44 |
| 5 | 47 to 63 | 36 to 52 | 25 to 38 | 29 to 50 | 27 to 45 |
| 6 | 48 to 64 | 37 to 53 | 25 to 39 | 30 to 51 | 28 to 46 |
| 7 | 50 to 67 | 38 to 55 | 26 to 41 | 31 to 53 | 29 to 48 |
| 8 | 51 to 69 | 39 to 56 | 27 to 42 | 32 to 54 | 29 to 49 |
| 9 | 52 to 70 | 40 to 57 | 28 to 42 | 32 to 55 | 30 to 50 |
| 10 | 52 to 70 | 40 to 57 | 28 to 42 | 32 to 55 | 30 to 50 |
<!-- end -->

### Hull turning, ° per second
<!-- table: range-hull_turn -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 42 to 54 | 34 to 46 | 22 to 34 | 26 to 40 | 22 to 34 |
| 2 | 42 to 54 | 34 to 46 | 22 to 34 | 26 to 40 | 22 to 34 |
| 3 | 42 to 54 | 34 to 46 | 22 to 34 | 26 to 40 | 22 to 34 |
| 4 | 42 to 54 | 34 to 46 | 22 to 34 | 26 to 40 | 22 to 34 |
| 5 | 42 to 54 | 34 to 46 | 22 to 34 | 26 to 40 | 22 to 34 |
| 6 | 43 to 55 | 35 to 47 | 23 to 35 | 27 to 41 | 23 to 35 |
| 7 | 44 to 57 | 36 to 48 | 23 to 36 | 27 to 42 | 23 to 36 |
| 8 | 45 to 58 | 37 to 49 | 24 to 37 | 28 to 43 | 24 to 37 |
| 9 | 46 to 59 | 37 to 51 | 24 to 37 | 29 to 44 | 24 to 37 |
| 10 | 47 to 61 | 38 to 52 | 25 to 38 | 29 to 45 | 25 to 38 |
<!-- end -->

### Turret turning, ° per second
<!-- table: range-turret_turn -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 36 to 50 | 29 to 43 | 18 to 32 | 13 to 27 | 9 to 20 |
| 2 | 36 to 50 | 29 to 43 | 18 to 32 | 13 to 27 | 9 to 20 |
| 3 | 36 to 50 | 29 to 43 | 18 to 32 | 13 to 27 | 9 to 20 |
| 4 | 36 to 50 | 29 to 43 | 18 to 32 | 13 to 27 | 9 to 20 |
| 5 | 37 to 52 | 30 to 44 | 18 to 33 | 13 to 28 | 9 to 20 |
| 6 | 38 to 53 | 30 to 46 | 19 to 34 | 13 to 28 | 10 to 21 |
| 7 | 39 to 55 | 31 to 47 | 20 to 35 | 14 to 29 | 10 to 21 |
| 8 | 40 to 56 | 32 to 48 | 20 to 36 | 14 to 30 | 10 to 22 |
| 9 | 41 to 57 | 33 to 49 | 20 to 37 | 14 to 31 | 10 to 23 |
| 10 | 42 to 59 | 34 to 50 | 21 to 38 | 15 to 32 | 10 to 23 |
<!-- end -->

A gun without a turret swings, and every gun rises, at 0.8 of the usual turret speed.

### View range, m
<!-- table: range-view -->
| Tier | light | medium | heavy | td | spg |
|---|---:|---:|---:|---:|---:|
| 1 | 300 to 330 | 288 to 312 | 276 to 300 | 270 to 300 | 252 to 276 |
| 2 | 310 to 341 | 298 to 322 | 285 to 310 | 279 to 310 | 260 to 285 |
| 3 | 320 to 352 | 307 to 333 | 294 to 320 | 288 to 320 | 269 to 294 |
| 4 | 330 to 363 | 317 to 343 | 304 to 330 | 297 to 330 | 277 to 304 |
| 5 | 340 to 374 | 326 to 354 | 313 to 340 | 306 to 340 | 286 to 313 |
| 6 | 350 to 385 | 336 to 364 | 322 to 350 | 315 to 350 | 294 to 322 |
| 7 | 360 to 396 | 346 to 374 | 331 to 360 | 324 to 360 | 302 to 331 |
| 8 | 370 to 407 | 355 to 385 | 340 to 370 | 333 to 370 | 311 to 340 |
| 9 | 380 to 418 | 365 to 395 | 350 to 380 | 342 to 380 | 319 to 350 |
| 10 | 390 to 429 | 374 to 406 | 359 to 390 | 351 to 390 | 328 to 359 |
<!-- end -->

### Module health
For a medium tank. Others by the factor in section 3. A usual shell does 0.65 of the
tier's damage to a module, so most last two hits.

<!-- table: modules -->
| Tier | engine | ammo | fuel | turret-ring | gun | optics | each track |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 18 | 16 | 14 | 16 | 15 | 8 | 14 |
| 2 | 54 | 50 | 40 | 50 | 45 | 22 | 40 |
| 3 | 74 | 68 | 56 | 68 | 62 | 31 | 56 |
| 4 | 108 | 99 | 81 | 99 | 90 | 45 | 81 |
| 5 | 138 | 127 | 104 | 127 | 115 | 58 | 104 |
| 6 | 180 | 165 | 135 | 165 | 150 | 75 | 135 |
| 7 | 222 | 204 | 166 | 204 | 185 | 92 | 166 |
| 8 | 276 | 253 | 207 | 253 | 230 | 115 | 207 |
| 9 | 330 | 302 | 248 | 302 | 275 | 138 | 248 |
| 10 | 396 | 363 | 297 | 363 | 330 | 165 | 297 |
<!-- end -->

## 10. The roster and its duels

<!-- table: roster -->
| Tank | Tier | Class | Mass t | Health | Plates mm | Front open | Pen | Damage | Reload s | DPM | Speed | kW/t | Budget |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AH-IV-R1 | 1 | light | 4.2 | 160 | 15/10/5 | 55% | ap 28/10 | 30x2 | 8.6 | 419 | 55/22 | 14 | +20 |
| LT vz. 25 | 1 | light | 5.9 | 160 | 12/8/8 | 54% | ap 27/23 | 19 | 2.9 | 393 | 49/20 | 11 | +20 |
| Praga MT vz. 27 | 1 | light | 6.2 | 140 | 12/9/8 | 42% | ap 27/23 | 19 | 3.3 | 345 | 53/21 | 13 | +16 |
| Renault FT | 1 | light | 4.4 | 190 | 10/5/5 | 78% | ap 27/23 | 19 | 2.3 | 496 | 51/21 | 12 | +22 |
| Tančík vz. 33 | 1 | td | 3.5 | 150 | 12/8/8 | 61% | ap 28/10 | 30x2 | 14.9 | 483 | 41/13 | 12 | +11 |
| TKS | 1 | td | 4.1 | 150 | 10/8/8 | 69% | ap 32/24 | 5x10 | 5.8 | 517 | 41/13 | 12 | +20 |
| 4TP | 2 | light | 5.4 | 350 | 10/6.7/6.7 | 97% | ap 39/29 | 5x10 | 3.3 | 909 | 57/23 | 16 | +56 |
| 35M István | 2 | light | 10.3 | 240 | 26/18/20 | 46% | ap 41/35 | 42 | 5.4 | 467 | 52/21 | 13 | +18 |
| KhTZ-16 | 2 | td | 7.8 | 240 | 15/15/15 | 83% | ap 49/44 | 4x50 | 9.8 | 1224 | 24/7 | 13 | +54 |
| Kosmaj | 2 | light | 5.6 | 270 | 22/14/12 | 74% | ap 41/35 | 42 | 4.3 | 586 | 57/23 | 16 | +19 |
| Lt vz. 24 | 2 | medium | 6.7 | 330 | 15/12/10 | 88% | ap 44/37 | 45 | 3.9 | 692 | 41/16 | 10 | +21 |
| LT vz. 35 | 2 | light | 7.3 | 290 | 25/16/16 | 76% | ap 41/35 | 42 | 4.2 | 600 | 52/21 | 13 | +20 |
| LTL | 2 | light | 5.2 | 280 | 20/10/5 | 86% | ap 41/32 | 3x30 | 8.7 | 621 | 54/21 | 14 | +17 |
| Praga MT vz. 30 | 2 | light | 7.2 | 270 | 24/15/12 | 58% | ap 41/35 | 42 | 4.5 | 560 | 51/20 | 13 | +30 |
| Skoda MU-6 III | 2 | light | 3.8 | 300 | 5/5/5 | 99% | ap 41/36 | 50 | 4.6 | 652 | 50/20 | 12 | +6 |
| Škoda Š-I-D | 2 | td | 7.1 | 260 | 20/10/8.3 | 82% | ap 49/42 | 49 | 4.6 | 639 | 42/14 | 13 | +11 |
| T-12 | 2 | medium | 11.0 | 340 | 22/16/11 | 80% | ap 44/39 | 56 | 5.2 | 646 | 45/17 | 12 | +33 |
| TNH | 2 | light | 5.5 | 280 | 20/10/5 | 80% | ap 41/35 | 42 | 4.0 | 630 | 53/21 | 13 | +16 |
| Vickers Mk. E | 2 | medium | 6.5 | 330 | 13/12/13 | 91% | ap 41/37 | 59 | 5.1 | 694 | 41/16 | 10 | +20 |
| Gazi | 2 | heavy | 12.9 | 260 | 45/45/35 | 20% | ap 46/41 | 66 | 10.1 | 392 | 30/11 | 7 | +83 |
| LT-10 | 2 | medium | 9.8 | 230 | 40/40/35 | 3% | ap 44/39 | 59 | 7.9 | 448 | 41/16 | 10 | +185 |
| Lt vz. 28 | 2 | heavy | 12.3 | 260 | 40/35/25 | 12% | ap 46/40 | 62 | 9.5 | 392 | 32/12 | 8 | +89 |
| Poštolka | 2 | light | 6.3 | 300 | 12/10/8 | 100% | ap 41/36 | 55 | 5.0 | 660 | 57/23 | 16 | +17 |
| ShH vz. 34 | 2 | spg | 4.9 | 260 | 12/10/10 | 98% | he 30/30 | 169 | 16.9 | 600 | 38/11 | 12 | -30 |
| 7TP | 3 | light | 6.8 | 400 | 17/15/10 | 85% | ap 55/47 | 48 | 3.3 | 873 | 58/23 | 17 | +19 |
| 37M Hunyadi | 3 | light | 12.0 | 360 | 36/24/20 | 56% | ap 59/53 | 62 | 5.4 | 689 | 52/21 | 14 | +17 |
| GMC M67 | 3 | td | 6.5 | 310 | 30/12/12 | 98% | ap 72/66 | 115 | 8.7 | 793 | 39/12 | 12 | -25 |
| LT vz. 38 | 3 | light | 8.2 | 400 | 25/15/10 | 76% | ap 58/49 | 48 | 3.4 | 847 | 59/24 | 18 | +28 |
| M5 Stuart | 3 | light | 7.7 | 360 | 32/28/25 | 68% | ap 54/46 | 48 | 4 | 720 | 64/24 | 23 | +20 |
| Praga TT vz. 32-II | 3 | heavy | 15.2 | 470 | 38/28/22 | 68% | ap 65/60 | 93 | 7.7 | 725 | 35/13 | 10 | +21 |
| Pz. 39 mod 1941 | 3 | light | 6.8 | 370 | 32/15/10 | 70% | ap 58/52 | 62 | 4.7 | 791 | 52/21 | 13 | +15 |
| PzKpfw 38(t) Ausf. G | 3 | light | 8.3 | 370 | 25/15/10 | 53% | ap 58/50 | 48 | 3.9 | 738 | 51/21 | 13 | +34 |
| ShPTK vz. 34 | 3 | td | 7.7 | 350 | 32/25/20 | 69% | ap 66/58 | 73 | 5.0 | 876 | 38/12 | 11 | +11 |
| Škoda MT vz. 36 | 3 | medium | 9.3 | 360 | 40/35/20 | 57% | ap 62/55 | 67 | 5.6 | 718 | 43/16 | 11 | +21 |
| Škoda Š-III | 3 | medium | 12.7 | 430 | 30/25/15 | 79% | ap 63/56 | 67 | 5.0 | 804 | 46/18 | 13 | +21 |
| ShH vz. 38 | 3 | spg | 7.5 | 540 | 15/12/12 | 97% | he 30/30 | 306 | 15.5 | 1185 | 39/12 | 12 | +39 |
| Char G1 | 3 | heavy | 20.4 | 380 | 55/45/45 | 12% | ap 58/54 | 93 | 12.6 | 443 | 26/11 | 9 | +98 |
| BM-38 (p) | 4 | heavy | 16.0 | 690 | 42/32/25 | 78% | ap 80/73 | 120 | 6.8 | 1059 | 32/11 | 8 | +20 |
| Kätzchen 38t 3.7cm | 4 | light | 11.2 | 500 | 50/30/20 | 53% | apcr 97/70 | 5x27 | 5.8 | 1397 | 62/25 | 19 | +83 |
| Kätzchen 76 | 4 | td | 15.3 | 410 | 65/30/20 | 21% | ap 104/97 | 146 | 15.4 | 569 | 42/14 | 14 | +22 |
| PM-1 | 4 | medium | 9.5 | 700 | 50/20/20 | 58% | flame 40/40 | 40x7 | 5.8 | 2897 | 45/17 | 13 | +90 |
| Praga V-8-H | 4 | medium | 13.0 | 560 | 32/25/20 | 67% | ap 82/73 | 68 | 3.5 | 1166 | 48/19 | 15 | +37 |
| PTBK | 4 | td | 6.5 | 470 | 12/5/5 | 99% | heat 103/103 | 159 | 7.9 | 1208 | 45/14 | 16 | +6 |
| Tatra T-III | 4 | heavy | 15.2 | 710 | 35/10/25 | 88% | ap 87/77 | 82 | 4.5 | 1093 | 34/12 | 10 | +20 |
| Tatra TT vz. 35 | 4 | heavy | 18.6 | 600 | 50/35/30 | 81% | ap 82/75 | 120 | 8.0 | 900 | 35/12 | 10 | +20 |
| BT-42 | 4 | spg | 14.8 | 710 | 16/15/10 | 100% | he 34/34 | 400 | 16.0 | 1500 | 42/13 | 17 | +20 |
| Pz. IV D | 4 | medium | 15.7 | 540 | 40/8.3/30 | 85% | ap 92/85 | 122 | 7.5 | 976 | 50/19 | 16 | +8 |
| ShPTK vz. 38 | 4 | td | 11.0 | 410 | 40/25/22 | 63% | ap 99/92 | 144 | 9.1 | 949 | 42/13 | 13 | +0 |
| Bergepanzer 38(t) | 5 | spg | 11.6 | 730 | 60/20/20 | 64% | he 45/45 | 400 | 16.5 | 1455 | 35/11 | 12 | -18 |
| 105 mm ShH 14,3 540-LP | 5 | spg | 18.2 | 750 | 60/25/25 | 79% | he 32/32 | 365 | 12.8 | 1711 | 42/13 | 17 | +31 |
| Avala | 5 | medium | 20.2 | 670 | 52/34/28 | 63% | ap 105/97 | 145 | 7.6 | 1145 | 51/19 | 19 | +20 |
| Krahujec | 5 | light | 12.2 | 670 | 48/25/20 | 68% | ap 92/84 | 100 | 4.6 | 1304 | 63/25 | 23 | +27 |
| PTBK 2x | 5 | td | 7.1 | 590 | 12/5/5 | 100% | heat 160/160 | 176 | 14.3 | 1477 | 46/15 | 19 | +24 |
| St vz. 41 | 5 | medium | 16.7 | 640 | 60/40/35 | 54% | ap 107/99 | 145 | 7.5 | 1160 | 46/18 | 15 | +19 |
| T-9 | 5 | medium | 13.9 | 710 | 60/10/10 | 76% | ap 104/96 | 145 | 6.6 | 1318 | 48/18 | 16 | +19 |
| TNH 57 900 | 5 | light | 10.8 | 650 | 50/20/20 | 87% | ap 102/92 | 3x100 | 14.9 | 1208 | 62/25 | 22 | +13 |
| 25TP KSUS | 5 | medium | 23.2 | 730 | 50/10/35 | 76% | ap 110/102 | 145 | 7.0 | 1243 | 42/16 | 13 | +7 |
| Jagdpanzer 38(t) | 5 | td | 9.8 | 540 | 60/20/20 | 58% | ap 124/115 | 159 | 7.4 | 1289 | 39/13 | 13 | -1 |
| Škoda T-24 | 5 | medium | 25.3 | 770 | 50/35/35 | 75% | ap 105/97 | 145 | 6.8 | 1279 | 49/18 | 17 | +28 |
| SMK | 5 | heavy | 44.4 | 680 | 75/60/55 | 56% | ap 105/97 | 156 | 10.9 | 859 | 35/13 | 12 | +9 |
| TT vz. 41-2 | 5 | heavy | 25.7 | 700 | 60/50/15 | 42% | ap 116/108 | 154 | 11.0 | 840 | 36/13 | 12 | +34 |
| Skoda T-17 | 6 | light | 19.2 | 580 | 50/25/25 | 79% | ap 120/111 | 6x173 | 35.3 | 1764 | 64/26 | 26 | +13 |
| Kätzchen T40 | 6 | light | 14.1 | 860 | 50/30/20 | 73% | ap 108/100 | 151 | 5.6 | 1618 | 56/22 | 19 | +17 |
| M5 Stuart 90 | 6 | light | 9.4 | 770 | 28/25/25 | 85% | heat 210/210 | 200 | 7.6 | 1579 | 61/25 | 23 | +18 |
| Pz Hb 155 | 6 | spg | 16.9 | 870 | 50/25/8 | 79% | he 46/46 | 2x512 | 26.0 | 2363 | 35/11 | 13 | -16 |
| Pz. IV H | 6 | medium | 18.2 | 970 | 80/8.3/30 | 85% | ap 121/113 | 162 | 5.7 | 1705 | 49/19 | 18 | +19 |
| ShPTK vz. 40 | 6 | td | 15.8 | 700 | 80/25/20 | 56% | ap 143/133 | 201 | 8.0 | 1508 | 42/14 | 17 | +5 |
| Škoda Š-IV-A | 6 | medium | 20.1 | 970 | 60/50/40 | 74% | ap 128/119 | 162 | 5.8 | 1676 | 46/18 | 16 | +29 |
| Skoda T-25 | 6 | medium | 20.2 | 890 | 60/40/20 | 70% | ap 130/120 | 162 | 6.3 | 1543 | 51/20 | 20 | +20 |
| T-11 | 6 | medium | 20.7 | 900 | 80/50/40 | 69% | ap 123/114 | 162 | 6.2 | 1568 | 46/17 | 16 | +20 |
| Kätzchen 38t | 6 | td | 11.2 | 810 | 50/30/20 | 78% | ap 138/128 | 177 | 5.7 | 1863 | 62/22 | 21 | +29 |
| Pz 47 | 6 | light | 14.4 | 860 | 50/25/15 | 74% | ap 118/109 | 151 | 5.6 | 1618 | 56/23 | 19 | +18 |
| X1A2 | 7 | light | 11.9 | 1150 | 20/20/20 | 100% | ap 130/122 | 203 | 5.5 | 2215 | 62/25 | 24 | +8 |
| 44M Tas | 7 | heavy | 39.3 | 1240 | 120/50/50 | 52% | ap 155/144 | 200 | 7.6 | 1579 | 36/13 | 13 | +19 |
| 50 mm ShPLK 2,12 1020-LP | 7 | td | 17.6 | 950 | 50/25/20 | 95% | apcr 176/157 | 3x66 | 4.6 | 2583 | 53/17 | 23 | +21 |
| 76,2 mm ShH 6,3 900-LP | 7 | td | 17.5 | 1090 | 60/25/25 | 97% | ap 162/150 | 195 | 4.8 | 2438 | 49/16 | 23 | +16 |
| Barbaros | 7 | heavy | 38.5 | 990 | 180/100/40 | 30% | ap 155/148 | 278 | 13.7 | 1218 | 32/12 | 11 | +36 |
| Durmitor | 7 | medium | 28.5 | 1080 | 80/45/35 | 66% | ap 148/139 | 216 | 7.5 | 1728 | 55/21 | 23 | +20 |
| Holub 2x75 | 7 | medium | 29.3 | 1140 | 65/40/30 | 64% | ap 90/65 | 3x100 | 11.5 | 3130 | 49/19 | 18 | +43 |
| Jestřáb | 7 | medium | 22.3 | 1060 | 80/45/32 | 55% | ap 134/125 | 176 | 5.9 | 1790 | 55/21 | 23 | +21 |
| Skoda T-40 | 7 | medium | 32.4 | 1270 | 65/40/30 | 83% | ap 154/145 | 211 | 6.5 | 1948 | 55/21 | 24 | +28 |
| Triglav | 7 | medium | 32.4 | 1110 | 79/40/40 | 60% | ap 147/137 | 211 | 7.3 | 1734 | 51/19 | 20 | +19 |
| Akıncı | 7 | light | 16.7 | 1140 | 25/15/25 | 98% | ap 144/136 | 229 | 6.7 | 2051 | 69/27 | 28 | +19 |
| Semovente 105/40 | 8 | td | 27.8 | 930 | 110/60/40 | 72% | ap 163/155 | 282 | 9.5 | 1781 | 46/15 | 20 | -53 |
| 152 mm ShKH 435 675 - TVP | 8 | spg | 30.8 | 1510 | 20/20/20 | 100% | he 46/46 | 735 | 10.5 | 4200 | 46/14 | 21 | +2 |
| BVP-64 | 8 | light | 20.3 | 1330 | 60/35/25 | 60% | ap 140/121 | 3x138 | 11.3 | 2198 | 56/22 | 19 | +12 |
| Cihla | 8 | heavy | 51.2 | 1440 | 92/60/50 | 49% | ap 196/187 | 345 | 11.8 | 1754 | 37/13 | 14 | +20 |
| Cotswold | 8 | medium | 36.9 | 1350 | 125/45/40 | 53% | ap 169/158 | 218 | 6.4 | 2044 | 50/19 | 19 | +19 |
| Praga TJ-88 | 8 | td | 27.7 | 1080 | 60/60/25 | 80% | ap 206/193 | 251 | 5.6 | 2689 | 60/15 | 34 | +26 |
| Sipahi | 8 | medium | 32.4 | 1160 | 100/40/35 | 60% | ap 169/160 | 2x332 | 23.0 | 1732 | 50/19 | 19 | -7 |
| Skoda T 27 | 8 | medium | 28.3 | 1310 | 120/45/30 | 69% | ap 173/162 | 4x230 | 25.5 | 2165 | 54/20 | 22 | +23 |
| T-52 | 8 | medium | 35.6 | 1260 | 135/75/45 | 46% | ap 180/170 | 266 | 8.3 | 1923 | 52/20 | 21 | +29 |
| TR-60 | 8 | heavy | 60.6 | 1230 | 300/85/10 | 32% | ap 191/182 | 345 | 14.3 | 1448 | 41/15 | 18 | +20 |
| BVP-78 | 8 | light | 12.0 | 1720 | 17/13/8.3 | 100% | ap 164/136 | 5x21 | 2.0 | 3150 | 70/28 | 31 | +38 |
| TR-38 | 8 | medium | 38.5 | 1500 | 90/54/4.5 | 64% | ap 168/158 | 269 | 8.0 | 2018 | 39/15 | 24 | +19 |
| TVP vz. 44 FUTURA | 8 | heavy | 39.9 | 1240 | 130/100/25 | 30% | ap 184/174 | 297 | 11.2 | 1591 | 39/15 | 14 | +13 |
| vz. 44 FUTURA | 8 | spg | 42.4 | 1010 | 165/60/25 | 46% | heat 175/175 | 588 | 10.8 | 3267 | 30/10 | 10 | +31 |
| Yavuz | 8 | heavy | 63.4 | 1330 | 169/90/45 | 28% | ap 177/168 | 297 | 11.5 | 1550 | 39/14 | 15 | +20 |
| 100 mm ShPTK 16 900-TVP | 9 | td | 36.2 | 1260 | 65/45/20 | 77% | ap 197/186 | 291 | 8.2 | 2129 | 50/16 | 24 | -51 |
| LT-62B Vydra | 9 | light | 12.9 | 1840 | 17/9/8.3 | 100% | ap 172/163 | 268 | 4.8 | 3350 | 70/28 | 30 | +21 |
| Hetman | 9 | heavy | 56.4 | 1480 | 170/105/65 | 23% | ap 235/225 | 379 | 13.4 | 1697 | 38/14 | 15 | +26 |
| Mızrak | 9 | td | 29.8 | 1020 | 210/80/30 | 25% | ap 222/214 | 496 | 15.6 | 1908 | 45/14 | 19 | +0 |
| Orel | 9 | medium | 33.5 | 1620 | 121/60/42 | 59% | ap 188/178 | 286 | 6.8 | 2524 | 57/22 | 25 | +20 |
| Praga SH-250 | 9 | spg | 22.3 | 600 | 15/15/20 | 91% | he 75/75 | 1500 | 22.0 | 4091 | 39/12 | 16 | -131 |
| Skoda T-28 | 9 | medium | 30.2 | 1740 | 100/30/20 | 82% | ap 198/186 | 3x253 | 17.3 | 2632 | 55/21 | 24 | +15 |
| TNH Ta | 9 | medium | 38.3 | 1660 | 100/45/45 | 73% | ap 200/189 | 4x286 | 28.8 | 2383 | 56/21 | 25 | +15 |
| TR-23 | 9 | light | 22.9 | 1620 | 50/40/5 | 63% | ap 191/177 | 193 | 8.4 | 2757 | 65/26 | 27 | +38 |
| Vercors | 9 | medium | 37.6 | 1600 | 100/50/40 | 70% | ap 195/184 | 3x286 | 22.3 | 2309 | 52/20 | 21 | +5 |
| vz. 77 DANA | 9 | spg | 34.4 | 1420 | 25/25/25 | 100% | he 46/46 | 3x430 | 20.7 | 3739 | 72/25 | 25 | +9 |
| Fatih | 9 | heavy | 51.3 | 1480 | 250/85/47 | 19% | ap 219/209 | 372 | 13.2 | 1691 | 39/14 | 16 | +30 |
| T105E1 | 9 | heavy | 60.0 | 2000 | 80/5/10 | 28% | ap 224/212 | 320 | 13.4 | 1433 | 37/13 | 15 | +20 |
| TVP 115 | 10 | heavy | 51.1 | 1790 | 250/125/45 | 20% | ap 250/238 | 381 | 11.6 | 1971 | 39/14 | 16 | +35 |
| Hançer | 10 | light | 19.2 | 2010 | 50/30/15 | 95% | ap 206/194 | 5x288 | 25.8 | 3349 | 69/28 | 30 | +12 |
| IS-130 | 10 | heavy | 60.3 | 1790 | 170/160/60 | 24% | ap 229/219 | 438 | 13.3 | 1976 | 37/13 | 14 | +37 |
| Kebne | 10 | medium | 39.8 | 2130 | 128/60/45 | 68% | ap 225/213 | 325 | 6.1 | 3197 | 51/19 | 20 | +21 |
| Praga TJ-100 | 10 | medium | 41.0 | 1720 | 65/50/30 | 67% | ap 242/228 | 3x307 | 22.7 | 2434 | 54/21 | 23 | +15 |
| Praga TJ-120 | 10 | heavy | 52.7 | 2290 | 100/60/60 | 59% | ap 256/244 | 400 | 8.7 | 2759 | 40/14 | 17 | +20 |
| ShKH vz. 64 | 10 | spg | 31.0 | 2230 | 35/35/25 | 100% | he 46/46 | 2x849 | 19.6 | 5198 | 42/13 | 19 | +23 |
| Skoda T-28 86 | 10 | medium | 37.2 | 1960 | 100/30/20 | 74% | ap 226/214 | 3x325 | 20.7 | 2826 | 53/20 | 22 | +6 |
| Skoda T 60 | 10 | heavy | 37.2 | 2050 | 65/45/25 | 31% | ap 234/221 | 344 | 6.9 | 2991 | 40/14 | 17 | +50 |
| Sturmkater 25 cm | 10 | spg | 56.9 | 1990 | 250/70/35 | 44% | he 75/75 | 1175 | 15.8 | 4462 | 40/12 | 17 | +10 |
| T-55A | 10 | medium | 41.4 | 1950 | 150/80/45 | 54% | ap 214/202 | 307 | 6.4 | 2878 | 48/18 | 18 | +10 |
| TNH Ta skarab | 10 | heavy | 53.1 | 2050 | 100/45/45 | 44% | ap 246/235 | 400 | 9.8 | 2449 | 41/15 | 17 | +19 |
| X103D | 10 | heavy | 73.3 | 1790 | 165/90/70 | 26% | ap 263/253 | 477 | 14.4 | 1988 | 42/15 | 18 | +20 |
<!-- end -->

"Plates" are front, side and rear as in section 6. "Budget" is the sum of section 5.

Facts of the blueprints that fall outside the guidelines, accepted for now:

<!-- table: outside -->
| Tank | What the blueprint does differently |
|---|---:|
| LT vz. 25 | mass 5.9 t, not 2.3 to 4.7 |
| Praga MT vz. 27 | mass 6.2 t, not 2.3 to 4.7; 42% of the front open, not 45% to 100% |
| TKS | budget +20, not +10 ± 10 |
| 4TP | budget +56, not +17 ± 10 |
| 35M István | mass 10.3 t, not 2.9 to 6.0; front 26 mm, not 6 to 23; side 18 mm, not 3 to 15; rear 20 mm, not 2 to 13 |
| KhTZ-16 | budget +54, not +10 ± 10 |
| Lt vz. 24 | 88% of the front open, not 35% to 85% |
| LT vz. 35 | mass 7.3 t, not 2.9 to 6.0; front 25 mm, not 6 to 23; side 16 mm, not 3 to 15; rear 16 mm, not 2 to 13 |
| Praga MT vz. 30 | mass 7.2 t, not 2.9 to 6.0; front 24 mm, not 6 to 23 |
| Skoda MU-6 III | front 5 mm, not 6 to 23; budget +6, not +17 ± 10 |
| T-12 | mass 11.0 t, not 5.2 to 9.8 |
| Vickers Mk. E | 91% of the front open, not 35% to 85% |
| Gazi | front 45 mm, not 17 to 42; side 45 mm, not 8 to 25; rear 35 mm, not 5 to 23; 20% of the front open, not 25% to 70%; no weak spot in front: 36% at the best, not 50%; budget +83, not +20 ± 10 |
| LT-10 | front 40 mm, not 10 to 30; side 40 mm, not 5 to 17; rear 35 mm, not 3 to 15; 3% of the front open, not 35% to 85%; no weak spot in front: 7% at the best, not 50%; budget +185, not +20 ± 10 |
| Lt vz. 28 | side 35 mm, not 8 to 25; rear 25 mm, not 5 to 23; 12% of the front open, not 25% to 70%; no weak spot in front: 27% at the best, not 50%; budget +89, not +20 ± 10 |
| Poštolka | mass 6.3 t, not 2.9 to 6.0; gun depression 7, not 8 |
| 37M Hunyadi | mass 12.0 t, not 4.0 to 8.1; front 36 mm, not 8 to 33; side 24 mm, not 4 to 22 |
| LT vz. 38 | mass 8.2 t, not 4.0 to 8.1 |
| M5 Stuart | side 28 mm, not 4 to 22; rear 25 mm, not 3 to 19 |
| PzKpfw 38(t) Ausf. G | mass 8.3 t, not 4.0 to 8.1 |
| Škoda MT vz. 36 | side 35 mm, not 7 to 25 |
| ShH vz. 38 | budget +39, not -30 ± 10 |
| Char G1 | mass 20.4 t, not 11.4 to 19.9; side 45 mm, not 11 to 36; rear 45 mm, not 7 to 33; 12% of the front open, not 25% to 70%; budget +98, not +20 ± 10 |
| BM-38 (p) | 78% of the front open, not 25% to 70% |
| Kätzchen 38t 3.7cm | mass 11.2 t, not 5.0 to 10.2; budget +83, not +43 ± 10 |
| Kätzchen 76 | 21% of the front open, not 25% to 100%; budget +22, not +10 ± 10 |
| PM-1 | budget +90, not +34 ± 10 |
| Praga V-8-H | budget +37, not +20 ± 10 |
| Tatra T-III | side 10 mm, not 16 to 52; 88% of the front open, not 25% to 70% |
| Tatra TT vz. 35 | 81% of the front open, not 25% to 70% |
| BT-42 | budget +20, not -30 ± 10 |
| Pz. IV D | side 8 mm, not 10 to 36 |
| Bergepanzer 38(t) | gun depression 2, not 3 |
| 105 mm ShH 14,3 540-LP | budget +31, not -30 ± 10 |
| Krahujec | gun depression 7, not 8 |
| PTBK 2x | budget +24, not +10 ± 10 |
| T-9 | side 10 mm, not 12 to 45 |
| 25TP KSUS | mass 23.2 t, not 10.9 to 20.3; side 10 mm, not 12 to 45 |
| Škoda T-24 | mass 25.3 t, not 10.9 to 20.3 |
| SMK | mass 44.4 t, not 17.4 to 30.5 |
| TT vz. 41-2 | budget +34, not +20 ± 10 |
| Skoda T-17 | mass 19.2 t, not 8.0 to 16.1 |
| Pz Hb 155 | budget -16, not -40 ± 10 |
| Pz. IV H | side 8 mm, not 14 to 54 |
| Pz 47 | gun depression 7, not 8 |
| X1A2 | front 20 mm, not 22 to 87 |
| 50 mm ShPLK 2,12 1020-LP | gun depression 3, not 5; budget +21, not +10 ± 10 |
| Barbaros | front 180 mm, not 65 to 160; side 100 mm, not 29 to 94; budget +36, not +20 ± 10 |
| Holub 2x75 | budget +43, not +20 ± 10 |
| Akıncı | gun depression 7, not 8 |
| Semovente 105/40 | budget -53, not +10 ± 10 |
| 152 mm ShKH 435 675 - TVP | budget +2, not -16 ± 10 |
| Praga TJ-88 | budget +26, not +10 ± 10 |
| TR-60 | front 300 mm, not 79 to 193; rear 10 mm, not 21 to 105 |
| BVP-78 | mass 12.0 t, not 12.2 to 24.6; front 17 mm, not 26 to 105; side 13 mm, not 14 to 70; rear 8 mm, not 9 to 61; budget +38, not +17 ± 10 |
| TR-38 | rear 4 mm, not 14 to 70 |
| vz. 44 FUTURA | front 165 mm, not 9 to 122; budget +31, not -30 ± 10 |
| Yavuz | mass 63.4 t, not 34.8 to 60.9 |
| 100 mm ShPTK 16 900-TVP | budget -51, not +10 ± 10 |
| LT-62B Vydra | mass 12.9 t, not 14.3 to 28.9; front 17 mm, not 31 to 123; side 9 mm, not 16 to 82; rear 8 mm, not 10 to 72; budget +21, not +31 ± 10 |
| Mızrak | no weak spot in front: 36% at the best, not 50% |
| Praga SH-250 | budget -131, not -30 ± 10 |
| TR-23 | rear 5 mm, not 10 to 72 |
| vz. 77 DANA | budget +9, not -20 ± 10 |
| Fatih | front 250 mm, not 92 to 226; 19% of the front open, not 25% to 70% |
| T105E1 | front 80 mm, not 92 to 226; side 5 mm, not 41 to 133; rear 10 mm, not 25 to 123; no weak spot in front: 44% at the best, not 50% |
| TVP 115 | 20% of the front open, not 25% to 70%; no weak spot in front: 39% at the best, not 50%; budget +35, not +20 ± 10 |
| Hançer | gun depression 2, not 8 |
| IS-130 | gun depression 3, not 6; budget +37, not +20 ± 10 |
| Praga TJ-120 | front 100 mm, not 108 to 264; gun depression 5, not 6 |
| ShKH vz. 64 | budget +23, not -16 ± 10 |
| Skoda T 60 | mass 37.2 t, not 46.8 to 81.9; front 65 mm, not 108 to 264; side 45 mm, not 48 to 156; rear 25 mm, not 29 to 144; budget +50, not +20 ± 10 |
| Sturmkater 25 cm | front 250 mm, not 12 to 168; budget +10, not -30 ± 10 |
| T-55A | gun depression 5, not 6 |
| TNH Ta skarab | front 100 mm, not 108 to 264; side 45 mm, not 48 to 156 |
<!-- end -->

### Duels within a tier

How long each tank needs to destroy each other of its tier at 150 m, lowest to highest.
"Front" is the mean of 0° and 20° off the bow, "side" of 90° and 65°. The real plates are
used; 60 % of the shots go at the best spot and 40 % at the middle of the tank, with the
gun half again as wide as fully aimed. Each shot uses the best shell. A win is a duel, front
to front, in which the other needs at least 1.5 times as long.

<!-- table: duels -->
| Tank | Tier | Class | Shots, front | Seconds, front | Shots, side | Seconds, side | Won/even/lost |
|---|---:|---:|---:|---:|---:|---:|---:|
| AH-IV-R1 | 1 | light | 103 to 134 | 22 to 31 | 79 to 104 | 15 to 23 | 2/3/0 |
| LT vz. 25 | 1 | light | 9 to 15 | 24 to 40 | 8 to 11 | 21 to 29 | 0/3/2 |
| Praga MT vz. 27 | 1 | light | 9 to 15 | 27 to 45 | 8 to 11 | 24 to 35 | 0/1/4 |
| Renault FT | 1 | light | 9 to 15 | 19 to 32 | 8 to 11 | 17 to 25 | 1/4/0 |
| Tančík vz. 33 | 1 | td | 103 to 141 | 12 to 21 | 89 to 104 | 9 to 12 | 3/2/0 |
| TKS | 1 | td | 17 to 23 | 16 to 23 | 16 to 20 | 13 to 19 | 1/3/1 |
| 4TP | 2 | light | 28 to 724 | 15 to 446 | 25 to 290 | 14 to 184 | 4/10/3 |
| 35M István | 2 | light | 7 to 18 | 30 to 92 | 6 to 14 | 29 to 70 | 0/13/4 |
| KhTZ-16 | 2 | td | 6 to 12 | 5 to 21 | 5 to 16 | 5 to 31 | 17/0/0 |
| Kosmaj | 2 | light | 7 to 18 | 17 to 71 | 6 to 14 | 17 to 49 | 0/14/3 |
| Lt vz. 24 | 2 | medium | 6 to 15 | 17 to 55 | 6 to 13 | 17 to 43 | 2/14/1 |
| LT vz. 35 | 2 | light | 7 to 19 | 24 to 74 | 7 to 14 | 23 to 56 | 0/13/4 |
| LTL | 2 | light | 10 to 77 | 28 to 220 | 9 to 43 | 21 to 123 | 0/11/6 |
| Praga MT vz. 30 | 2 | light | 7 to 19 | 18 to 78 | 7 to 14 | 16 to 49 | 2/13/2 |
| Skoda MU-6 III | 2 | light | 6 to 21 | 16 to 90 | 5 to 13 | 14 to 55 | 1/12/4 |
| Škoda Š-I-D | 2 | td | 6 to 11 | 22 to 44 | 5 to 11 | 20 to 46 | 0/16/1 |
| T-12 | 2 | medium | 5 to 12 | 21 to 58 | 5 to 10 | 19 to 48 | 0/16/1 |
| TNH | 2 | light | 7 to 18 | 20 to 68 | 6 to 14 | 20 to 49 | 0/15/2 |
| Vickers Mk. E | 2 | medium | 5 to 18 | 19 to 84 | 5 to 11 | 18 to 52 | 0/14/3 |
| Gazi | 2 | heavy | 4 to 10 | 32 to 87 | 4 to 8 | 29 to 73 | 4/12/1 |
| LT-10 | 2 | medium | 5 to 10 | 28 to 73 | 5 to 10 | 26 to 66 | 12/4/1 |
| Lt vz. 28 | 2 | heavy | 5 to 11 | 22 to 87 | 4 to 9 | 23 to 60 | 6/9/2 |
| Poštolka | 2 | light | 5 to 20 | 15 to 91 | 5 to 12 | 15 to 55 | 1/13/3 |
| ShH vz. 34 | 2 | spg | 2 to 6 | 19 to 77 | 2 to 5 | 19 to 58 | 0/9/8 |
| 7TP | 3 | light | 7 to 17 | 20 to 52 | 7 to 13 | 20 to 39 | 0/9/3 |
| 37M Hunyadi | 3 | light | 6 to 12 | 23 to 58 | 6 to 9 | 24 to 41 | 0/11/1 |
| GMC M67 | 3 | td | 4 to 5 | 22 to 36 | 4 to 5 | 20 to 29 | 0/9/3 |
| LT vz. 38 | 3 | light | 7 to 16 | 21 to 50 | 7 to 12 | 21 to 37 | 0/10/2 |
| M5 Stuart | 3 | light | 7 to 17 | 21 to 62 | 7 to 13 | 18 to 47 | 0/10/2 |
| Praga TT vz. 32-II | 3 | heavy | 4 to 8 | 18 to 50 | 4 to 6 | 16 to 34 | 4/7/1 |
| Pz. 39 mod 1941 | 3 | light | 6 to 12 | 20 to 52 | 6 to 9 | 21 to 37 | 0/11/1 |
| PzKpfw 38(t) Ausf. G | 3 | light | 7 to 14 | 23 to 50 | 7 to 12 | 23 to 41 | 0/9/3 |
| ShPTK vz. 34 | 3 | td | 5 to 9 | 18 to 40 | 5 to 7 | 18 to 30 | 0/11/1 |
| Škoda MT vz. 36 | 3 | medium | 5 to 11 | 23 to 54 | 5 to 8 | 23 to 38 | 0/11/1 |
| Škoda Š-III | 3 | medium | 5 to 11 | 20 to 49 | 5 to 8 | 21 to 34 | 0/11/1 |
| ShH vz. 38 | 3 | spg | 2 to 4 | 15 to 37 | 2 to 3 | 11 to 32 | 4/8/0 |
| Char G1 | 3 | heavy | 4 to 6 | 17 to 31 | 4 to 6 | 17 to 27 | 11/1/0 |
| BM-38 (p) | 4 | heavy | 4 to 9 | 20 to 50 | 4 to 6 | 18 to 35 | 1/9/0 |
| Kätzchen 38t 3.7cm | 4 | light | 19 to 42 | 16 to 43 | 17 to 27 | 14 to 26 | 3/7/0 |
| Kätzchen 76 | 4 | td | 3 to 7 | 32 to 85 | 3 to 5 | 30 to 62 | 1/8/1 |
| PM-1 | 4 | medium | 128 to 677 | 12 to 91 | 110 to 233 | 9 to 28 | 6/4/0 |
| Praga V-8-H | 4 | medium | 7 to 15 | 22 to 51 | 7 to 11 | 15 to 34 | 1/8/1 |
| PTBK | 4 | td | 6 to 17 | 30 to 118 | 4 to 6 | 19 to 32 | 0/1/9 |
| Tatra T-III | 4 | heavy | 6 to 13 | 23 to 53 | 6 to 9 | 18 to 36 | 1/8/1 |
| Tatra TT vz. 35 | 4 | heavy | 4 to 8 | 19 to 48 | 4 to 6 | 15 to 32 | 1/9/0 |
| BT-42 | 4 | spg | 2 to 4 | 11 to 42 | 2 to 3 | 15 to 35 | 2/7/1 |
| Pz. IV D | 4 | medium | 4 to 8 | 22 to 52 | 4 to 6 | 20 to 38 | 0/8/2 |
| ShPTK vz. 38 | 4 | td | 4 to 7 | 21 to 52 | 3 to 5 | 19 to 38 | 1/7/2 |
| Bergepanzer 38(t) | 5 | spg | 2 to 5 | 17 to 67 | 3 to 5 | 21 to 58 | 0/10/2 |
| 105 mm ShH 14,3 540-LP | 5 | spg | 2 to 4 | 12 to 39 | 2 to 5 | 15 to 47 | 5/7/0 |
| Avala | 5 | medium | 4 to 8 | 23 to 50 | 4 to 10 | 22 to 62 | 0/11/1 |
| Krahujec | 5 | light | 6 to 15 | 23 to 57 | 6 to 18 | 21 to 75 | 0/9/3 |
| PTBK 2x | 5 | td | 4 to 6 | 11 to 27 | 4 to 7 | 8 to 34 | 3/8/1 |
| St vz. 41 | 5 | medium | 4 to 8 | 24 to 50 | 4 to 9 | 23 to 61 | 0/11/1 |
| T-9 | 5 | medium | 4 to 8 | 20 to 43 | 4 to 10 | 18 to 55 | 0/12/0 |
| TNH 57 900 | 5 | light | 6 to 12 | 19 to 49 | 6 to 14 | 19 to 62 | 0/11/1 |
| 25TP KSUS | 5 | medium | 4 to 8 | 17 to 41 | 4 to 9 | 15 to 48 | 0/12/0 |
| Jagdpanzer 38(t) | 5 | td | 4 to 7 | 20 to 42 | 4 to 7 | 18 to 39 | 2/9/1 |
| Škoda T-24 | 5 | medium | 4 to 8 | 22 to 45 | 4 to 10 | 21 to 57 | 0/12/0 |
| SMK | 5 | heavy | 4 to 8 | 20 to 43 | 4 to 9 | 19 to 58 | 0/12/0 |
| TT vz. 41-2 | 5 | heavy | 4 to 6 | 32 to 50 | 4 to 6 | 31 to 47 | 0/12/0 |
| Skoda T-17 | 6 | light | 5 to 7 | 16 to 37 | 5 to 6 | 16 to 19 | 1/7/2 |
| Kätzchen T40 | 6 | light | 5 to 8 | 22 to 38 | 4 to 7 | 18 to 32 | 0/10/0 |
| M5 Stuart 90 | 6 | light | 4 to 5 | 19 to 32 | 3 to 5 | 17 to 31 | 0/9/1 |
| Pz Hb 155 | 6 | spg | 2 to 4 | 9 to 35 | 2 to 4 | 9 to 35 | 1/8/1 |
| Pz. IV H | 6 | medium | 5 to 7 | 20 to 35 | 4 to 6 | 17 to 31 | 1/9/0 |
| ShPTK vz. 40 | 6 | td | 3 to 6 | 18 to 36 | 3 to 5 | 17 to 33 | 0/10/0 |
| Škoda Š-IV-A | 6 | medium | 5 to 7 | 20 to 34 | 4 to 6 | 17 to 31 | 0/10/0 |
| Skoda T-25 | 6 | medium | 5 to 7 | 22 to 39 | 4 to 6 | 19 to 34 | 0/10/0 |
| T-11 | 6 | medium | 5 to 7 | 21 to 36 | 4 to 6 | 18 to 33 | 0/10/0 |
| Kätzchen 38t | 6 | td | 4 to 7 | 18 to 32 | 4 to 6 | 15 to 28 | 0/10/0 |
| Pz 47 | 6 | light | 5 to 8 | 21 to 33 | 4 to 7 | 18 to 31 | 1/9/0 |
| X1A2 | 7 | light | 5 to 11 | 23 to 52 | 5 to 8 | 21 to 36 | 0/9/1 |
| 44M Tas | 7 | heavy | 5 to 8 | 31 to 51 | 5 to 7 | 29 to 42 | 1/9/0 |
| 50 mm ShPLK 2,12 1020-LP | 7 | td | 17 to 26 | 22 to 35 | 17 to 20 | 21 to 26 | 0/10/0 |
| 76,2 mm ShH 6,3 900-LP | 7 | td | 5 to 9 | 21 to 39 | 5 to 7 | 21 to 29 | 0/10/0 |
| Barbaros | 7 | heavy | 4 to 7 | 29 to 63 | 4 to 5 | 25 to 40 | 0/10/0 |
| Durmitor | 7 | medium | 5 to 9 | 28 to 56 | 5 to 6 | 25 to 38 | 1/9/0 |
| Holub 2x75 | 7 | medium | 12 to 59 | 12 to 90 | 10 to 34 | 8 to 48 | 3/5/2 |
| Jestřáb | 7 | medium | 6 to 12 | 31 to 63 | 6 to 8 | 27 to 42 | 0/9/1 |
| Skoda T-40 | 7 | medium | 5 to 9 | 25 to 48 | 5 to 6 | 23 to 33 | 0/9/1 |
| Triglav | 7 | medium | 5 to 10 | 28 to 59 | 5 to 7 | 27 to 39 | 1/9/0 |
| Akıncı | 7 | light | 5 to 9 | 23 to 52 | 4 to 6 | 21 to 33 | 0/9/1 |
| Semovente 105/40 | 8 | td | 5 to 9 | 30 to 71 | 4 to 7 | 25 to 53 | 0/2/12 |
| 152 mm ShKH 435 675 - TVP | 8 | spg | 3 to 5 | 20 to 45 | 3 to 5 | 16 to 39 | 2/12/0 |
| BVP-64 | 8 | light | 8 to 30 | 19 to 101 | 7 to 17 | 16 to 54 | 2/10/2 |
| Cihla | 8 | heavy | 3 to 7 | 26 to 65 | 3 to 5 | 23 to 43 | 2/12/0 |
| Cotswold | 8 | medium | 5 to 10 | 26 to 59 | 5 to 9 | 22 to 47 | 1/12/1 |
| Praga TJ-88 | 8 | td | 5 to 11 | 19 to 52 | 4 to 7 | 16 to 32 | 1/8/5 |
| Sipahi | 8 | medium | 4 to 7 | 29 to 71 | 3 to 6 | 25 to 52 | 0/5/9 |
| Skoda T 27 | 8 | medium | 5 to 10 | 28 to 55 | 5 to 8 | 28 to 32 | 1/12/1 |
| T-52 | 8 | medium | 4 to 9 | 26 to 60 | 4 to 7 | 23 to 46 | 2/12/0 |
| TR-60 | 8 | heavy | 3 to 7 | 31 to 74 | 3 to 5 | 27 to 53 | 2/12/0 |
| BVP-78 | 8 | light | 49 to 165 | 14 to 36 | 45 to 88 | 13 to 26 | 6/8/0 |
| TR-38 | 8 | medium | 4 to 9 | 25 to 60 | 4 to 7 | 23 to 47 | 2/12/0 |
| TVP vz. 44 FUTURA | 8 | heavy | 4 to 7 | 30 to 66 | 4 to 6 | 27 to 54 | 3/11/0 |
| vz. 44 FUTURA | 8 | spg | 2 to 6 | 13 to 47 | 2 to 5 | 11 to 40 | 3/11/0 |
| Yavuz | 8 | heavy | 4 to 8 | 31 to 76 | 4 to 6 | 27 to 57 | 3/11/0 |
| 100 mm ShPTK 16 900-TVP | 9 | td | 2 to 12 | 8 to 83 | 2 to 8 | 8 to 49 | 1/5/6 |
| LT-62B Vydra | 9 | light | 2 to 14 | 6 to 62 | 2 to 10 | 7 to 42 | 1/11/0 |
| Hetman | 9 | heavy | 2 to 9 | 7 to 102 | 2 to 6 | 7 to 56 | 2/9/1 |
| Mızrak | 9 | td | 2 to 7 | 3 to 83 | 2 to 5 | 3 to 46 | 2/8/2 |
| Orel | 9 | medium | 2 to 13 | 7 to 76 | 2 to 8 | 8 to 44 | 1/10/1 |
| Praga SH-250 | 9 | spg | 1 to 3 | 5 to 46 | 1 to 3 | 5 to 39 | 0/1/11 |
| Skoda T-28 | 9 | medium | 3 to 14 | 7 to 74 | 3 to 9 | 7 to 42 | 2/10/0 |
| TNH Ta | 9 | medium | 2 to 12 | 4 to 65 | 2 to 8 | 4 to 36 | 1/10/1 |
| TR-23 | 9 | light | 3 to 19 | 6 to 71 | 3 to 12 | 5 to 40 | 5/7/0 |
| Vercors | 9 | medium | 2 to 13 | 5 to 92 | 2 to 8 | 5 to 49 | 1/9/2 |
| vz. 77 DANA | 9 | spg | 2 to 12 | 6 to 70 | 2 to 8 | 6 to 47 | 0/11/1 |
| Fatih | 9 | heavy | 2 to 10 | 7 to 105 | 2 to 6 | 8 to 56 | 4/8/0 |
| T105E1 | 9 | heavy | 2 to 9 | 9 to 104 | 2 to 6 | 10 to 61 | 5/7/0 |
| TVP 115 | 10 | heavy | 6 to 10 | 52 to 100 | 5 to 8 | 45 to 77 | 0/10/2 |
| Hançer | 10 | light | 7 to 13 | 29 to 56 | 7 to 12 | 29 to 55 | 1/9/2 |
| IS-130 | 10 | heavy | 5 to 9 | 49 to 97 | 5 to 6 | 44 to 61 | 0/9/3 |
| Kebne | 10 | medium | 7 to 12 | 33 to 64 | 6 to 10 | 29 to 55 | 0/11/1 |
| Praga TJ-100 | 10 | medium | 7 to 12 | 48 to 72 | 7 to 10 | 48 to 70 | 0/6/6 |
| Praga TJ-120 | 10 | heavy | 5 to 9 | 37 to 71 | 5 to 7 | 33 to 53 | 4/8/0 |
| ShKH vz. 64 | 10 | spg | 4 to 5 | 28 to 44 | 3 to 5 | 24 to 44 | 3/9/0 |
| Skoda T-28 86 | 10 | medium | 7 to 12 | 44 to 69 | 6 to 10 | 28 to 64 | 0/8/4 |
| Skoda T 60 | 10 | heavy | 6 to 10 | 35 to 58 | 6 to 9 | 30 to 56 | 9/3/0 |
| Sturmkater 25 cm | 10 | spg | 3 to 5 | 22 to 55 | 3 to 4 | 22 to 44 | 7/5/0 |
| T-55A | 10 | medium | 7 to 12 | 37 to 72 | 6 to 11 | 32 to 62 | 0/11/1 |
| TNH Ta skarab | 10 | heavy | 6 to 9 | 40 to 81 | 5 to 8 | 35 to 65 | 0/9/3 |
| X103D | 10 | heavy | 5 to 8 | 45 to 94 | 4 to 6 | 41 to 66 | 1/8/3 |
<!-- end -->

The rules behind it:

- No tank needs more than 180 s for the side, or half again as long for the front,
  against all of its tier.
- No tank wins against more than half of its tier.
- Only an spg may lose to all of its tier.
- No shell destroys an undamaged tank of its tier.

Tier 1 has one tank, so there is nothing to compare it with yet. Tiers 8 and 9 have two
each; the duels say little about how a third would fare.
