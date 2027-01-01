# Workbench

```sh
python tools/run_workbench.py --open     # --port N for another port
```

It listens on this computer only and needs nothing but Python and a browser.

- **Tanks**: every tank by tier and class. A tank has pages for stats, guns,
  armour and battles. The marks above a slider are the other tanks of its tier.
- **Armour**: click a plate, type its thickness, choose base or spaced. A shell
  through base armour hurts the tank, spaced armour only slows it. "Against a gun"
  adds up all layers behind the point and shows what a gun pierces from where you
  look. Plates cannot be moved, since they have to match
  the model; the tank can only be resized as a whole.
- **Guns**: the main gun takes one to three shells. Another type of gun brings the
  calibre, shells and firing of the balance rules with it; the model stays.
  A second cannon has its own shells; in battle it loads the kind the main gun loads,
  if it has that kind, otherwise its first.
- **Auto balance**: the rules set the stats again (`balance.rebalance`). Each stat can
  be balanced, kept (the others make up for it) or ignored (it stays, and the others
  are set as if the rules had balanced it). It only fills in changes; saving is yours.
- **Special**: the tick beside the class. Special tanks stand in a column of their own and play
  only where the match rules allow them. Class and stats stay; the list is
  `assets/tanks/special.json`.
- **Tier**: beside the class. The id keeps the tier the tank began in.
- **Tech tree**: a tab for each nation, and one with all of them. The nation stands over each
  line; choose another there, or a new one, and the line moves. Drag a tank into another line; if one stands there, they change places.
  Held over a tab, it goes along to that nation. "Link tanks"
  links two tanks or cuts their link. Ctrl+Z undoes, and the page lists what is not saved yet.
  The row is the tank's tier. A line has room for one tank a tier; all others stand
  apart. Saved in `assets/tanks/tree.json`.
- **Compare**: a tier as a table to edit in.
- **Battles**, **Maps**, **Tools**: results, names and descriptions, checks. "Archive
  records" moves the results so far to `records/archive/`.

- **Log**: every change with its time: not saved yet, saved, or refused and why. "Bring
  back" puts it on the page again. A red line on top says when the workbench or the
  page has to be started anew, because one is older than the other.

Changes wait in the bar below until they are saved. Ctrl+S saves, Ctrl+Z and
Ctrl+Y go back and forth, `/` finds a tank, `[` and `]` go through the tier. The
game reads the files when it starts.

## How it saves

`core.save_changes` takes `{tank: {path: value}}`, checks that the game can read
every value and writes the files in `assets/tanks`, with the old ones in
`records/workbench-backups/`. It also notes each change in `tools/edits.json` as
`[what the rules say, what you want]`. `tools/balance.py` and
`tools/sprocket/export.py` put these back in (`tools/edits.py`) when they write a
tank anew. A new size is not noted there: an export brings the old one back.

The log is `records/workbench.log`, a line of JSON for each change with all its data. The
page also keeps the last 60 changes in the browser, for when the program does not run.

`server.py` is the HTTP side and starts the tools, `core.py` handles the files,
`scale.py` resizes models, `static/` is the page with a copy of three.js (MIT).

```sh
cd tools && python -m unittest workbench.test_core
```
