# Tanks

A multiplayer tank game in Rust and Bevy 0.20, laid out like
[Mrow](https://github.com/antosatko/mrow): two teams, one life each, and a base
to defend. Shells fly and drop, armour counts by thickness and angle, and
modules break. Bots take the places nobody plays.

## Playing

```sh
cargo dev    # for development: quick to rebuild
cargo play   # fully optimised, slow to build
```

The game starts in your garage. Choose a tank along the bottom and press **Battle**: that needs nobody else, as bots
fill both teams. To play together, one opens **Play** and presses **Host a game**; the others type the address shown
there and press **Join**. Hosting uses UDP port 27020; for play over the internet the host's router has to forward it.

**Test battle**, on a tank you do not own, lets you try it as it was built: 10 against
10 with hard bots. It earns nothing.

After a battle the garage opens its summary. **Shots** lists what your main gun fired and what struck you; choose one
to see it on the tank it struck.

### What battles bring

- **Silver** buys tanks.
- **Experience** stays with the tank that earned it. On the way it opens places for upgrades, paint, the next tank in
  the tech tree and marks on the gun.
- **Tokens** come with hard medals and pay for battles in special tanks.

You win by destroying the enemy team or by standing in its base for 100 s. A hit
takes away what you had captured.

| Key | |
|---|---|
| `W` `A` `S` `D` | drive |
| Mouse, left button | aim, fire the main gun |
| `Space` | machine guns and second guns |
| Right button | hold the turret still |
| `1` `2` `3` | choose the shell |
| `R` | reload a partly used magazine |
| `Shift` or wheel | gun sight |
| `Tab` | names and health of all |
| `H` | short hints on or off |
| `Esc` | menu and help |

The cross is where you look; the ring, its dot and the line show where shots land. Their colour is your chance to pierce what you
point at: green good, yellow even, red poor.

## Settings for admins

The host is an admin: **Match rules** on the page **Play** lists the rules with `-` and `+`. Among them are
tier, special tanks, tier spread, team size, bots and their skill, times, friendly fire, spotting,
damage and the maps.

## Dedicated server

```sh
cargo server               # settings in server.toml, written on the first start
cargo server other.toml
```

Set `admin_password` there to change the rules from the page **Play**. Passwords travel
unencrypted, so do not use one you need elsewhere.

## Tanks and maps

- [Tank guidelines](docs/tank-guidelines.md): characteristics by tier and class
- [Map design](docs/map-design.md)
- [Asset formats](docs/design/formats.md)

After adding or changing a model, `python tools/sprocket/thumbs.py missing` renders
its picture for the garage.

After changing tanks, maps or bots, let bots try them:
`cargo run -p tanks-sim --example arena -- 6`.

## Battle data for balancing

Whoever hosts saves what each tank did in every battle in `records/`, in the folder
the game was started from: damage, kills, shots, hits, how long it lived and more, without
player names. The dedicated server does the same (`records` in `server.toml`).

```sh
python tools/records.py             # tables by tier, and which tanks stand out
python tools/records.py --players   # without bots
python tools/records.py --csv tanks.csv
cargo run -p tanks-sim --example arena -- 50 0 normal mixed   # more bot battles
```

After a tank's stats or armour change, only its new battles count.

## Workbench

A local editor and control room for the project data is available with:

```sh
python tools/run_workbench.py --open
```

It opens at `http://127.0.0.1:8765/`. Change stats, guns, armour thickness, names
and classes, compare the tanks of a tier, look at battles and let bots fight.
Changes stand in `tools/edits.json` too, so that `balance.py` and the Sprocket
export keep them. More in [`tools/workbench/README.md`](tools/workbench/README.md).

## Handing it out

```sh
python tools/release.py
```

It writes `target/dist/Tanks-v<version>-windows.zip`. The sounds are inside the program there
(feature `sealed`), as their licence asks, so that zip may be public. Older zips had them as files.

## Licence

The code is under the MIT licence. Sources of the models, fonts and sounds are in
the `CREDITS.md` files under `assets/`. The sound files may be used in the
game but not handed out as files, so git leaves them out and a clone is silent.
