//! Whether bots find places that hide their hull.

use glam::Vec3;
use tanks_core::{Assets, MapDef, Rules, map::ObjectKind};
use tanks_sim::{
    Battle, DT, Entry,
    bots::{Threat, pierceable},
};

/// Square metres of the bot that the enemy can pierce, at the start and on
/// average over the last half of a minute's fight.
fn exposed(change: impl Fn(&mut MapDef) + Sync) -> (f32, f32) {
    let (mut first, mut then) = (0.0, 0.0);
    for (a, b) in often(|seed| exposed_once(&change, seed)) {
        (first, then) = (first + a / 4.0, then + b / 4.0);
    }
    (first, then)
}

/// The same with four seeds: one battle alone may go either way.
fn often<T: Send>(run: impl Fn(u64) -> T + Sync) -> Vec<T> {
    std::thread::scope(|s| {
        let run = &run;
        let all: Vec<_> = (1..=4).map(|seed| s.spawn(move || run(seed))).collect();
        all.into_iter().map(|a| a.join().unwrap()).collect()
    })
}

fn exposed_once(change: impl Fn(&mut MapDef), seed: u64) -> (f32, f32) {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map = assets.map(&assets.maps[0]).unwrap();
    // A bare field.
    map.heights.fill(0.0);
    (map.water, map.routes) = (None, Vec::new());
    let mut wall = map
        .objects
        .iter()
        .find(|o| o.kind == ObjectKind::Solid && !o.boxes.is_empty())
        .unwrap()
        .clone();
    wall.boxes.truncate(1);
    (wall.boxes[0].center, wall.boxes[0].half, wall.boxes[0].yaw) =
        (Vec3::Y * 3.0, Vec3::new(5.0, 3.0, 5.0), 0.0);
    (wall.yaw, wall.scale) = (0.0, 1.0);
    map.objects = vec![wall];
    // Out of the way, unless the test wants it.
    map.objects[0].pos = Vec3::new(300.0, 0.0, 300.0);
    change(&mut map);
    let entry = |team, bot| Entry {
        name: String::new(),
        team,
        tank: assets.tank("t6-smk").unwrap().clone(),
        bot,
    };
    let rules = Rules {
        countdown: 0,
        ..Rules::default()
    };
    let mut b = Battle::new(map, rules, vec![entry(0, true), entry(1, false)], seed);
    for (v, z) in b.vehicles.iter_mut().zip([0.0, -130.0]) {
        (v.body.pos.x, v.body.pos.z) = (0.0, z);
        v.body.yaw = if z == 0.0 { 0.0 } else { std::f32::consts::PI };
    }
    b.step(DT);
    let open = |b: &Battle| {
        let (me, them) = (&b.vehicles[0], &b.vehicles[1]);
        pierceable(b, me, &me.places, Threat::of(them), f32::MAX)
    };
    let first = open(&b);
    let (mut sum, mut n) = (0.0, 0.0);
    while b.time < 40.0 {
        // Neither dies of it.
        for v in &mut b.vehicles {
            v.hp = v.tank.stats.hp;
        }
        b.step(DT);
        if b.time > 20.0 {
            sum += open(&b);
            n += 1.0;
        }
    }
    assert!(b.vehicles[0].log.shots > 1, "it only hid");
    (first, sum / n)
}

#[test]
fn bots_go_hull_down_behind_a_ridge() {
    let (first, then) = exposed(|map| {
        let (n, half) = (map.size, map.half());
        for (i, h) in map.heights.iter_mut().enumerate() {
            let z = (i / n) as f32 * map.cell - half;
            *h = 1.7 * (-((z + 14.0) / 5.0).powi(2)).exp();
        }
    });
    let (bare, _) = exposed(|_| {});
    println!("ridge: {bare:.1} m2 without, {first:.1} at first, then {then:.1}");
    assert!(then < bare * 0.7);
}

#[test]
fn bots_fight_from_a_corner() {
    let (first, then) = exposed(|map| map.objects[0].pos = Vec3::new(13.0, 0.0, -6.0));
    println!("corner: {first:.1} m2, then {then:.1}");
    // It counts the seconds it shows itself to shoot, too.
    assert!(then < first * 0.8);
}

/// The share of the time from 20 to 50 s in which the enemy, 200 m off, does not
/// see the bot while a friend shows it the target. The enemy holds its fire.
fn unseen(bushes: bool) -> f32 {
    often(|seed| unseen_once(bushes, seed)).iter().sum::<f32>() / 4.0
}

fn unseen_once(bushes: bool, seed: u64) -> f32 {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map = assets.map(&assets.maps[0]).unwrap();
    map.heights.fill(0.0);
    (map.water, map.routes) = (None, Vec::new());
    let mut bush = map
        .objects
        .iter()
        .find(|o| o.model.contains("bush-dense"))
        .unwrap()
        .clone();
    (bush.yaw, bush.scale) = (0.0, 1.0);
    map.objects = Vec::new();
    for x in [10.0, 14.2] {
        bush.pos = Vec3::new(x, 0.0, -16.0);
        if bushes {
            map.objects.push(bush.clone());
        }
    }
    let entry = |team, tank, bot| Entry {
        name: String::new(),
        team,
        tank: assets.tank(tank).unwrap().clone(),
        bot,
    };
    let tanks = vec![
        entry(0, "t6-jagdpanzer-38t", true),
        entry(0, "t6-smk", false),
        entry(1, "t6-smk", false),
    ];
    let mut b = Battle::new(
        map,
        Rules {
            countdown: 0,
            ..Rules::default()
        },
        tanks,
        seed,
    );
    for (v, (x, z)) in b
        .vehicles
        .iter_mut()
        .zip([(0.0, 0.0), (150.0, -200.0), (0.0, -200.0)])
    {
        (v.body.pos.x, v.body.pos.z) = (x, z);
        v.body.yaw = if z == 0.0 { 0.0 } else { std::f32::consts::PI };
    }
    let (mut hidden, mut n) = (0.0, 0.0);
    while b.time < 50.0 {
        for v in &mut b.vehicles {
            v.hp = v.tank.stats.hp;
        }
        b.step(DT);
        if b.time > 20.0 {
            n += 1.0;
            hidden += f32::from(!b.sees(&b.vehicles[2], &b.vehicles[0]));
        }
    }
    assert!(b.vehicles[0].log.shots > 2, "it only hid");
    hidden / n
}

#[test]
fn bots_fire_from_behind_bushes() {
    let (with, without) = (unseen(true), unseen(false));
    println!("unseen {with:.2} of the time with bushes, {without:.2} without");
    assert!(with > without + 0.25);
}
