//! Tanks that leave the ground, and tanks that run into each other.

use glam::Vec3;
use tanks_core::{Assets, GroundKind, MapDef, Rules};
use tanks_sim::{Battle, DT, Entry, Event, Input, Reason};

/// Two tanks of two teams on land of this shape, by z, at these places.
fn field(
    tanks: [&str; 2],
    at: [(Vec3, f32); 2],
    rules: Rules,
    land: impl Fn(f32) -> f32,
) -> Battle {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map: MapDef = assets.map(&assets.maps[0]).unwrap();
    let (n, half, cell) = (map.size, map.half(), map.cell);
    for (i, h) in map.heights.iter_mut().enumerate() {
        *h = land((i / n) as f32 * cell - half);
    }
    (map.water, map.routes, map.objects) = (None, Vec::new(), Vec::new());
    // Roads have no ruts.
    let road = map.ground.kinds.iter().position(|k| *k == GroundKind::Road);
    map.kinds.fill(road.unwrap() as u8);
    let entry = |i: usize| Entry {
        name: String::new(),
        team: i as u8,
        tank: assets.tank(tanks[i]).unwrap().clone(),
        bot: false,
    };
    let mut b = Battle::new(
        map,
        Rules {
            countdown: 0,
            ..rules
        },
        vec![entry(0), entry(1)],
        3,
    );
    for (v, (pos, yaw)) in b.vehicles.iter_mut().zip(at) {
        v.body =
            tanks_sim::drive::Body::new(&b.ground, &v.tank, glam::Vec2::new(pos.x, pos.z), yaw);
    }
    b
}

const AWAY: (Vec3, f32) = (Vec3::new(200.0, 0.0, 200.0), 0.0);

/// How high above the ground it gets, and for how long, driving over `land`.
fn flight(speed: f32, land: impl Fn(f32) -> f32) -> (f32, f32, f32) {
    let mut b = field(
        ["t9-tr-23", "t6-smk"],
        [(Vec3::new(0.0, 0.0, 60.0), 0.0), AWAY],
        Rules::default(),
        land,
    );
    b.vehicles[0].body.speed = speed;
    let (mut high, mut long) = (0.0f32, 0.0);
    while b.time < 8.0 {
        b.set_input(
            0,
            Input {
                throttle: 1.0,
                ..Input::default()
            },
        );
        b.step(DT);
        let v = &b.vehicles[0];
        high = high.max(v.body.pos.y - b.ground.height(v.body.flat()));
        long += if v.body.grounded(&b.ground, &v.tank) {
            0.0
        } else {
            DT
        };
    }
    let v = &b.vehicles[0];
    (high, long, v.body.pos.y - b.ground.height(v.body.flat()))
}

#[test]
fn a_fast_tank_flies_off_a_drop_and_lands() {
    // Level, then 4 m down within 4 m.
    let edge = |z: f32| 4.0 * ((z + 4.0) / 4.0).clamp(0.0, 1.0);
    let (high, long, end) = flight(14.0, edge);
    println!("drop: {high:.1} m above the ground, {long:.1} s in the air, {end:.2} m at the end");
    assert!(high > 1.5 && (0.4..1.6).contains(&long), "{high} {long}");
    assert!(end.abs() < 0.3, "it does not come down");
    let (high, long, _) = flight(14.0, |_| 0.0);
    assert!(
        high < 0.05 && long == 0.0,
        "it hops on level ground: {high} m, {long} s"
    );
}

#[test]
fn a_ramp_throws_it_up() {
    let ramp = |z: f32| {
        if z > 0.0 {
            ((30.0 - z) * 0.3).clamp(0.0, 9.0)
        } else {
            9.0 + z.max(-30.0) * 0.3
        }
    };
    let (high, long, _) = flight(15.0, ramp);
    println!("ramp: {high:.1} m above the ground, {long:.1} s in the air");
    assert!(high > 0.5 && long > 0.4);
}

/// Damage to each from the first driving into the second, and how many events.
fn ram(tanks: [&str; 2], speed: f32, yaw: f32, rules: Rules) -> ([f32; 2], usize) {
    let mut b = field(
        tanks,
        [(Vec3::ZERO, 0.0), (Vec3::new(0.0, 0.0, -14.0), yaw)],
        rules,
        |_| 0.0,
    );
    let (mut hurt, mut n) = ([0.0; 2], 0);
    b.vehicles[0].body.speed = speed;
    while b.time < 5.0 {
        b.set_input(
            0,
            Input {
                throttle: if b.time < 2.0 { speed.signum() } else { 0.0 },
                ..Input::default()
            },
        );
        b.step(DT);
        for e in b.take_events() {
            if let Event::Damage {
                tank,
                amount,
                reason: Reason::Ram,
                ..
            } = e
            {
                hurt[tank as usize] += amount;
                n += 1;
            }
        }
    }
    (hurt, n)
}

const SIDE: f32 = std::f32::consts::FRAC_PI_2;

#[test]
fn ramming_hurts_both_and_the_lighter_one_more() {
    let (hurt, n) = ram(["t6-smk", "t6-x1a2"], 9.0, SIDE, Rules::default());
    println!("SMK into the side of an X1A2 at 32 km/h: {hurt:.0?}");
    assert_eq!(n, 2, "pushing on is not ramming again");
    assert!(hurt[0] > 0.0 && hurt[1] > hurt[0] * 2.0);
    let (slow, _) = ram(["t6-smk", "t6-x1a2"], 0.5, SIDE, Rules::default());
    println!("from a standing start 7 m away: {slow:.0?}");
    assert!(slow[1] < hurt[1] * 0.7);
    let (off, _) = ram(
        ["t6-smk", "t6-x1a2"],
        9.0,
        SIDE,
        Rules {
            ram_scale: 0.0,
            ..Rules::default()
        },
    );
    assert_eq!(off, [0.0; 2]);
}
