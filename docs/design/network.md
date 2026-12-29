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
