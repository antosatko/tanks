# Interface

Code: `crates/tanks-game/src/ui.rs` and `ui/`. All of it is BSN. It reads the
session, the battlefield and the tanks; nothing in the game depends on it.

| File | What |
|---|---|
| `theme.rs` | colours, letters, buttons, panels, scrolling parts, size |
| `tips.rs` | notes beside the pointer, and what the game's words mean |
| `menu.rs` `settings.rs` `help.rs` | the first screen; the tabbed settings sheet; the help over any screen |
| `lobby.rs` `rules.rs` | the lobby's frame, players, chat and rules |
| `garage.rs` | which tank is viewed and picked, and which fit the match |
| `garage/list.rs` | cards, filters, search, sorting |
| `garage/studio.rs` | the turning tank, its light, and the camera of menu and lobby |
| `garage/detail.rs` `ratings.rs` | bars, advice, shells, exact figures |
| `garage/mine.rs` `mine/paint.rs` `mine/loadout.rs` | the player's own garage: its frame, the paint page, the upgrades page |
| `garage/paints.rs` `garage/coat.rs` | ready-made and random paints; putting a look on the tank on show |
| `hud.rs` `sight.rs` `markers.rs` `minimap.rs` | the battle's figures, cross and ring, names, map |
| `strikes.rs` | puts the battle's events together, blow by blow; no drawing in it |
| `feed.rs` `marks.rs` | the cards beside the cross and the kills; the hit marker and where blows come from |
| `status.rs` `result.rs` | teams, hints; result and `Esc` menu |
| `report.rs` | the card when the own tank is destroyed; the result's page "Your battle" |
| `preferences.rs` `saved.rs` | name, address, tank, bot skill, hints, volume and mouse preferences: `tanks/player.txt` in the user's settings folder |
| `setups.rs` (beside `ui.rs`) | each tank's paint and upgrades, and the favourites: `tanks/setups.json` in the same folder |
| `deeds.rs` (beside `ui.rs`) | battles, bests, medals and gun marks of each tank: `tanks/deeds.json` in the same folder |

## Rules

- **Size.** Everything is laid out for 1280 x 720. `theme::fit` sets `UiScale` to
  the window's share of that, to the power 0.75 above 1. Whoever places a node by
  the window's pixels (the ring, the names) divides them by `UiScale`.
- **Buttons** carry an `Act`; `perform` in `ui.rs` does it.
- **Cost.** A part is made anew only when the key it was made from changes. Texts
  that change often are written in place, and only if they differ. The cards of the
  list are made once, then hidden, marked and reordered.
- **Words.** Say what the player can do, in plain words. Explain a term with
  `tips::term`. Saira has no check marks, stars or up and down triangles.

## News in a battle

- **Right of the cross**: what the player's shells did, with the damage and, if they failed, why. **Left**: what was
  done to the player, by whom, what the armour blocked, and what the crew has mended. Three cards a side for 4.5 s,
  7 s with an explanation; the newest is on top. Machine guns, flames and fires add up in one card.
- **Around the cross**: four strokes, white for harm, yellow for none, red for a kill; a mark 150 px out points to
  where a blow came from, red if it did harm and green if not.
- **Bottom left**: damage, blocked damage and kills so far, from the server (`Own::sums`).
- **Top**: being seen, burning, and bases being taken or slipping away. Kills stand beside the list of enemies.
- `Cue` in `sounds.rs` plays two notes: being seen, a kill, a part broken, a part mended.
- **Bottom middle** (`ammo.rs`), in icons: the main guns with their rounds, the shells to choose from with their
  penetration in mm, and a box for each kind of gun that `Space` fires, rockets first, then cannons, then machine
  guns. Each gun has a bar of its own: amber while it loads, green for what is left of the belt, red when empty.
- **Icons** are white PNGs from `tools/icons.py`, in the style of Mrow's; the game tints them. Damaged parts of the
  tank are amber icons over its name, broken ones red.

The middle, 190 px to each side of the cross, stays free of boxes.

## Alone against bots

"Play against bots" hosts on a free port for one player, with a lobby of 600 s so
that the player starts the match. The match tier follows the tank picked, so every
tank fits, except the special ones, which wait for the rule "Special tanks" (off at first,
remembered once changed). In other games, tanks outside the match's tiers can be viewed but are
dimmed, say why, and are not sent to the server.

## Tech tree

The button "Tech tree" in the lobby lays `garage/tree.rs` over it: `tree.json` as lines from tier I down, lights left. A
click chooses a tank as in the list; pale ones do not fit the match. Esc closes it.

## My garage

"My garage" in the menu and in the lobby opens the player's own garage (`Garage::mine`). No rules bind there:
every tank can be looked at, painted and equipped. It takes the place of the panels beneath (`Beneath`), which are
made anew when it closes; the connection to a server stays, and a match that starts closes it. In the menu, the tank
on show becomes the one for the next game; in the lobby it is picked as in the lobby's list.

- **Tank**: the lobby's list and details. "Favourites" is one more filter, in the lobby, too.
- **Paint**: ready-made paints on the left (`paints.rs`); on the right one to four colours by slider or palette,
  pattern, size, wear, dirt, shine, number and emblem. A ready-made or random paint leaves number and emblem as they
  are. "Copy this paint" keeps a paint for other tanks. Without a paint of the player's the tank wears its own.
- **Upgrades**: those that fit on the left, by kind; up to `setup::SLOTS` carried on the right, one of each kind, with
  the figures that change, before and after.

Esc goes from a page to the tanks and from those out. Page Up and Page Down change the tank, the Tab key goes from
button to button (a frame shows where), Enter or Space presses, the arrow keys move a slider.

The two sides are made anew only if what they consist of changes (`paint::key`). Colours, sliders and marks change in
place, or dragging would break off.

**Saving.** `Setups` holds one `tanks_core::Setup` a tank. It is written half a second after the last change and when
the game closes, to a new file that then takes the old one's name. A damaged file is renamed to
`setups.damaged-<n>.json`; what could be read of it is kept. A file that cannot be read at all is not written to.
With `--shots` nothing is read or written.

**Emblems** are `assets/emblems/<id>.png` with names in `index.json`, drawn by `python tools/emblems.py`.

**In a match.** `tell_setup` in `session.rs` sends the setup of the picked tank after the pick, and again once a change
to it has rested. The server sends back in `Seat::setup` what counts; the tank on show and those in battle wear their
look as a `paint::Coat`.

## Pictures of the tanks

`python tools/sprocket/thumbs.py [missing | <id> ...]` writes
`assets/tanks/thumbs/<id>.webp`. Without one, a card shows the tier instead.

## Trying it

`--shots <folder> <seconds>... --size 2560x1440 --press "Play against bots"`
runs hidden and saves pictures. `--press` also takes `Esc`, `find:<words>`,
`tip:<term>` and `key:Tab`, `key:PageDown`, `key:Right`, `key:Enter`. `--view <x>,<z>,<up>,<yaw>,<pitch>`, once for each picture, looks at a map from there
and `--boxes` draws what stops shells and what hides. After 25 s in the lobby or a battle it prints frame times.
