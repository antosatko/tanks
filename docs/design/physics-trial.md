# A physics engine for the tanks? A trial with Rapier

`trials/physics` drives the game's tanks over its maps with Rapier 0.36 (Apache-2.0, needs no game engine): a rigid
hull on 12 sprung wheels, two steps per tick. It is no part of the game. Run it with `cargo run --release -- chmelnice`
in that folder. Figures are from one computer, Chmelnice, 90 s of driving; Hradby gave much the same.

| | As it is | Rapier |
|---|---|---|
| Driving, 14 tanks, a tick | 0.006 ms | 0.24 ms (99% below 0.5) |
| Driving, 30 tanks, a tick | 0.02 ms | 0.9 ms on Chmelnice, 0.5 on Hradby; one tick of 26 |
| 20 / 100 loose things as well | cannot | +0.3 / +2 ms |
| Motion of one tank in a snapshot | 14 B | 20 B |
| Own tank's exact motion | 40 B | 52 B |
| Loose things in a snapshot | none | 18 B for each that moves: up to 350 B for 20, 1760 B for 100 |
| Client: repeating its inputs, 200 ms late | 0.006 ms | 0.25 ms |
| Client off by, 200 ms late | mean 0.005 m, 99% 0.11, most 0.44 | mean 0.010 m, 99% 0.09, most 2.2 |

A whole server tick with 14 bots takes 0.8 ms on average and up to 25 ms, of the 33 there are; bots and sight, not
driving, take that time. A snapshot with 14 tanks in sight has about 440 B, 13 kB/s a player; Rapier adds about 100 B.

Limits: the trial's tanks were steered along the routes, the ones as it is in the prediction rows by bots in battle,
so those rows compare roughly. The trial's driving is not tuned: tanks got 75% as far and one of 30 turned over. The
same inputs gave the same result twice on one computer; other computers were not tried.

## What follows

- Time and traffic do not speak against it for tanks alone. Loose things that all players see alike do: a hundred
  of them would quadruple the traffic.
- The price is the work: every tank's handling anew, bots' path finding, ramming, what to do with a tank on its roof.
- What an engine shows best, such as fences, wagons and turrets thrown about, decides nothing in a battle. A client can
  work that out alone, at no traffic. **Recommended: Rapier in the client for such things only; the server's driving
  stays without an engine.** Its own springs came after this trial: see "Driving on springs" in `combat.md`.
