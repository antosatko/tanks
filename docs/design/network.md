# Network

The server decides everything, 30 steps a second. The game must still feel as
if it ran alone, so:

- **The own tank is simulated on the player's side at once** (`mine.rs`), with the
  server's code (`Vehicle::step`, `pull`, `kick`): hull, turret, guns, reload and shots.
  The server answers each input by number; the client then starts from the
  answer, repeats the inputs since, and fades any difference out.
- **Shots** show at once. When the server tells of the same shot, the tracer takes
  its true way and number. It waits where it hits until the server says what happened.
- **Inputs** are sent three times, in case a packet gets lost. The server drops what
  always waits in the queue, so no lasting delay builds up.
- **Others** are shown 1.4 steps behind the server when it runs on the same computer,
  and 2.5 over a network.
- **Pictures** are drawn at twice the screen's rate and the newest one is shown.

`tanks --host --now --shots scratch/x 26` plays hidden, then prints the frame times
and how far corrections moved the tank.

## Totals and blocked damage

- `Own::sums` holds the tank's damage, blocked damage and kills in every snapshot, so latecomers and lost packets do
  no harm. The client's own reckoning carries them along unchanged.
- `Blocked` follows the `Impact` of a shell that armour stopped: what it would have done on average, less what high
  explosive did all the same. Flames do not count.
- A fire tells its `Damage` once a second.

## Looks and upgrades

- After `Pick` a client sends `Setup` for that tank: its look and upgrades. Another pick clears it.
- The server brings it within bounds (`Setup::clean`) and drops upgrades that are unknown, do not fit or do
  not go together (`upgrades::choose`). If the player gets another tank than the one picked, the setup is not used.
- `MatchStart` tells everyone the setup of each tank in the battle. The upgrades in it are those that count: none
  if the rule `upgrades` is off. Server and clients make the tank from them with the same `Assets::equip`,
  so predictions hold. A client whose files give another result leaves with a notice.
- The server ignores messages of more than 4096 bytes from a client.

## What is run over

`Crushed` names the object and the way it falls, in one byte (`felled.rs`): the way the tank moved where it struck
it, or beside what stands there. Fences, hedges and wagons tip over their long side. How it lies follows from the
map, so server and clients agree on where a felled crown hides tanks. `--felled` shows a map with all of it down.

## After the battle

- `Report` tells a player about their own tank only: when it is destroyed, and before `Over`. It lists the last
  60 blows, small shells in quick succession as one, with place and direction as seen from the hull.
- `Over` has everyone's score. `blocked` is what shells would have done that the armour stopped; `spotted` is
  damage by friends to enemies that the shooter did not see, shared among those who did.
- The result stays 20 s, or until every player has sent `Ready`.
