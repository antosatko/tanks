"""Tables of how each tank does in battle, for balancing.

The game, the dedicated server and `arena ... mixed` add every battle to
`records/*.jsonl`. This reads them all and prints a table per tier.

Usage: python tools/records.py [--players | --bots] [--tier N] [--source game]
       [--all-versions] [--csv table.csv] [more files or folders ...]

Only battles with a tank's newest stats and armour count, unless --all-versions.

- Impact: damage done, as a multiple of what tanks of its tier usually do in
  battles of that tier. 1.00 is average.
- Win: share of battles won, against 50 % for its tier in such battles. Both
  say how far chance alone may have moved them.
- Pierce: hits of its main gun that went through. Holed: hits on it that did.
- Lived: share of the battle it was alive.
- Verdict: only given where chance is an unlikely reason.
"""

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Where the game saves when started from here, and the packed copy by itself.
FOLDERS = ROOT / "records", ROOT / "target/lan/Tanks/records"
FEW = 20  # Battles below which nothing is said of a tank.


def lines(paths):
    for path in paths:
        for file in sorted(path.glob("*.jsonl")) if path.is_dir() else [path]:
            for n, text in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
                try:
                    yield json.loads(text)
                except json.JSONDecodeError:
                    print(f"{file} line {n} is broken and left out", file=sys.stderr)


def gather(battles, args):
    newest = {}
    for b in battles:
        for t in b["tanks"]:
            if b["when"] >= newest.get(t["id"], (0, ""))[0]:
                newest[t["id"]] = b["when"], t["version"]
    # What is usual: by the tank's tier and the battle's.
    usual = defaultdict(lambda: [0, 0.0, 0, 0.0])
    for b in battles:
        for t in b["tanks"]:
            t["won"] = None if not b["finished"] else 0.5 if b["winner"] is None else float(b["winner"] == t["team"])
            if b["finished"] or not t["alive"]:
                u = usual[t["tier"], b["tier"]]
                u[0], u[1] = u[0] + 1, u[1] + t["damage"]
                if t["won"] is not None:
                    u[2], u[3] = u[2] + 1, u[3] + t["won"]
    found, used = defaultdict(list), 0
    for b in battles:
        if args.source and b["source"] != args.source:
            continue
        used += 1
        for t in b["tanks"]:
            if args.tier and t["tier"] != args.tier:
                continue
            if not args.all_versions and t["version"] != newest[t["id"]][1]:
                continue
            if (args.players and t["driver"] != "player") or (args.bots and t["driver"] != "bot"):
                continue
            # Of a battle that broke off, only the tanks already destroyed are done.
            if not b["finished"] and t["alive"]:
                continue
            n, damage, m, wins = usual[t["tier"], b["tier"]]
            t["impact"] = t["damage"] * n / damage if damage else 1.0
            if t["won"] is not None:
                t["won"] += 0.5 - wins / m
            t["share"] = min(t["lived"] / max(b["seconds"], 1), 1)
            found[t["id"]].append(t)
    return found, used


def spread(values):
    """The mean, and how far off it may be by chance (95 %)."""
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return mean, math.inf
    return mean, 1.96 * math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1) / n)


def row(name, runs):
    total = lambda key: sum(r[key] for r in runs)  # noqa: E731
    part = lambda a, b: total(a) / total(b) if total(b) else None  # noqa: E731
    impact, off = spread([r["impact"] for r in runs])
    wins = [r["won"] for r in runs if r["won"] is not None]
    win, doubt = spread(wins) if wins else (None, math.inf)
    verdict = ""
    if len(runs) >= FEW:
        up, down = impact - off > 1.15, impact + off < 0.85
        wins_up, wins_down = len(wins) >= FEW and win - doubt > 0.5, len(wins) >= FEW and win + doubt < 0.5
        verdict = "TOO STRONG" if up and wins_up else "TOO WEAK" if down and wins_down else "strong" if up or wins_up else "weak" if down or wins_down else ""
        if (up and wins_down) or (down and wins_up):
            verdict = "mixed"
    return {
        "tank": name, "tier": runs[0]["tier"], "battles": len(runs), "impact": impact, "impact_off": off, "win": win, "win_off": doubt,
        "damage": total("damage") / len(runs), "kills": total("kills") / len(runs), "pierce": part("pierced", "hits"),
        "hit": part("hits", "shots"), "holed": part("holed", "struck"), "lived": total("share") / len(runs), "verdict": verdict,
    }


def main():
    about = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    who = about.add_mutually_exclusive_group()
    who.add_argument("--players", action="store_true")
    who.add_argument("--bots", action="store_true")
    about.add_argument("--tier", type=int)
    about.add_argument("--source", choices=("game", "server", "arena"))
    about.add_argument("--all-versions", action="store_true")
    about.add_argument("--csv", type=Path)
    about.add_argument("paths", nargs="*", type=Path)
    args = about.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    battles = list(lines(args.paths or [p for p in FOLDERS if p.is_dir()]))
    found, used = gather(battles, args)
    if not found:
        sys.exit("No battles recorded yet that fit. Play one, or run: cargo run -p tanks-sim --example arena -- 20 0 normal mixed")
    names = {}
    for id_ in found:
        file = ROOT / f"assets/tanks/{id_}.json"
        names[id_] = json.loads(file.read_text(encoding="utf-8"))["name"] if file.exists() else id_
    rows = sorted((row(names[i], runs) for i, runs in found.items()), key=lambda r: (r["tier"], -r["impact"]))
    percent = lambda v: "-" if v is None else f"{v:.0%}"  # noqa: E731
    print(f"{used} battles")
    tier = None
    for r in rows:
        if r["tier"] != tier:
            tier = r["tier"]
            print(f"\nTier {tier:<25} battles  impact        win         damage kills  hit pierce holed lived")
        win = "-" if r["win"] is None else f"{r['win']:.0%} ±{min(r['win_off'], 1):.0%}"
        print(f"  {r['tank']:<28} {r['battles']:>6}  {r['impact']:.2f} ±{min(r['impact_off'], 9.99):.2f}  {win:<10} {r['damage']:>6.0f} {r['kills']:>5.2f} {percent(r['hit']):>4} {percent(r['pierce']):>5} {percent(r['holed']):>5} {percent(r['lived']):>5}  {r['verdict']}")
    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8-sig") as file:
            table = csv.DictWriter(file, rows[0])
            table.writeheader()
            table.writerows(rows)
        print(f"\nSaved {args.csv}")


if __name__ == "__main__":
    main()
