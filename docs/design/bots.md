# Bots

Code: `bots.rs`, `bots/` (`aim`, `craft`, `groups`, `guess`, `lanes`, `moves`, `posts`) and `nav.rs` in
`crates/tanks-sim/src`. Bots know only what their team sees, and drive through
the same input as a player.

**Hard bots** (`craft.rs`; only they). They play their class and their tank's figures on top of all below:

- **Fire.** A bot shoots when waiting for the aim to close would gain less than the fire lost by it (`fires`), but not while
  its hull swings, unless within 35 m. On the move it stands for a moment when its gun is ready and that makes the shot
  much better (`halts`). One that comes back into view has to be noticed again first, as at the first sight.
- **Distance.** Each class looks for places at its own distance to the enemy (`ring`). Tank destroyers and artillery
  follow 120 and 180 m behind their group, stay where they have a shot and nobody sees them, and fall back from
  who comes within 130 m while they load.
- **Cover.** Ways avoid open land (`Open`, a grid of how far one sees from each place). The route tells the direction
  and not every metre. Bots hide for shorter loading times and look farther for somewhere to do it, and on ways
  under 70 m they back off rather than show an enemy their rear.
- **Late in the battle** (`late`: three tanks or fewer left on a side, or after 360 s) flanks no longer count. The nearest to
  the enemy's base takes it, if the team is not behind in numbers; the others go for known enemies and then for the
  likeliest spots.
- Of an unseen enemy they know only the health it had when last seen.

In 320 mirrored battles against hard bots without this they won 80.9% ± 2.8. They fired 4.3% instead of 9.3% of their shots while
swinging, and showed their rear 6.0% instead of 8.9% of the time. Battles among them had no draws in 64, and the late phase took
88 s instead of 147 s. The largest bunch is 41% of a team, as before. Driving in an enemy's sight hardly fell (22% instead of 24%).

Tried and dropped, as they won nothing: choosing targets by harm and time to destroy them, weighing firepower and armour
before attacking (it drew bots out of cover), looking for the enemy's side with medium tanks, going farther for bushes and waiting in them.

**Ways.** A 1.5 m grid stores how far each place is from the nearest wall. The search
prefers the middle of streets and leaves out places too narrow or steep for the
tank. Each bot takes one of the map's routes. One that does not get on
backs out and looks for another way.

**Routes** (`lanes.rs`; not for easy bots). At the start each route is rated by how far one sees
from it and by its length. Heavy tanks prefer streets, tank destroyers and artillery open ground,
light tanks long open ways round. While enemies are
known, ways lead round the places those enemies see.

**Groups** (`groups.rs`, `lanes::groups`; all bots). A team covers every flank, not the one that wins most: it splits
evenly into groups of two or more over the routes, seven tanks into 2, 2, 2 and 1. Where a map has more routes than
that, chance and the routes' `draw` decide which stay empty. Tanks change places until each has a route that suits it,
no group is without a tank to go first or has two artillery pieces, and the groups are about equally strong. Players
are not counted. Then a group

- marches at the pace of its slowest: who is over 20 m ahead (light tanks 45 m) slows down and at last waits, 12 s at
  most. Tank destroyers follow 50 m behind and artillery 110 m, and do not stop at lookouts while the others go on;
- shoots at one target if it can, and counts its members within 220 m when it weighs whether to attack;
- minds its own flank: enemies out of sight and over 220 m off, or over 110 m from its route, are left to the others;
- takes in the last tank of another group within 400 m, up to four. Who was sent alone stays alone.

**Guesses** (`guess.rs`; not for easy bots). For each enemy a team keeps 40 guesses of where it is. They start at
the enemy's spawns, drive along the routes that suit such a tank and stop at crossings and long views, tank destroyers
and artillery longest. A sighting gathers them there; once the tank is lost some stay, some go on and some fall back.
Guesses go to where the battle is, and vanish where a friend looks and sees nobody. No bot is told where an
unseen enemy really is. `Hunch` says what bots make of it and how the team divides up:

- `reach`, `calm`: with fewer than `calm` enemies expected within `reach` metres (more for artillery, less for light
  tanks) a bot drives on: no wait at the start, no lookout.
- `fear`: how much of the unseen enemies' likely health counts when it weighs whether to attack.
- `hunt`: with so many enemies expected at one spot within 280 m, and friends enough, it leaves its route for it.
  Not for tank destroyers and artillery.
- `stay`: how long it stays at a lookout.
- `heed`: tank destroyers and artillery keep back early on even with nobody near. `point`: the gun points to the
  likeliest spot on the way. Both are on. `look`: lookouts are chosen by the likeliest spots. Off, it won nothing.
- `groups`: the team goes in small groups, as above. On; the next two count only without it.
- `crowd`: how much a friend on a route draws others to it. Below 0 the team goes together. `scouts`: light tanks
  spread over the other routes all the same.

`cargo run -p tanks-sim --example tune` finds these numbers: many settings fight bots that do not guess, with the same
tanks and each side in turn, and the better ones go on to more battles. It ranks them by battles won and health left,
less 0.3 points for every second stood around in the first 90 s. `tune -- check 40` measures what the game uses,
`tune -- parts` what each part of it does.

Guessing by itself halves the wait but wins no more battles than bots without it (47.5% ± 2.8 of 320). What wins is
going together. Of 160 battles each against the old bots, which spread over all routes, the same bots won 52.5% spread
out, 66.9% in one group and 62.5% in one group with scouts. The last won 58.8% ± 3.2 of 240
fresh battles and was in use until it proved dull to play: everybody followed one horde. Groups on all flanks replaced it
for that reason, not because they win more. In 30 battles on each map (`--example where`), 45 to 75 s in, a
team is on 3.8 routes instead of 2.5, with 35% instead of 61% of it in its largest bunch; battles take 218 s instead of 205 s.

Tried and dropped, as they won nothing or lost: waiting for friends or for enemies to come first, staying after an
enemy is lost, ways out of the enemies' likely sight, going to friends' fights, groups of three or four, and shooting
first at who is nearly gone (35%). A route's `draw` in the map file makes bots like it more or less.

**Places to fight from** (`posts.rs`; not for easy bots). With an enemy known, a bot looks at places
within 26 to 36 m from which its gun sees the enemy. For the best few it traces rays from the enemy's
gun and adds up the area of its own tank that they pierce, standing at several angles. It goes where
that area, with the way there and other enemies counted in, is smallest. Hull-down behind a crest and
sidescraping at a corner come out of this by themselves. While loading it rolls straight back out of
sight if there is a spot, then returns. On the march it stops about every 130 m (mediums and heavies 260 m) at such a place to
look along the route: seconds for most tanks, longer for tank destroyers and artillery. A bot that
meets clearly more enemies than it has friends around waits 4 s for them.

**Unseen shooters.** A bot struck by an enemy that nobody sees learns, like a player, only the direction. Five places
along that line, in its far half, stand for the shooter. The bot drives to the nearest spot within 50 m where something
solid as wide as the tank is between it and all five, best the way it is rolling, and drives on if there is none. It
turns its gun that way and leaves out the points of its route in that line. For 30 s, or until the enemy is seen, its
whole team plans its ways out of that line. In `tests/snipers.rs` 12% instead of 45% are still in the line 7 s later.

**Bushes.** Each bush around is tried as well, from 21 m behind it, where even a shot does not give
the bot away. Where the enemy cannot see it, its open area counts for 30%, and being seen costs 1 m².
A place from which it would lose sight of the enemy costs more, unless a friend sees that enemy.
Such a bot stays there to load and leaves its machine guns alone. Looking out, it sits right
behind the leaves; light tanks, tank destroyers and artillery go up to 55 m for that and stay longer.
Ways lead round what the enemies see through the leaves, too.

In 144 battles at tiers 3 to 10, before there were bushes, normal bots with this won 119 against the same tanks without
(`arena ... versus`). An enemy saw less than half the hull 40% of the time instead of 30%.

**Places behind bushes** (`nests.rs`). Maps name places from which a gun overlooks a target from behind bushes
(`MapDef::hides`). At the start up to two tank destroyers a team, whose routes come by and who can be there in 65 s, go there: common on Vrty, rare on Chmelnice and Výlov. They leave when
nobody comes any more or an enemy is within 60 m. In 160 battles against teams without it they won 49% ± 4, so it
is there for variety. `Hunch::nests` can send light tanks to the places for scouts, too: with one, teams won
46% ± 6, and with both kinds 44% ± 4, so that is off.

**Aim.** Easy bots aim at the middle. Others try 14 (normal) or 32 (hard) plates and
work out, with the real armour rules, what share of shots would go through. They
aim at the best and switch shells for it. They leave out places the gun
cannot be raised or lowered to, or that a wreck covers.

**Wheels.** A vehicle whose json has `tracks.turn` (metres of its narrowest circle) runs on wheels: `drive.rs` turns
it only while it rolls, and backwards the other way round. Bots take a bow if there is room, else they go to and fro.

**Moves.** They hide while loading, go round a target they cannot pierce, and return
when their base is being taken. After 10 s and one loading time of facing a target without hurting anyone
they try another side. Out of ammunition, they go for the base.

**Courage.** A bot weighs the health of the friends within 110 m, with its own, against that of the
enemies known within 230 m, and how many tanks each team has left (`bold` in `moves.rs`). In an even fight it first
uses cover. If it hurts nobody from there for about 15 s, it needs less and less to feel strong enough.
Shooting unseen, it needs twice as much. Heavies need
the least to feel strong enough, then mediums, light tanks, destroyers and artillery. Then it goes at
the enemy (`push`): it stops to shoot and comes nearer while it loads, instead of hiding. It also comes
to enemies that friends have found within 200 m, and always goes for one that a single hit destroys.
After 20 s without a shot at anyone it goes
back to its route, longer each time. Below a fifth of its health, or against too many, it fights from cover as described here. Easy bots
know none of this.

**Ramming.** A bot runs into an enemy 9 to 40 m ahead of it if the way is free and it expects to
destroy it, or to do at least twice the harm it takes (`rams` in `moves.rs`). Easy bots do not.

**Guns that hardly turn.** A bot whose main gun does not turn all the way round (`Vehicle::arc`)
lays the hull on the place it aims at. The hull rests while the gun can do the work, since
turning spoils the aim. Such a bot stops to shoot at what it can pierce within 330 m, turns
2.5 s before the gun is ready and moves while it loads. Guns with a trigger of their own, like
the one in the Char G1's turret, fire whenever they are on the target themselves.

**Angles.** Standing still, normal and hard bots turn the hull to where the armour stops most
shells of the other team's middle gun, with the turret on the enemy. `cover.rs` works that out
at the start of a battle, 0 to 60° to each side; `--example coverage` prints it for every tank.
In 40 mirrored tier 10 battles (hard) it won 18 against the fixed 23° used before: no gain shown.

**Water.** Ways keep a few metres off water deeper than 1 m, and bots brake before sliding into it.
One that is in it leaves by the nearest gentle bank before anything else (`Nav::way_out`).

**Flamethrowers** drive to within 45 m of their target; flame reaches 75 m.

**Checks.** `cargo run -p tanks-sim --example arena -- 6` fights on every map and
reports winners, stuck tanks and battles without a winner. `--example plates` lists how much
of each tank its tier's gun pierces. At tier 10 hard bots pierced with about 92% of
their hits and easy ones with about 75%; at lower tiers most armour is too thin for aim
to matter.

**Water** (`keep_dry` in `moves.rs`): before it steers, a bot follows the curve it would drive until it could stand still.
If that ends in deep water, it brakes and swings the way that stays dry longest. On the brink it first rolls back, then
turns. Paths keep 1.2 m further from deep water than from walls. On a harbour map that is gone since, 1 bot drowned in 28 battles instead of 17 in 24.
`cargo run -p tanks-sim --example falls -- <map>` shows what bots did before they fell in.
