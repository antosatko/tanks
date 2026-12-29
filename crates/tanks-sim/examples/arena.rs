//! Lets bots fight on the real maps with the real tanks and reports how it
//! went: `cargo run -p tanks-sim --example arena -- [battles per map] [tier] [easy|normal|hard] [mixed] [map] [with=<tank>,<tank>] [versus]`.
//! Every battle is saved in `records/arena.jsonl`, to compare tanks with
//! `tools/records.py`. With `mixed` each side draws its own tanks. `with=` puts
//! those tanks on both sides. With `versus` one side's bots, each side in turn, do
//! without tactics. Run it after
//! changing maps, tanks, bots or rules.

use std::{collections::BTreeMap, sync::Mutex, time::Instant};

use glam::Vec3;
use tanks_core::{Assets, BotSkill, Class, Rules};
use tanks_sim::{Battle, DT, Entry, Event, Hit, Reason, Vehicle, Winner, geom::Dice, record};

/// Leaves the rest of the computer to whoever is using it.
const THREADS: usize = 4;

#[derive(Default)]
struct Tally {
    battles: u32,
    wins: [u32; 2],
    by_base: u32,
    seconds: f32,
    fired: u32,
    pierced: u32,
    failed: u32,
    reasons: BTreeMap<String, u32>,
    /// Where tanks wanted to drive and could not, for at least 8 s.
    stuck: Vec<String>,
    step_ms: f32,
    worst_ms: f32,
    /// Whether the side with tactics won.
    clever: Option<bool>,
    versus: [u32; 2],
    /// Without and with tactics: seconds in an enemy's sight, and those of them
    /// with half the hull or more behind something.
    sight: [[f32; 2]; 2],
    /// By side, for the classes that live by it: seconds with an enemy in view range and nothing solid between,
    /// and those of them without being spotted.
    unseen: [[f32; 2]; 2],
    /// Seconds that living bots spent on each thing, by class, side and what it was.
    doing: BTreeMap<(String, bool, String), f32>,
    /// Seconds until the first tank was hurt.
    contact: f32,
}

fn main() {
    let mut args = std::env::args()
        .skip(1)
        .filter_map(|a| a.parse::<u64>().ok());
    let (count, tier) = (args.next().unwrap_or(4), args.next().unwrap_or(0) as u8);
    let skill = match std::env::args().nth(3).as_deref() {
        Some("easy") => BotSkill::Easy,
        Some("hard") => BotSkill::Hard,
        _ => BotSkill::Normal,
    };
    let mixed = std::env::args().any(|a| a == "mixed");
    let assets = Assets::load(Assets::folder()).unwrap_or_else(|e| panic!("{e}"));
    // A map's name among the arguments leaves out the others.
    let named = assets
        .maps
        .iter()
        .any(|m| std::env::args().any(|a| a == *m));
    let maps = assets
        .maps
        .iter()
        .filter(|m| !named || std::env::args().any(|a| a == **m));
    let jobs: Vec<(String, u64)> = maps
        .flat_map(|m| (0..count).map(move |s| (m.clone(), s)))
        .collect();
    let jobs = Mutex::new(jobs);
    let tallies = Mutex::new(BTreeMap::<String, Tally>::new());
    std::thread::scope(|scope| {
        for _ in 0..THREADS {
            scope.spawn(|| {
                loop {
                    let Some((map, seed)) = jobs.lock().unwrap().pop() else {
                        break;
                    };
                    fight(&assets, &map, seed, tier, skill, mixed, &tallies);
                }
            });
        }
    });
    for (map, t) in tallies.into_inner().unwrap() {
        let n = t.battles as f32;
        println!(
            "{map}: {} : {} wins of {}, {} by capture, {:.0} s on average\n  \
             {:.0} shots a battle, {:.0}% of hits on armour pierce; kills {:?}\n  \
             {:.2} ms a step, {:.1} at worst",
            t.wins[0],
            t.wins[1],
            t.battles,
            t.by_base,
            t.seconds / n,
            t.fired as f32 / n,
            100.0 * t.pierced as f32 / (t.pierced + t.failed).max(1) as f32,
            t.reasons,
            t.step_ms / n,
            t.worst_ms,
        );
        if t.versus != [0, 0] {
            println!("  with tactics {}, without {}", t.versus[1], t.versus[0]);
            let share = t.sight.map(|s| 100.0 * s[1] / s[0].max(1.0));
            println!(
                "  hull hidden while in sight: with {:.0}%, without {:.0}%",
                share[1], share[0]
            );
        }
        let share = t.unseen.map(|s| 100.0 * s[1] / s[0].max(1.0));
        println!(
            "  light tanks, destroyers and artillery not spotted while in view: {:.0}% : {:.0}%",
            share[0], share[1]
        );
        println!("  first damage after {:.0} s", t.contact / n);
        for side in [false, true] {
            for class in ["Light", "Medium", "Heavy", "Td", "Spg"] {
                let of = t.doing.iter().filter(|(k, _)| k.0 == class && k.1 == side);
                let sum: f32 = of.clone().map(|(_, s)| s).sum();
                if sum > 0.0 {
                    let parts: Vec<_> = of
                        .map(|(k, s)| format!("{} {:.0}%", k.2, 100.0 * s / sum))
                        .collect();
                    println!(
                        "  {}{class}: {}",
                        if side { "plain " } else { "" },
                        parts.join(", ")
                    );
                }
            }
        }
        for s in &t.stuck {
            println!("  stuck: {s}");
        }
    }
}

/// Whether the nearest enemy that sees a tank sees less than half its hull. None
/// if no enemy sees it.
fn hull_down(b: &Battle, v: &Vehicle) -> Option<bool> {
    let foes = b.vehicles.iter().filter(|e| e.alive() && e.team != v.team);
    let eyes = foes.map(|e| Vec3::from(e.places.guns[0].translation));
    let eyes = eyes.filter(|e| e.distance(v.body.pos) < 350.0 && b.ground.clear(*e, v.eye()));
    let eye = eyes.min_by(|p, q| p.distance(v.body.pos).total_cmp(&q.distance(v.body.pos)))?;
    let (low, high) = (v.tank.shape.bounds.min, v.tank.shape.bounds.max);
    let spots = [low.x, 0.0, high.x]
        .into_iter()
        .flat_map(|x| [low.z, 0.0, high.z].map(|z| (x, z)));
    let seen = spots.filter(|(x, z)| {
        b.ground.clear(
            eye,
            v.places
                .hull
                .transform_point3(Vec3::new(*x * 0.9, high.y * 0.35, *z * 0.8)),
        )
    });
    Some(seen.count() < 5)
}

#[allow(clippy::too_many_arguments)]
fn fight(
    assets: &Assets,
    map: &str,
    seed: u64,
    tier: u8,
    bot_skill: BotSkill,
    mixed: bool,
    tallies: &Mutex<BTreeMap<String, Tally>>,
) {
    let number = seed;
    let def = assets.map(map).unwrap_or_else(|e| panic!("{e}"));
    // Other battles each time, if they are to add up.
    let day = std::time::UNIX_EPOCH.elapsed().map_or(0, |d| d.as_secs());
    let seed = if mixed {
        seed * 977 + map.len() as u64 * 31 + day
    } else {
        seed
    };
    let mut dice = Dice::new(seed + 1);
    let tier = match (tier, mixed) {
        (0, true) => 1 + dice.below(10) as u8,
        (0, false) => 2 + dice.below(8) as u8,
        (tier, _) => tier,
    };
    let rules = Rules {
        countdown: 0,
        bot_skill,
        ..Rules::default()
    };
    let allowed: Vec<_> = assets
        .tanks
        .iter()
        .filter(|t| rules.tiers(tier).contains(&t.shape.tier))
        .collect();
    // Unless mixed, both sides get the same tanks, so that the map alone decides.
    let with = std::env::args().find_map(|a| a.strip_prefix("with=").map(str::to_string));
    let with = with.unwrap_or_default();
    let with: Vec<_> = with.split(',').filter_map(|id| assets.tank(id)).collect();
    let entries = (0..7).flat_map(|i| {
        let mut draw = || allowed[dice.below(allowed.len())];
        let first = draw();
        let second = if mixed { draw() } else { first };
        let tanks = with.get(i).map_or([first, second], |t| [*t, *t]);
        [0, 1].map(|team| Entry {
            name: format!("{} {}{i}", tanks[team].shape.id, ["a", "b"][team]),
            team: team as u8,
            tank: tanks[team].clone(),
            bot: true,
        })
    });
    let mut b = Battle::new(def, rules.clone(), entries.collect(), seed);
    let plain = std::env::args()
        .any(|a| a == "versus")
        .then_some((number % 2) as u8);
    if let Some(team) = plain {
        b.plain_bots(team, seed);
    }
    let mut t = Tally {
        battles: 1,
        ..Tally::default()
    };
    let mut still = vec![0.0f32; b.vehicles.len()];
    // Machine guns would drown the numbers of the guns that matter.
    let mut cannon = std::collections::HashSet::new();
    let begun = Instant::now();
    while b.winner.is_none() && b.time < 1000.0 {
        let step = Instant::now();
        b.step(DT);
        t.worst_ms = t.worst_ms.max(step.elapsed().as_secs_f32() * 1000.0);
        for e in b.take_events() {
            match e {
                Event::Fired { caliber, shell, .. } if caliber >= 20.0 => {
                    t.fired += 1;
                    cannon.insert(shell);
                }
                Event::Impact { shell, .. } if !cannon.contains(&shell) => {}
                Event::Impact {
                    hit: Hit::Pierced, ..
                } => t.pierced += 1,
                Event::Impact { tank: Some(_), .. } => t.failed += 1,
                Event::Killed { tank, reason, .. } => {
                    *t.reasons.entry(format!("{reason:?}")).or_default() += 1;
                    if reason == Reason::Water {
                        let (i, v) = (tank as usize, &b.vehicles[tank as usize]);
                        let (p, how) = (v.body.pos, b.bot_state(i));
                        t.stuck.push(format!(
                            "{} drowned at {:.0}, {:.0} after {:.0} s, tier {tier}, seed {seed}, {how}",
                            v.name, p.x, p.z, b.time
                        ));
                    }
                }
                _ => {}
            }
        }
        if let Some(plain) = plain
            && (b.time / DT) as u32 % 15 == 0
        {
            for v in b.vehicles.iter().filter(|v| v.alive()) {
                if let Some(hidden) = hull_down(&b, v) {
                    let sum = &mut t.sight[(v.team != plain) as usize];
                    sum[0] += 0.5;
                    sum[1] += if hidden { 0.5 } else { 0.0 };
                }
            }
        }
        if t.contact == 0.0 && b.vehicles.iter().any(|v| v.damage_done > 0.0) {
            t.contact = b.time;
        }
        if (b.time / DT) as u32 % 30 == 0 {
            for (i, v) in b.vehicles.iter().enumerate().filter(|(_, v)| v.alive()) {
                let state = b.bot_state(i);
                let goal = state.split([',', '(']).next().unwrap_or_default();
                let what = match (goal, state.contains("target None")) {
                    ("Wait", true) => "stands idle",
                    ("Wait", false) => "stands fighting",
                    ("Cover", _) => "hides",
                    ("Post", true) => "to a lookout",
                    ("Post", false) => "to a place to fight",
                    (_, true) => "drives on",
                    (_, false) => "attacks",
                };
                let key = (
                    format!("{:?}", v.tank.stats.class),
                    plain == Some(v.team),
                    what.to_string(),
                );
                *t.doing.entry(key).or_default() += 1.0;
            }
            for v in b.vehicles.iter().filter(|v| v.alive()) {
                let near = b.vehicles.iter().filter(|e| {
                    e.alive()
                        && e.team != v.team
                        && e.body.pos.distance(v.body.pos) < e.view_range()
                });
                if near.into_iter().any(|e| b.ground.clear(e.eye(), v.eye())) {
                    let patient =
                        matches!(v.tank.stats.class, Class::Light | Class::Td | Class::Spg);
                    if !patient {
                        continue;
                    }
                    let sum = &mut t.unseen[v.team as usize];
                    sum[0] += 1.0;
                    sum[1] += if v.seen <= 0.0 { 1.0 } else { 0.0 };
                }
            }
        }
        for (s, v) in still.iter_mut().zip(&b.vehicles) {
            let wants = v.alive() && v.input.throttle.abs() > 0.3 && v.health().tracks;
            let wants = wants && v.health().engine > 0.0;
            *s = if wants && v.body.speed.abs() < 0.3 {
                *s + DT
            } else {
                0.0
            };
            if *s >= 8.0 {
                let p = v.body.pos;
                t.stuck.push(format!(
                    "{} at {:.0}, {:.0} after {:.0} s, seed {seed}",
                    v.name, p.x, p.z, b.time
                ));
                *s = -60.0;
            }
        }
    }
    t.step_ms = begun.elapsed().as_secs_f32() * 1000.0 / (b.time / DT);
    t.seconds = b.time;
    match b.winner {
        Some(Winner::Team(w)) => {
            t.wins[w as usize] += 1;
            t.clever = plain.map(|p| p != w);
        }
        _ => {
            t.stuck.push(format!("no winner, tier {tier}, seed {seed}"));
            for (i, v) in b.vehicles.iter().enumerate().filter(|(_, v)| v.alive()) {
                let p = v.body.pos;
                t.stuck.push(format!(
                    "  {} at {:.0}, {:.0}: {:.0} HP, {} rounds, throttle {}, modules {:?}, bot {}",
                    v.name,
                    p.x,
                    p.z,
                    v.hp,
                    v.guns[0].ammo,
                    v.input.throttle,
                    v.modules.iter().map(|m| m.shape()).collect::<Vec<_>>(),
                    b.bot_state(i),
                ));
            }
        }
    }
    let folder = std::path::Path::new("records");
    record::save(&b, map, tier, folder, "arena").expect("records/ can be written");
    t.by_base = b.capture.iter().any(|c| *c >= 100.0) as u32;

    let mut all = tallies.lock().unwrap();
    let sum = all.entry(map.to_string()).or_default();
    sum.battles += 1;
    (sum.wins[0], sum.wins[1]) = (sum.wins[0] + t.wins[0], sum.wins[1] + t.wins[1]);
    if let Some(won) = t.clever {
        sum.versus[won as usize] += 1;
    }
    for (all, one) in sum
        .unseen
        .iter_mut()
        .flatten()
        .zip(t.unseen.iter().flatten())
    {
        *all += one;
    }
    for (all, one) in sum.sight.iter_mut().flatten().zip(t.sight.iter().flatten()) {
        *all += one;
    }
    sum.by_base += t.by_base;
    sum.contact += t.contact;
    for (key, s) in t.doing {
        *sum.doing.entry(key).or_default() += s;
    }
    sum.seconds += t.seconds;
    (sum.fired, sum.pierced, sum.failed) = (
        sum.fired + t.fired,
        sum.pierced + t.pierced,
        sum.failed + t.failed,
    );
    for (reason, n) in t.reasons {
        *sum.reasons.entry(reason).or_default() += n;
    }
    sum.stuck.extend(t.stuck);
    sum.step_ms += t.step_ms;
    sum.worst_ms = sum.worst_ms.max(t.worst_ms);
}
