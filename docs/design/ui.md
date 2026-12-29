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
| `hud.rs` `sight.rs` `markers.rs` `minimap.rs` | the battle's figures, cross and ring, names, map |
| `status.rs` `result.rs` | hits and why they failed, kills, teams, hints; result and `Esc` menu |
| `preferences.rs` `saved.rs` | name, address, tank, bot skill, hints, volume and mouse preferences: `tanks/player.txt` in the user's settings folder |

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

## Alone against bots

"Play against bots" hosts on a free port for one player, with a lobby of 600 s so
that the player starts the match. The match tier follows the tank picked, so every
tank fits, except the special ones, which wait for the rule "Special tanks" (off at first,
remembered once changed). In other games, tanks outside the match's tiers can be viewed but are
dimmed, say why, and are not sent to the server.

## Tech tree

The button "Tech tree" in the lobby lays `garage/tree.rs` over it: `tree.json` as lines from tier I down, lights left. A
click chooses a tank as in the list; pale ones do not fit the match. Esc closes it.

## Pictures of the tanks

`python tools/sprocket/thumbs.py [missing | <id> ...]` writes
`assets/tanks/thumbs/<id>.webp`. Without one, a card shows the tier instead.

## Trying it

`--shots <folder> <seconds>... --size 2560x1440 --press "Play against bots"`
runs hidden and saves pictures. `--press` also takes `Esc`, `find:<words>` and
`tip:<term>`. `--view <x>,<z>,<up>,<yaw>,<pitch>`, once for each picture, looks at a map from there
and `--boxes` draws what stops shells and what hides. After 25 s in the lobby or a battle it prints frame times.
