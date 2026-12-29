//! How tanks drive on springs and the plain way: every tank on made-up land, then all
//! over the maps along the bots' routes.
//!
//! `cargo run --release -p tanks-sim --example drives [-- <tank>]` tells of one tank only, step by step;
//! `-- battles [count]` lets bots fight on every map, both ways.

use std::{sync::Arc, time::Instant};

use glam::Vec2;
use tanks_core::{Assets, MapDef, Rules, Tank};
use tanks_sim::{
    Battle, DT, Entry, Ground, Input, Vehicle,
    armor::Armor,
    drive::Body,
    geom::{Dice, wrap, yaw_of},
};

fn land(assets: &Assets, shape: impl Fn(f32) -> f32) -> Ground {
    let mut map: MapDef = assets.map(&assets.maps[0]).unwrap();
    let (n, half, cell) = (map.size, map.half(), map.cell);
    for (i, h) in map.heights.iter_mut().enumerate() {
        *h = shape((i / n) as f32 * cell - half);
    }
    (map.water, map.objects) = (None, Vec::new());
    map.kinds.fill(0);
    Ground::new(map)
}

fn vehicle(ground: &Ground, tank: &Arc<Tank>, sprung: bool, z: f32, yaw: f32) -> Vehicle {
    let armor = Arc::new(Armor::new(&tank.shape));
    let at = Vec2::new(0.0, z);
    let mut v = Vehicle::new(
        ground,
        tank.clone(),
        armor,
        String::new(),
        0,
        false,
        at,
        yaw,
    );
    v.sprung = sprung;
    v
}

fn go(v: &mut Vehicle, ground: &Ground, throttle: f32, turn: f32) {
    v.input = Input {
        throttle,
        turn,
        hold: true,
        ..Input::default()
    };
    v.step(ground, DT);
}

/// Top speed, seconds to 80% of it, metres to stop, speed up a slope of 15 degrees, seconds
/// for half a turn, the speed left in a full turn, how far it leans when braking, and how
/// far it creeps in 20 s on a slope.
fn figures(flat: &Ground, hill: &Ground, tank: &Arc<Tank>, sprung: bool) -> [f32; 8] {
    let top = tank.stats.speed / 3.6;
    let mut v = vehicle(flat, tank, sprung, 480.0, 0.0);
    let (mut quick, mut t) = (0.0, 0.0);
    while t < 30.0 {
        go(&mut v, flat, 1.0, 0.0);
        t += DT;
        if v.body.speed < top * 0.8 {
            quick = t;
        }
    }
    let fast = v.body.speed;
    let turning = {
        let mut w = v.clone();
        (0..90).for_each(|_| go(&mut w, flat, 1.0, 1.0));
        w.body.speed
    };
    let from = v.body.pos;
    let mut nod = 0.0f32;
    for _ in 0..240 {
        go(&mut v, flat, 0.0, 0.0);
        nod = nod.max(v.body.up.z.abs().asin().to_degrees());
    }
    let stop = v.body.pos.distance(from);
    let mut v = vehicle(hill, tank, sprung, 200.0, 0.0);
    (0..600).for_each(|_| go(&mut v, hill, 1.0, 0.0));
    let up = v.body.speed;
    let mut v = vehicle(hill, tank, sprung, 0.0, 1.0);
    (0..60).for_each(|_| go(&mut v, hill, 0.0, 0.0));
    let from = v.body.pos;
    (0..600).for_each(|_| go(&mut v, hill, 0.0, 0.0));
    let creep = v.body.pos.distance(from);
    let mut v = vehicle(flat, tank, sprung, 0.0, 0.0);
    let (mut turned, mut half) = (0.0, 0.0);
    while turned < std::f32::consts::PI && half < 30.0 {
        let before = v.body.yaw;
        go(&mut v, flat, 0.0, 1.0);
        turned += wrap(v.body.yaw - before).abs();
        half += DT;
    }
    [
        fast * 3.6,
        quick,
        stop,
        up * 3.6,
        half,
        turning * 3.6,
        nod,
        creep,
    ]
}

const NAMES: [&str; 8] = [
    "top",
    "to 80%",
    "stop",
    "uphill",
    "half turn",
    "in turn",
    "nod",
    "creep",
];

fn tour(assets: &Assets, map: &str, sprung: bool) {
    let mut dice = Dice::new(5);
    let tanks: Vec<_> = assets.tanks.iter().filter(|t| !t.special).collect();
    let entries = (0..30).map(|i| Entry {
        name: String::new(),
        team: (i % 2) as u8,
        tank: tanks[dice.below(tanks.len())].clone(),
        bot: false,
    });
    let rules = Rules {
        countdown: 0,
        sprung,
        time_limit: 3000,
        ..Rules::default()
    };
    let b = Battle::new(assets.map(map).unwrap(), rules, entries.collect(), 1);
    let ground = b.ground.clone();
    let mut all = b.vehicles;
    let routes = &ground.map.routes;
    let mut plans: Vec<_> = (0..30)
        .map(|i| {
            let mut way = routes[i / 2 % routes.len()].points.clone();
            if i % 2 == 1 {
                way.reverse();
            }
            (way, 0usize, 0.0f32, 0.0f32)
        })
        .collect();
    let (mut far, mut stuck, mut tipped, mut flown, mut lean) = (0.0, 0, 0, 0.0, 0.0f32);
    let mut falls = Vec::new();
    // Against how it would lie at rest: the lean in degrees and the height in centimetres.
    let (mut rock, mut heave, mut moving, mut loose) = (0.0, 0.0, 0.0f32, 0.0f32);
    let (mut time, mut worst) = (0.0, 0.0f32);
    for _ in 0..3600 {
        for (v, (way, next, slow, back)) in all.iter_mut().zip(&mut plans) {
            let here = v.body.flat();
            if way[*next].distance(here) < 14.0 {
                *next += 1;
                if *next == way.len() {
                    way.reverse();
                    *next = 0;
                }
            }
            let off = wrap(yaw_of(way[*next] - here) - v.body.yaw);
            *slow = if v.body.speed.abs() < 0.5 {
                *slow + DT
            } else {
                0.0
            };
            if *slow > 3.0 {
                stuck += 1;
                (*slow, *back) = (0.0, 2.0);
            }
            let (throttle, turn) = if *back > 0.0 {
                *back -= DT;
                (-1.0, 0.6)
            } else {
                (
                    if off.abs() > 1.0 { 0.0 } else { 1.0 },
                    (off * 2.5).clamp(-1.0, 1.0),
                )
            };
            let t = Instant::now();
            go(v, &ground, throttle, turn);
            let t = t.elapsed().as_secs_f32() * 1e6;
            (time, worst) = (time + t, worst.max(t));
            far += v.body.flat().distance(here);
            if v.body.up.y < 0.55 {
                tipped += 1;
                if !falls
                    .iter()
                    .any(|f: &(String, Vec2)| f.0 == v.tank.shape.id && f.1.distance(here) < 20.0)
                {
                    falls.push((v.tank.shape.id.clone(), here));
                }
            }
            lean += v.body.up.y.min(1.0).acos().to_degrees();
            if v.body.speed.abs() > 3.0 {
                let rest = Body::new(&ground, &v.tank, v.body.flat(), v.body.yaw);
                rock += rest
                    .up
                    .dot(v.body.up)
                    .clamp(-1.0, 1.0)
                    .acos()
                    .to_degrees()
                    .powi(2);
                heave += ((v.body.pos.y - rest.pos.y) * 100.0).powi(2);
                loose += (v.body.pos.y - rest.pos.y > 0.13) as u32 as f32;
                moving += 1.0;
            }
            let air = v.body.pos.y - ground.height(v.body.flat());
            flown += if air > 0.4 { DT } else { 0.0 };
        }
    }
    let n = 30.0 * 3600.0;
    println!(
        "{map:<10} {} {:>5.0} m each, stuck {stuck:>3}, tipped {:>5.1} s, in the air {flown:>5.1} s, lean {:>4.1}°, {:.1} us a step, at most {worst:.0}",
        if sprung { "springs" } else { "plain  " },
        far / 30.0,
        tipped as f32 * DT,
        lean / n,
        time / n
    );
    println!(
        "    rocks by {:.2}°, heaves by {:.1} cm, off the ground {:.1}% of the time it drives",
        (rock / moving).sqrt(),
        (heave / moving).sqrt(),
        100.0 * loose / moving
    );
    for (id, at) in falls {
        let steep = (0..8).map(|k| at + Vec2::from_angle(k as f32 * 0.785) * 3.0);
        let steep = steep
            .map(|p| (ground.height(p) - ground.height(at)).abs())
            .fold(0.0, f32::max);
        println!(
            "    {id} tipped at {:.0} {:.0}, land {:.0}° there",
            at.x,
            at.y,
            (steep / 3.0).atan().to_degrees()
        );
    }
}

/// What a battle of bots comes to.
#[derive(Default)]
struct Fight {
    long: f32,
    damage: f32,
    shots: f32,
    hits: f32,
    pierced: f32,
    drowned: f32,
    rammed: f32,
    metres: f32,
    /// How far a client's guess is off 200 ms later: the sum, how many, the most.
    off: (f32, f32, f32),
    slow: f32,
}

fn fight(assets: &Assets, map: &str, sprung: bool, seed: u64) -> Fight {
    let mut dice = Dice::new(seed + 9);
    let tier = 3 + (seed % 7) as u8;
    let tanks = assets
        .tanks
        .iter()
        .filter(|t| !t.special && t.shape.tier.abs_diff(tier) <= 1);
    let tanks: Vec<_> = tanks.collect();
    let entries = (0..14).map(|i| Entry {
        name: String::new(),
        team: (i % 2) as u8,
        tank: tanks[dice.below(tanks.len())].clone(),
        bot: true,
    });
    let rules = Rules {
        countdown: 0,
        sprung,
        ..Rules::default()
    };
    let mut b = Battle::new(assets.map(map).unwrap(), rules, entries.collect(), seed);
    let mut all = Fight::default();
    let mut past: Vec<Vehicle> = Vec::new();
    let mut inputs: Vec<Input> = Vec::new();
    let (mut me, mut ticks) = (0, 0);
    while b.winner.is_none() && b.time < 900.0 {
        if past.is_empty() {
            me = ticks % 14;
            if b.vehicles[me].alive() {
                past.push(b.vehicles[me].clone());
            }
        }
        ticks += 1;
        let before: Vec<_> = b.vehicles.iter().map(|v| v.body.flat()).collect();
        let t = Instant::now();
        b.step(DT);
        all.slow = all.slow.max(t.elapsed().as_secs_f32() * 1000.0);
        for (v, p) in b.vehicles.iter().zip(before) {
            all.metres += v.body.flat().distance(p) / 14.0;
        }
        for e in b.take_events() {
            match e {
                tanks_sim::Event::Killed {
                    reason: tanks_sim::Reason::Water,
                    ..
                } => all.drowned += 1.0,
                tanks_sim::Event::Damage {
                    reason: tanks_sim::Reason::Ram,
                    amount,
                    ..
                } => all.rammed += amount,
                _ => {}
            }
        }
        if let Some(v) = past.first() {
            inputs.push(b.vehicles[me].input);
            if inputs.len() == 6 {
                let mut v = v.clone();
                for i in inputs.drain(..) {
                    v.input = i;
                    v.step(&b.ground, DT);
                }
                if b.vehicles[me].alive() {
                    let off = v.body.pos.distance(b.vehicles[me].body.pos);
                    all.off = (all.off.0 + off, all.off.1 + 1.0, all.off.2.max(off));
                }
                past.clear();
            }
        }
    }
    all.long = b.time;
    for v in &b.vehicles {
        all.damage += v.damage_done;
        all.shots += v.log.shots as f32;
        all.hits += v.log.hits as f32;
        all.pierced += v.log.pierced as f32;
    }
    all
}

fn battles(assets: &Assets, count: usize) {
    let jobs: Vec<_> = (0..count * assets.maps.len() * 2).collect();
    let next = std::sync::atomic::AtomicUsize::new(0);
    let done = std::sync::Mutex::new([const { Vec::new() }; 2]);
    std::thread::scope(|s| {
        for _ in 0..6 {
            s.spawn(|| {
                while let Some(j) =
                    jobs.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed))
                {
                    let (way, j) = (j % 2, j / 2);
                    let map = &assets.maps[j % assets.maps.len()];
                    let f = fight(assets, map, way == 1, j as u64);
                    done.lock().unwrap()[way].push(f);
                }
            });
        }
    });
    for (name, all) in ["plain", "springs"].iter().zip(done.into_inner().unwrap()) {
        let n = all.len() as f32;
        let sum = |f: fn(&Fight) -> f32| all.iter().map(f).sum::<f32>();
        println!(
            "{name:<8} {n} battles: {:.0} s long, {:.0} m a tank, {:.0} damage, {:.0} shots, {:.0}% hit, {:.0}% of those through, {:.2} drowned, {:.0} by ramming, off by {:.3} m (most {:.2}), slowest tick {:.0} ms",
            sum(|f| f.long) / n,
            sum(|f| f.metres) / n,
            sum(|f| f.damage) / n,
            sum(|f| f.shots) / n,
            100.0 * sum(|f| f.hits) / sum(|f| f.shots),
            100.0 * sum(|f| f.pierced) / sum(|f| f.hits),
            sum(|f| f.drowned) / n,
            sum(|f| f.rammed) / n,
            sum(|f| f.off.0) / sum(|f| f.off.1),
            all.iter().map(|f| f.off.2).fold(0.0, f32::max),
            all.iter().map(|f| f.slow).fold(0.0, f32::max),
        );
    }
}

fn main() {
    let root = std::env::var("TANKS_ASSETS")
        .unwrap_or_else(|_| concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets").into());
    let assets = Assets::load(root).unwrap();
    let flat = land(&assets, |_| 0.0);
    let hill = land(&assets, |z| (300.0 - z) * 15f32.to_radians().tan());
    let word = std::env::args().nth(1);
    if word.as_deref() == Some("battles") {
        let count = std::env::args().nth(2).and_then(|n| n.parse().ok());
        return battles(&assets, count.unwrap_or(3));
    }
    if let Some(id) = word {
        let tank = assets.tank(&id).unwrap();
        for sprung in [false, true] {
            let mut v = vehicle(&flat, tank, sprung, 100.0, 0.0);
            println!("{}", if sprung { "springs" } else { "plain" });
            for i in 0..240 {
                let (throttle, turn) = if i < 120 {
                    (1.0, 0.0)
                } else {
                    (0.0, (i < 180) as u8 as f32)
                };
                go(&mut v, &flat, throttle, turn);
                if i % 8 == 0 {
                    let b = &v.body;
                    println!(
                        "{:>5.2} s  speed {:>5.1}  slide {:>5.2}  spin {:>5.2}  height {:>6.3}  up {:>6.3} {:>6.3}",
                        i as f32 * DT,
                        b.speed,
                        b.slide,
                        b.spin,
                        b.pos.y,
                        b.up.x,
                        b.up.z
                    );
                }
            }
        }
        return;
    }
    let mut ratios: Vec<Vec<f32>> = vec![Vec::new(); 8];
    println!("{:<34} {}", "", NAMES.map(|n| format!("{n:>15}")).join(""));
    for tank in &assets.tanks {
        let [a, b] = [false, true].map(|s| figures(&flat, &hill, tank, s));
        let cells: String = (0..8)
            .map(|k| format!("{:>8.1} >{:>5.1}", a[k], b[k]))
            .collect();
        let odd = (0..5).any(|k| (b[k] / a[k].max(0.1) - 1.0).abs() > 0.2)
            || b[7] > 0.3
            || b[6] > 8.0
            || b[5] < a[5] * 0.8;
        if odd {
            println!("{:<34} {cells}", tank.shape.id);
        }
        for k in 0..8 {
            ratios[k].push(if k < 6 { b[k] / a[k].max(0.1) } else { b[k] });
        }
    }
    println!(
        "\nsprings to plain, of all {} tanks: lowest, median, highest (nod in degrees, creep in metres)",
        assets.tanks.len()
    );
    for (name, mut r) in NAMES.iter().zip(ratios) {
        r.sort_by(f32::total_cmp);
        println!(
            "{name:<10} {:>6.2} {:>6.2} {:>6.2}",
            r[0],
            r[r.len() / 2],
            r[r.len() - 1]
        );
    }
    println!();
    for map in &assets.maps {
        for sprung in [false, true] {
            tour(&assets, map, sprung);
        }
    }
}
