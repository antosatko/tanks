# Interface

Code: `crates/tanks-game/src/ui.rs` and `ui/`. All of it is BSN. It reads the
session, the battlefield and the tanks; nothing in the game depends on it.

| File | What |
|---|---|
| `theme.rs` | colours, letters, buttons, panels, scrolling parts, size |
| `tips.rs` | notes beside the pointer, and what the game's words mean |
| `settings.rs` `help.rs` | the tabbed settings sheet; the help over any screen |
| `rules.rs` | the rules of a match |
| `garage.rs` | the page that is open, which tank is viewed and picked, and why one cannot be played |
| `garage/frame.rs` | the garage's frame: top bar, left and right panel, the sheet over the tank |
| `garage/list.rs` | the row of tanks along the bottom: cards, filters, search, sorting |
| `garage/studio.rs` `garage/views.rs` | the turning tank, its light and camera; how it is looked at: classic, armour, effective, modules, and a tank as a shot struck it |
| `garage/detail.rs` `ratings.rs` | bars, advice, shells, exact figures |
| `garage/paint.rs` `garage/loadout.rs` `garage/tree.rs` | the pages for paint, upgrades and the tech tree |
| `garage/battles.rs` `garage/medals.rs` | the last battles with their shots; the medals |
| `garage/play.rs` `garage/accounts.rs` | hosting, joining, players and chat; the accounts |
| `garage/paints.rs` `garage/coat.rs` | ready-made and random paints; putting a look on the tank on show |
| `hud.rs` `sight.rs` `markers.rs` `minimap.rs` | the battle's figures, cross and ring, names, map |
| `strikes.rs` | puts the battle's events together, blow by blow; no drawing in it |
| `feed.rs` `marks.rs` | the cards beside the cross and the kills; the hit marker and where blows come from |
| `status.rs` `result.rs` | teams, hints; result and `Esc` menu |
| `report.rs` | the card when the own tank is destroyed; the summary of a battle |
| `preferences.rs` `saved.rs` | name, address, tank, bot skill, hints, volume and mouse preferences: `tanks/player.txt` in the user's settings folder |
| `setups.rs` (beside `ui.rs`) | each tank's paint and upgrades, and the favourites: `tanks/setups.json` in the same folder |
| `account.rs` (beside `ui.rs`) | silver, tokens, owned tanks, and the experience and records of each tank, for each account: `tanks/accounts.json` in the same folder |
| `deeds.rs` (beside `ui.rs`) | battles, bests, medals and gun marks of each tank, and the reckoning after a battle |
| `history.rs` (beside `ui.rs`) | the last 10 battles of each account, with every shot: `tanks/battles.json` in the same folder |
| `rings.rs` (beside `ui.rs`) | the marks round the barrel, in the garage and in battle |
| `garage/offer.rs` | silver and tokens, what a tank costs, and its course of experience with the milestones |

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

## The garage

The game starts here, and comes back here after a battle. The same frame stays up without a server (`Screen::Menu`)
and in a match (`Screen::Lobby`). `Garage::page` says what it shows: the tank, its upgrades or its paint beside the
turning tank; tech tree, medals, battles, play and account on a sheet over it. Esc goes back to the tank.

**Battle** hosts on a free port for one player, picks the tank on show and starts (`Garage::quick`); the match tier
follows the tank. In a match with others the button says that one is ready, or starts it as the host. Tanks outside the
match's tiers can be viewed but are dimmed, say why, and are not sent to the server.

After a battle `come_home` opens its summary. A server of one's own for one player is left at once; one with others
stays connected, and the next match still starts.

## Looking at a tank

- **Classic**: as it is painted. **Armour**: the plates by thickness. **Effective**: what a chosen shell can pierce from
  where the camera stands. **Modules**: what lies inside.
- **A shot** (`views::Struck`): the tank that was struck as it stood, its turrets and guns turned as they were, the
  path of the shell, where it struck, and its penetration against the armour it met. `Report::shells` brings the shots
  by the player and on them, main guns only, up to 400. A miss is listed but has nothing to show.

## Tech tree

`garage/tree.rs` shows `tree.json` as columns from tier I down, lights left.
A click chooses a tank as in the list; pale ones do not fit the match. White names are the player's, green ones can be
bought at once, grey ones are locked. `tree::ways` in `tanks-core` finds how a line runs, so that none
passes behind a tank it does not lead to; the workbench does the same in `app.js`.

## Accounts and what they earn

An account is a name on this computer, without a password. The name at the top right leads to the page that changes between them and
begins new ones; the settings rename one. Accounts live only in the client: the server neither knows nor checks them.
Before there were accounts, records were in `deeds.json`; the first account takes them over. A damaged file is set aside
like that of the setups. Paints, upgrades and favourites belong to the computer, not to an account.

The rules are in `economy.rs` of `tanks-core`:

- A battle that is seen to its end brings experience and silver for damage, spotting, blocked shells and kills, measured
  by the mean health of the tanks in it; half as much again for a victory, 0.8 with easy bots and 1.25 with hard ones.
  Silver also grows with the tank's tier.
- **Experience** belongs to the tank that earned it and is never spent. A tank's whole course is what the next tank
  takes; at the end of a line it goes by tier. `MILESTONES` tells what opens on the way:

  | Share | Opens |
  |---|---|
  | 0.25, 0.75, 1.25 | a place for an upgrade each |
  | 0.5 | paint |
  | 1 | the next tanks, to be bought for silver |
  | 2 | marks on the gun, for what was done with it lately |

- Tier I tanks in the tree are everybody's. What nothing leads to costs silver only, but twice as much.
- **Tokens** come with hard medals (`Medal::tokens`). Special tanks are not bought: each battle in one costs 1 token up
  to tier V and 2 above, taken when the battle begins. They bring silver and experience as others do, but lead nowhere.
  One that was bought before there were tokens stays free.

`Account::allowed` takes from a setup what its tank has not reached. It stays saved and counts once the tank has.
Accounts from before version 0.1.10 are converted once (`Book::part`): the common experience is shared among the tanks
played, and the old file is kept as `accounts.before-0.1.10.json`.

A tank that is locked can be viewed, but not picked. If a match has no tier the account owns a tank of, the
server gives one at random, as to anybody without a choice. `--all-tanks` lets every tank be played.

## Paint and upgrades

- **Paint**: ready-made paints on the left (`paints.rs`); on the right one to four colours by slider or palette,
  pattern, size, wear, dirt, shine, number and emblem. A ready-made or random paint leaves number and emblem as they
  are. "Copy this paint" keeps a paint for other tanks. Without a paint of the player's the tank wears its own.
- **Upgrades**: those that fit on the left, by kind; as many as the tank has places carried on the right, one of each kind, with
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

The test in `tanks-game`'s `lib.rs` runs the client without window, sound and graphics card: from the garage
through its pages and the tech tree to a battle, its pay and its shots, and checks that no words leave a window of 1280 x 720.

`--shots <folder> <seconds>... --size 2560x1440 --press Battle`
runs hidden and saves pictures. `--press` also takes `Esc`, `find:<words>`,
`tip:<term>` and `key:Tab`, `key:PageDown`, `key:Right`, `key:Enter`. `--view <x>,<z>,<up>,<yaw>,<pitch>`, once for each picture, looks at a map from there
and `--boxes` draws what stops shells and what hides. After 25 s in the lobby or a battle it prints frame times.
