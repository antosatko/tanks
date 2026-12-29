//! How bots end up in deep water: what each did in the seconds before it fell.
//!
//! `cargo run -p tanks-sim --example falls -- <map> [battles] [brief]`

use std::{
    collections::{BTreeMap, VecDeque},
    sync::{
        Mutex,
        atomic::{AtomicUsize, Ordering},
    },
};

use tanks_core::{Assets, Rules};
use tanks_sim::{Battle, DT, Entry, Event, Reason, geom::Dice, nav::DEEP};

const THREADS: usize = 4;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let id = args.first().cloned().unwrap_or_else(|| "pristav".into());
    let count: usize = args.get(1).and_then(|n| n.parse().ok()).unwrap_or(24);
    let brief = args.iter().any(|a| a == "brief");
    let root = std::env::var("TANKS_ASSETS")
        .unwrap_or_else(|_| concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets").into());
    let assets = Assets::load(root).unwrap();
    let (next, all) = (AtomicUsize::new(0), Mutex::new((0, 0, BTreeMap::new())));
    std::thread::scope(|s| {
        for _ in 0..THREADS {
            s.spawn(|| {
                loop {
                    let n = next.fetch_add(1, Ordering::Relaxed);
                    if n >= count {
                        return;
                    }
                    let tier = 2 + (n % 8) as u8;
                    let mut dice = Dice::new(n as u64 + 5);
                    let near = |t: u8| t.abs_diff(tier) <= 1;
                    let tanks = assets.tanks.iter();
                    let tanks = tanks.filter(|t| near(t.shape.tier) && !t.special);
                    let tanks: Vec<_> = tanks.collect();
                    let entries = (0..14)
                        .map(|i| Entry {
                            name: String::new(),
                            team: (i % 2) as u8,
                            tank: tanks[dice.below(tanks.len())].clone(),
                            bot: true,
                        })
                        .collect();
                    let rules = Rules { countdown: 0, ..Rules::default() };
                    let mut b = Battle::new(assets.map(&id).unwrap(), rules, entries, n as u64);
                    let mut past = vec![VecDeque::new(); 14];
                    let mut wet = [false; 14];
                    while b.winner.is_none() && b.time < 900.0 {
                        b.step(DT);
                        let drowned = b.take_events().iter().filter(|e| {
                            matches!(e, Event::Killed { reason: Reason::Water, .. })
                        }).count();
                        all.lock().unwrap().1 += drowned;
                        for i in 0..b.vehicles.len() {
                            let v = &b.vehicles[i];
                            if !v.alive() {
                                continue;
                            }
                            let at = v.body.flat();
                            let deep = b.ground.depth(at) > DEEP;
                            if (b.time / DT).round() as u32 % 6 == 0 || deep && !wet[i] {
                                let by = b.vehicles.iter().enumerate().filter(|(j, _)| *j != i);
                                let by = by.map(|(_, o)| o.body.flat().distance(at)).fold(99.0, f32::min);
                                let state = b.bot_state(i);
                                past[i].push_back(format!(
                                    "  {:6.1} at {:6.1} {:6.1} yaw {:5.2} v {:5.1} gas {:4.1} turn {:4.1} other {:4.1} air {} {}",
                                    b.time, at.x, at.y, v.body.yaw, v.body.speed, v.input.throttle, v.input.turn, by,
                                    v.body.pos.y - b.ground.height(at) > 0.3,
                                    &state[..state.len().min(200)]
                                ));
                                if past[i].len() > 18 {
                                    past[i].pop_front();
                                }
                            }
                            if deep && !wet[i] {
                                let mut all = all.lock().unwrap();
                                all.0 += 1;
                                let state = b.bot_state(i);
                                let goal = state.split(", ").nth(2).unwrap_or("").split('(').next().unwrap().to_string();
                                *all.2.entry(goal).or_insert(0) += 1;
                                if !brief {
                                    println!("{} battle {n}", v.tank.shape.id);
                                    past[i].iter().for_each(|l| println!("{l}"));
                                }
                            }
                            wet[i] = deep;
                        }
                    }
                }
            });
        }
    });
    let all = all.into_inner().unwrap();
    println!(
        "{id}: {} falls and {} drowned in {count} battles; {:?}",
        all.0, all.1, all.2
    );
}
