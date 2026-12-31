//! Tanks that drive on springs: they rock and settle, slide, and are turned by walls.

use glam::{Vec2, Vec3, Vec3Swizzles};
use tanks_core::{
    Assets, GroundKind, MapDef, Rules,
    map::{BoxDef, ObjectKind},
};
use tanks_sim::{Battle, DT, Entry, Ground, Input, drive::Body, gunnery::lay};

/// Two tanks on land of this shape by z, the second out of the way, and maybe a wall.
fn field(tanks: [&str; 2], land: impl Fn(f32) -> f32, wall: Option<Vec3>) -> Battle {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map: MapDef = assets.map(&assets.maps[0]).unwrap();
    let (n, half, cell) = (map.size, map.half(), map.cell);
    for (i, h) in map.heights.iter_mut().enumerate() {
        *h = land((i / n) as f32 * cell - half);
    }
    let mut stone = map
        .objects
        .iter()
        .find(|o| o.kind == ObjectKind::Solid)
        .cloned();
    (map.water, map.routes, map.objects) = (None, Vec::new(), Vec::new());
    // Roads have no ruts.
    let road = map.ground.kinds.iter().position(|k| *k == GroundKind::Road);
    map.kinds.fill(road.unwrap() as u8);
    if let (Some(pos), Some(o)) = (wall, &mut stone) {
        (o.pos, o.yaw, o.scale) = (pos, 0.0, 1.0);
        o.boxes = vec![BoxDef {
            center: Vec3::Y * 2.0,
            half: Vec3::new(4.0, 2.0, 2.0),
            yaw: 0.0,
        }];
        map.objects.push(o.clone());
    }
    let entries = tanks.iter().enumerate().map(|(i, id)| Entry {
        name: String::new(),
        team: i as u8,
        tank: assets.tank(id).unwrap().clone(),
        bot: false,
    });
    let rules = Rules {
        countdown: 0,
        sprung: true,
        ..Rules::default()
    };
    let mut b = Battle::new(map, rules, entries.collect(), 3);
    put(&mut b, 0, Vec2::ZERO, 0.0);
    put(&mut b, 1, Vec2::splat(200.0), 0.0);
    b
}

fn put(b: &mut Battle, i: usize, at: Vec2, yaw: f32) {
    let v = &mut b.vehicles[i];
    v.body = Body::new(&b.ground, &v.tank, at, yaw);
}

fn drive(b: &mut Battle, throttle: f32, turn: f32, seconds: f32, mut see: impl FnMut(&Body)) {
    for _ in 0..(seconds / DT) as usize {
        b.set_input(
            0,
            Input {
                throttle,
                turn,
                hold: true,
                ..Input::default()
            },
        );
        b.step(DT);
        see(&b.vehicles[0].body);
    }
}

#[test]
fn it_dips_when_braking_and_settles() {
    let mut b = field(["t6-smk"; 2], |_| 0.0, None);
    b.vehicles[0].body.speed = 9.0;
    let mut dip = 0.0f32;
    // Its front is towards -Z: nose down leans its up that way.
    drive(&mut b, 0.0, 0.0, 1.0, |b| dip = dip.max(-b.up.z));
    assert!((0.008..0.06).contains(&dip), "{dip}");
    drive(&mut b, 0.0, 0.0, 4.0, |_| ());
    let body = b.vehicles[0].body;
    assert!(body.up.y > 0.9999 && body.pos.y.abs() < 0.01, "{body:?}");
    let before = body.pos;
    drive(&mut b, 0.0, 0.0, 10.0, |_| ());
    assert!(before.distance(b.vehicles[0].body.pos) < 0.02);
}

#[test]
fn it_holds_on_a_slope_and_rocks_over_bumps() {
    let mut b = field(["t6-smk"; 2], |z| z * 0.35, None);
    drive(&mut b, 0.0, 0.0, 2.0, |_| ());
    let before = b.vehicles[0].body.pos;
    drive(&mut b, 0.0, 0.0, 10.0, |_| ());
    assert!(before.distance(b.vehicles[0].body.pos) < 0.05);

    let mut b = field(["t6-smk"; 2], |z| (z * 0.5).sin() * 0.3, None);
    let (mut low, mut high) = (0.0f32, 0.0f32);
    drive(&mut b, 1.0, 0.0, 6.0, |b| {
        (low, high) = (low.min(b.up.z), high.max(b.up.z))
    });
    assert!(high - low > 0.05, "{low} {high}");
    assert!(b.vehicles[0].body.speed > 3.0);
}

#[test]
fn a_fast_turn_makes_it_slide_but_not_tip() {
    let mut b = field(["t9-bvp-78", "t6-smk"], |_| 0.0, None);
    b.vehicles[0].body.speed = 19.0;
    let (mut slide, mut up) = (0.0f32, 1.0f32);
    drive(&mut b, 1.0, 1.0, 3.0, |b| {
        slide = slide.max(b.slide.abs());
        up = up.min(b.up.y);
    });
    assert!(slide > 0.5, "{slide}");
    assert!(up > 0.95, "{up}");
}

#[test]
fn a_wall_struck_with_a_corner_turns_it() {
    // The wall reaches over the left half of its way only.
    let mut b = field(["t6-smk"; 2], |_| 0.0, Some(Vec3::new(-4.5, 0.0, -14.0)));
    b.vehicles[0].body.speed = 8.0;
    drive(&mut b, 1.0, 0.0, 1.5, |_| ());
    let body = b.vehicles[0].body;
    assert!(
        body.yaw > 0.05,
        "its left is held, so it turns left: {}",
        body.yaw
    );
    assert!(body.pos.z > -14.0, "it is through the wall");
}

#[test]
fn a_heavy_tank_shoves_a_light_one_round() {
    let mut b = field(["t6-smk", "t3-m5-stuart"], |_| 0.0, None);
    // Across its way, and struck near its front.
    put(
        &mut b,
        1,
        Vec2::new(1.5, -12.0),
        std::f32::consts::FRAC_PI_2,
    );
    b.vehicles[0].body.speed = 9.0;
    let before = b.vehicles[1].body;
    drive(&mut b, 1.0, 0.0, 3.0, |_| ());
    let after = b.vehicles[1].body;
    assert!(before.pos.distance(after.pos) > 1.0);
    assert!(
        (after.yaw - before.yaw).abs() > 0.1,
        "{} {}",
        before.yaw,
        after.yaw
    );
    assert!(b.vehicles.iter().all(|v| v.body.up.y > 0.8));
}

#[test]
fn ruts_rock_it_on_grass_and_not_on_a_road() {
    let mut rock = [0.0f32; 2];
    for (rock, kind) in rock.iter_mut().zip([GroundKind::Road, GroundKind::Grass]) {
        let mut b = field(["t6-smk"; 2], |_| 0.0, None);
        let mut map = b.ground.map.clone();
        let kinds = &map.ground.kinds;
        let kind = kinds.iter().position(|k| *k == kind).unwrap();
        map.kinds.fill(kind as u8);
        b.ground = Ground::new(map).into();
        drive(&mut b, 1.0, 0.0, 2.0, |_| ());
        drive(&mut b, 1.0, 0.0, 6.0, |b| {
            *rock = rock.max(b.up.xz().length())
        });
    }
    assert!(rock[0] < 0.005 && rock[1] > rock[0] * 1.5, "{rock:?}");
}

/// Radians that the gun is off what it aims at, at the worst, looked at between steps too.
fn strays(tank: &str) -> f32 {
    let mut b = field([tank; 2], |_| 0.0, None);
    let aim = Vec3::new(30.0, 1.5, -300.0);
    let mut worst = 0.0f32;
    for i in 0..(9.0 / DT) as usize {
        let at = i as f32 * DT;
        // Settles on the aim, drives off, stops at once and rocks.
        let throttle = f32::from((4.0..6.5).contains(&at));
        b.set_input(
            0,
            Input {
                throttle,
                aim,
                ..Input::default()
            },
        );
        b.step(DT);
        for since in [0.0, 0.004, 0.012, 0.025] {
            let v = b.vehicles[0].between_steps(&b.ground, since, DT);
            if at > 4.0 {
                let pivot = Vec3::from(v.places.guns[0].translation);
                let (want, _) = lay(pivot, aim, v.shell(0).velocity);
                worst = worst.max(want.angle_between(v.bore(0)));
            }
        }
    }
    worst
}

#[test]
fn the_gun_stays_on_its_aim_while_the_hull_rocks() {
    for tank in ["t2-kosmaj", "t6-skoda-t-25", "t10-t-55a"] {
        let off = strays(tank);
        println!("{tank}: {:.2} mrad", off * 1000.0);
        // A pixel or so in the usual view.
        assert!(off < 0.001, "{tank}: {off}");
    }
}
