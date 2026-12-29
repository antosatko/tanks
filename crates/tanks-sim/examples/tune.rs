//! Looks for the best way for bots to use their guesses about unseen enemies (`Hunch`):
//! `cargo run -p tanks-sim --example tune -- [scale] [easy|normal|hard]`.
//! Many settings fight the bots that do not guess, with the same tanks on both sides
//! and each side in turn. The better ones go on to the next round, with more battles.
//! What counts is battles won and little time stood around early on.
//! `tune -- check [battles per map]` only measures the setting the game uses, and
//! `tune -- nests [battles per map]` that against one without places among bushes.
//! Every setting's results are added to `records/bots/tune.jsonl`.

use std::{
    io::Write,
    sync::{
        Mutex,
        atomic::{AtomicUsize, Ordering},
    },
};

use tanks_core::{Assets, BotSkill, Rules};
use tanks_sim::{Battle, DT, Entry, Winner, bots::Hunch, geom::Dice};

/// Leaves the rest of the computer to whoever is using it.
const THREADS: usize = 6;
/// How many settings take part in each round, and battles on each map for each.
const ROUNDS: [(usize, usize); 3] = [(12, 5), (5, 16), (2, 48)];
/// The seconds at the start in which standing around counts as waiting.
const EARLY: f32 = 90.0;
/// Points of the win rate, in percent, that a second of early waiting costs.
const COST: f32 = 0.3;

#[derive(Clone, Copy, Default)]
struct Sum {
    battles: f32,
    won: f32,
    /// The share of all health left that its side had, which tells more than who won.
    left: f32,
    /// Seconds each tank stood early on with no enemy to fight: with guesses, and without.
    wait: [f32; 2],
    /// The share of guesses within 80 m of the tank, and how often that was looked at.
    right: [f32; 2],
    contact: f32,
    /// Tanks hit for the first time, those that drove then, and friends near them: with guesses, and without.
    first: [[f32; 3]; 2],
    /// Which side was hurt first.
    behind: f32,
}

impl Sum {
    fn add(&mut self, o: &Self) {
        self.battles += o.battles;
        self.won += o.won;
        self.left += o.left;
        self.contact += o.contact;
        self.behind += o.behind;
        for k in 0..2 {
            self.wait[k] += o.wait[k];
            self.right[k] += o.right[k];
            for n in 0..3 {
                self.first[k][n] += o.first[k][n];
            }
        }
    }

    fn wins(&self) -> f32 {
        100.0 * self.won / self.battles
    }

    fn score(&self) -> f32 {
        // Half by battles won, half by health left, so that few battles tell more.
        (self.wins() + 100.0 * self.left / self.battles) / 2.0 - COST * self.wait[0] / self.battles
    }

    fn line(&self, h: &Hunch) -> String {
        let n = self.battles;
        let off = 100.0 * (0.25 / n).sqrt();
        format!(
            "reach {:3.0} calm {:.2} fear {:.2} hunt {:.2} stay {:.2} {}{}{} | {:4.0} battles: won {:4.1}% ± {:.1}, health left {:4.1}%, early wait {:4.1} s (old bots {:4.1} s), first hit {:3.0} s, guesses right {:2.0}%, score {:.1}",
            h.reach,
            h.calm,
            h.fear,
            h.hunt,
            h.stay,
            ["-", "heed"][h.heed as usize],
            [" -", " point"][h.point as usize],
            [" -", " look"][h.look as usize],
            n,
            self.wins(),
            off,
            100.0 * self.left / n,
            self.wait[0] / n,
            self.wait[1] / n,
            self.contact / n,
            100.0 * self.right[0] / self.right[1].max(1.0),
            self.score(),
        )
    }
}

fn fight(
    assets: &Assets,
    map: &str,
    seed: u64,
    skill: BotSkill,
    side: usize,
    hunch: Hunch,
    other: Option<Hunch>,
) -> Sum {
    let mut dice = Dice::new(seed + 1);
    let tier = 1 + dice.below(10) as u8;
    let rules = Rules {
        countdown: 0,
        bot_skill: skill,
        ..Rules::default()
    };
    let allowed: Vec<_> = assets
        .tanks
        .iter()
        .filter(|t| rules.tiers(tier).contains(&t.shape.tier))
        .collect();
    let entries = (0..7).flat_map(|i| {
        let tank = allowed[dice.below(allowed.len())];
        [0, 1].map(|team| Entry {
            name: format!("{i}"),
            team,
            tank: tank.clone(),
            bot: true,
        })
    });
    let entries = entries.collect();
    let mut b = Battle::new(
        assets.map(map).unwrap_or_else(|e| panic!("{e}")),
        rules,
        entries,
        seed,
    );
    let mut hunches = [other; 2];
    hunches[side] = Some(hunch);
    b.tune_bots(hunches, seed);
    let mut hurt = vec![false; b.vehicles.len()];
    let mut out = Sum {
        battles: 1.0,
        ..Sum::default()
    };
    while b.winner.is_none() && b.time < 1000.0 {
        b.step(DT);
        b.take_events();
        for i in 0..b.vehicles.len() {
            let v = &b.vehicles[i];
            if !hurt[i] && v.hp < v.tank.stats.hp as f32 {
                hurt[i] = true;
                let k = (v.team as usize != side) as usize;
                if out.first.iter().all(|f| f[0] == 0.0) {
                    out.behind = 1.0 - k as f32;
                }
                let near = b.vehicles.iter().filter(|o| {
                    o.alive() && o.team == v.team && o.body.pos.distance(v.body.pos) < 110.0
                });
                out.first[k][2] += near.count() as f32 - 1.0;
                out.first[k][1] += (v.body.speed.abs() > 1.5) as u32 as f32;
                out.first[k][0] += 1.0;
            }
        }
        let tick = (b.time / DT).round() as u32;
        if tick % 15 == 0 && b.time < EARLY {
            for (i, v) in b.vehicles.iter().enumerate().filter(|(_, v)| v.alive()) {
                if v.body.speed.abs() < 0.5 && b.bot_state(i).contains("target None") {
                    out.wait[(v.team as usize != side) as usize] += 0.5 / 7.0;
                }
            }
        }
        if tick % 150 == 0
            && let Some(share) = b.guessed(side as u8, 80.0)
        {
            out.right[0] += share;
            out.right[1] += 1.0;
        }
        if out.contact == 0.0 && b.vehicles.iter().any(|v| v.damage_done > 0.0) {
            out.contact = b.time;
        }
    }
    out.won = match b.winner {
        Some(Winner::Team(t)) => (t as usize == side) as u32 as f32,
        _ => 0.5,
    };
    let health = |team: usize| -> f32 {
        b.vehicles
            .iter()
            .filter(|v| v.alive() && v.team as usize == team)
            .map(|v| v.hp / v.tank.stats.hp as f32)
            .sum()
    };
    let (mine, theirs) = (health(side), health(1 - side));
    out.left = if mine + theirs > 0.0 {
        mine / (mine + theirs)
    } else {
        0.5
    };
    out
}

/// Lets every setting fight `count` more battles on each map, all of them the same ones.
fn round(
    assets: &Assets,
    skill: BotSkill,
    field: &mut [(Hunch, Sum)],
    count: usize,
    day: u64,
    other: Option<Hunch>,
) {
    let mut jobs = Vec::new();
    for s in 0..count {
        for (m, map) in assets.maps.iter().enumerate() {
            jobs.extend(
                (0..field.len())
                    .map(|k| (k, map, day + (s / 2 * 7919 + m * 104_729) as u64, s % 2)),
            );
        }
    }
    let next = AtomicUsize::new(0);
    let sums = Mutex::new(field);
    std::thread::scope(|scope| {
        for _ in 0..THREADS {
            scope.spawn(|| {
                while let Some((k, map, seed, side)) =
                    jobs.get(next.fetch_add(1, Ordering::Relaxed))
                {
                    let hunch = sums.lock().unwrap()[*k].0;
                    let sum = fight(assets, map, *seed, skill, *side, hunch, other);
                    sums.lock().unwrap()[*k].1.add(&sum);
                }
            });
        }
    });
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let number = args.iter().find_map(|a| a.parse::<f32>().ok());
    let skill = match () {
        _ if args.iter().any(|a| a == "easy") => BotSkill::Easy,
        _ if args.iter().any(|a| a == "hard") => BotSkill::Hard,
        _ => BotSkill::Normal,
    };
    let assets = Assets::load(Assets::folder()).unwrap_or_else(|e| panic!("{e}"));
    let day = std::time::UNIX_EPOCH.elapsed().map_or(0, |d| d.as_secs());
    if args.iter().any(|a| a == "check") {
        let mut field = [(Hunch::default(), Sum::default())];
        round(
            &assets,
            skill,
            &mut field,
            number.unwrap_or(20.0) as usize,
            day,
            None,
        );
        println!("{}", field[0].1.line(&field[0].0));
        return;
    }
    if args.iter().any(|a| a == "nests") {
        let now = Hunch::default();
        let without = Hunch {
            nests: [0, 0],
            ..now
        };
        let ways = [now.nests].map(|nests| Hunch { nests, ..now });
        let mut field = ways.map(|h| (h, Sum::default()));
        let count = number.unwrap_or(10.0) as usize;
        round(&assets, skill, &mut field, count, day, Some(without));
        for (h, sum) in &field {
            println!("{:?} {}", h.nests, sum.line(h));
        }
        return;
    }
    if args.iter().any(|a| a == "parts") {
        // One decision more at a time, on top of what the game uses.
        let now = Hunch::default();
        let parts = [
            ("now", now),
            (
                "spread",
                Hunch {
                    crowd: 0.55,
                    scouts: false,
                    groups: false,
                    ..now
                },
            ),
            (
                "all",
                Hunch {
                    scouts: false,
                    groups: false,
                    ..now
                },
            ),
        ];
        let mut field = parts.map(|p| (p.1, Sum::default()));
        round(
            &assets,
            skill,
            &mut field,
            number.unwrap_or(16.0) as usize,
            day,
            None,
        );
        for ((_, sum), (name, _)) in field.iter().zip(&parts) {
            let [a, b] = sum
                .first
                .map(|f| (100.0 * f[1] / f[0].max(1.0), f[2] / f[0].max(1.0)));
            println!(
                "{name:7} {:4.0} battles: won {:4.1}%, health left {:4.1}%, early wait {:3.1} : {:3.1} s, hurt first {:2.0}%, driving when first hit {:2.0}% : {:2.0}%, friends near {:.1} : {:.1}",
                sum.battles,
                sum.wins(),
                100.0 * sum.left / sum.battles,
                sum.wait[0] / sum.battles,
                sum.wait[1] / sum.battles,
                100.0 * sum.behind / sum.battles,
                a.0,
                b.0,
                a.1,
                b.1
            );
        }
        return;
    }
    let scale = number.unwrap_or(1.0);
    let mut dice = Dice::new(day);
    let mut field = vec![(Hunch::default(), Sum::default())];
    while field.len() < ROUNDS[0].0 {
        let h = Hunch {
            // Near what did best in a wide search and in `tune -- parts`.
            reach: dice.range(220.0, 480.0),
            calm: dice.range(0.15, 1.0),
            fear: dice.range(0.0, 0.15),
            // A third of them never leave their route.
            hunt: if dice.unit() < 0.33 {
                9.0
            } else {
                dice.range(0.3, 1.0)
            },
            stay: dice.range(0.6, 1.2),
            heed: true,
            point: true,
            look: dice.unit() < 0.5,
            ..Hunch::default()
        };
        field.push((h, Sum::default()));
    }
    for (n, (keep, count)) in ROUNDS.into_iter().enumerate() {
        field.truncate(keep);
        // Always even, for each side in turn.
        let count = ((count as f32 * scale / 2.0).round() as usize).max(1) * 2;
        round(
            &assets,
            skill,
            &mut field,
            count,
            day + n as u64 * 1_000_003,
            None,
        );
        field.sort_by(|a, b| b.1.score().total_cmp(&a.1.score()));
        println!("Round {}", n + 1);
        for (h, sum) in &field {
            println!("  {}", sum.line(h));
        }
    }
    std::fs::create_dir_all("records/bots").expect("records/ can be written");
    let file = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open("records/bots/tune.jsonl");
    let mut file = file.expect("records/ can be written");
    for (h, s) in &field {
        let line = format!(
            r#"{{"when":{day},"reach":{},"calm":{},"fear":{},"hunt":{},"stay":{},"heed":{},"point":{},"look":{},"battles":{},"won":{},"wait":{}}}"#,
            h.reach,
            h.calm,
            h.fear,
            h.hunt,
            h.stay,
            h.heed,
            h.point,
            h.look,
            s.battles,
            s.won,
            s.wait[0] / s.battles
        );
        writeln!(file, "{line}").expect("records/ can be written");
    }
    println!("Best: {:?}", field[0].0);
}
