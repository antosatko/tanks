//! Where bots are on a map and what it brings them, by the route they are nearest to.
//!
//! Every line-up plays twice with the sides swapped, so that the luck of the draw does not
//! look like an unfair map.
//!
//! `cargo run -p tanks-sim --example where -- <map> [battles]`

use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};

use glam::Vec2;
use tanks_core::{Assets, Rules};
use tanks_sim::{Battle, DT, Entry, Event, battle::Winner, geom::Dice, vehicle::Vehicle};

const THREADS: usize = 4;

/// Seconds there, damage done from there, damage taken, tanks lost there, and damage
/// taken from enemies that nobody saw.
type Row = [f32; 5];

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let id = args.first().cloned().unwrap_or_else(|| "vylov".into());
    let count: usize = args.get(1).and_then(|n| n.parse().ok()).unwrap_or(24);
    let root = std::env::var("TANKS_ASSETS")
        .unwrap_or_else(|_| concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets").into());
    let assets = Assets::load(root).unwrap();
    let map = assets.map(&id).unwrap();
    let routes: Vec<(String, Vec<Vec2>)> = map
        .routes
        .iter()
        .map(|r| (r.name.clone(), r.points.clone()))
        .collect();
    let bases = [map.teams[0].base.pos, map.teams[1].base.pos];
    // Near the bases all routes are the same.
    let lane = |at: Vec2| -> usize {
        if bases.iter().any(|b| b.distance(at) < 130.0) {
            return routes.len();
        }
        let far = |r: &(String, Vec<Vec2>)| {
            r.1.windows(2)
                .map(|w| {
                    let t = ((at - w[0]).dot(w[1] - w[0]) / w[0].distance_squared(w[1]).max(0.01))
                        .clamp(0.0, 1.0);
                    w[0].lerp(w[1], t).distance(at)
                })
                .fold(f32::MAX, f32::min)
        };
        (0..routes.len())
            .min_by(|a, b| far(&routes[*a]).total_cmp(&far(&routes[*b])))
            .unwrap()
    };
    // The first team's rows, then the second's.
    let lanes = routes.len() + 1;
    let total = Mutex::new((
        vec![Row::default(); 2 * lanes],
        0.0f32,
        [0u32; 2],
        [0.0f32; 4],
    ));
    let next = AtomicUsize::new(0);
    std::thread::scope(|scope| {
        for _ in 0..THREADS {
            scope.spawn(|| {
                loop {
                    let n = next.fetch_add(1, Ordering::Relaxed);
                    if n >= count {
                        return;
                    }
                    let mut dice = Dice::new((n / 2) as u64 * 7919 + 5);
                    let tier = 1 + (n / 2 % 10) as u8;
                    let rules = Rules {
                        countdown: 0,
                        ..Rules::default()
                    };
                    let allowed: Vec<_> = assets
                        .tanks
                        .iter()
                        .filter(|t| rules.tiers(tier).contains(&t.shape.tier))
                        .collect();
                    let entries = (0..14).map(|i| Entry {
                        name: String::new(),
                        team: ((i + n) % 2) as u8,
                        tank: allowed[dice.below(allowed.len())].clone(),
                        bot: true,
                    });
                    let mut b =
                        Battle::new(assets.map(&id).unwrap(), rules, entries.collect(), n as u64);
                    let mut rows = vec![Row::default(); 2 * lanes];
                    let mut before: Vec<(f32, f32)> =
                        b.vehicles.iter().map(|v| (v.hp, 0.0)).collect();
                    let mut tick = 0;
                    let mut spread = [0.0f32; 4];
                    while b.winner.is_none() && b.time < 900.0 {
                        b.step(DT);
                        for e in b.take_events() {
                            if let Event::Damage {
                                tank, by, amount, ..
                            } = e
                            {
                                let v = &b.vehicles[tank as usize];
                                if b.vehicles[by as usize].team != v.team
                                    && !b.known(by as usize, v.team)
                                {
                                    rows[v.team as usize * lanes + lane(v.body.flat())][4] +=
                                        amount / v.tank.stats.hp as f32;
                                }
                            }
                        }
                        tick += 1;
                        if tick % 15 != 0 {
                            continue;
                        }
                        // How a team spreads once it is out of its base.
                        if tick == 45 * 30 || tick == 75 * 30 {
                            for team in 0..2 {
                                let of = |v: &&Vehicle| v.team == team && v.alive();
                                let at: Vec<Vec2> = b
                                    .vehicles
                                    .iter()
                                    .filter(of)
                                    .map(|v| v.body.flat())
                                    .collect();
                                if at.is_empty() {
                                    continue;
                                }
                                let near =
                                    |p: &Vec2| at.iter().filter(|q| q.distance(*p) < 90.0).count();
                                let mut used: Vec<usize> = at
                                    .iter()
                                    .map(|p| lane(*p))
                                    .filter(|l| *l < routes.len())
                                    .collect();
                                used.sort_unstable();
                                used.dedup();
                                let all = at.len() as f32;
                                spread[0] += 1.0;
                                spread[1] += used.len() as f32;
                                spread[2] += at.iter().map(near).max().unwrap_or(0) as f32 / all;
                                spread[3] +=
                                    at.iter().filter(|p| near(p) == 1).count() as f32 / all;
                            }
                        }
                        for (v, old) in b.vehicles.iter().zip(&mut before) {
                            if old.0 <= 0.0 {
                                continue;
                            }
                            let row = &mut rows[v.team as usize * lanes + lane(v.body.flat())];
                            row[0] += 0.5;
                            row[1] += (v.damage_done - old.1) / v.tank.stats.hp as f32;
                            row[2] += (old.0 - v.hp).max(0.0) / v.tank.stats.hp as f32;
                            row[3] += (v.hp <= 0.0) as u32 as f32;
                            *old = (v.hp, v.damage_done);
                        }
                    }
                    let mut total = total.lock().unwrap();
                    total.1 += b.time;
                    for (sum, s) in total.3.iter_mut().zip(spread) {
                        *sum += s;
                    }
                    if let Some(Winner::Team(t)) = b.winner {
                        total.2[t as usize] += 1;
                    }
                    for (sum, row) in total.0.iter_mut().zip(rows) {
                        for (s, r) in sum.iter_mut().zip(row) {
                            *s += r;
                        }
                    }
                }
            });
        }
    });
    let (rows, time, wins, spread) = total.into_inner().unwrap();
    let all: f32 = rows.iter().map(|r| r[0]).sum();
    println!(
        "{id}: {count} battles of {:.0} s; team 1 wins {}, team 2 {}; damage in whole tanks per battle",
        time / count as f32,
        wins[0],
        wins[1]
    );
    println!(
        " after 45 and 75 s a team is on {:.1} of {} routes, {:.0}% of it in its largest bunch, {:.0}% alone",
        spread[1] / spread[0].max(1.0),
        routes.len(),
        100.0 * spread[2] / spread[0].max(1.0),
        100.0 * spread[3] / spread[0].max(1.0)
    );
    for (i, row) in rows.iter().enumerate() {
        let name = routes
            .get(i % lanes)
            .map_or("by the bases", |r| r.0.as_str());
        if i % lanes == 0 {
            println!(" team {}", i / lanes + 1);
        }
        println!(
            "  {name:18} {:4.1}% of the time, does {:.2}, takes {:.2} ({:.2} from out of sight), loses {:.2}",
            100.0 * row[0] / all,
            row[1] / count as f32,
            row[2] / count as f32,
            row[4] / count as f32,
            row[3] / count as f32
        );
    }
}
