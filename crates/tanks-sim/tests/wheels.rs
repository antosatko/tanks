//! A vehicle on wheels: it steers like a car and drives on with shot tyres.

use glam::Vec2;
use tanks_core::{Assets, MapDef, Rules};
use tanks_sim::{
    Battle, DT, Entry, Input,
    drive::{Body, Health, Steering},
};

const DANA: &str = "t9-vz-77-dana";

/// It on level land, and who else.
fn field(bot: bool) -> Battle {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map: MapDef = assets.map(&assets.maps[0]).unwrap();
    map.heights.iter_mut().for_each(|h| *h = 0.0);
    (map.water, map.objects) = (None, Vec::new());
    let entry = |team, tank: &str, bot| Entry {
        name: String::new(),
        team,
        tank: assets.tank(tank).unwrap().clone(),
        bot,
    };
    let entries = vec![entry(0, DANA, bot), entry(1, "t6-smk", false)];
    Battle::new(
        map,
        Rules {
            countdown: 0,
            ..Rules::default()
        },
        entries,
        3,
    )
}

fn drive(b: &Battle, body: &mut Body, throttle: f32, turn: f32, tracks: bool, seconds: f32) {
    for _ in 0..(seconds / DT) as usize {
        body.step(
            &b.ground,
            &b.vehicles[0].tank,
            Steering { throttle, turn },
            Health {
                tracks,
                engine: 1.0,
            },
            DT,
        );
    }
}

#[test]
fn it_steers_like_a_car() {
    let b = field(false);
    let new = || Body::new(&b.ground, &b.vehicles[0].tank, Vec2::ZERO, 0.0);
    let mut body = new();
    drive(&b, &mut body, 0.0, 1.0, true, 3.0);
    assert!(body.yaw.abs() < 0.01, "it turns on the spot: {}", body.yaw);
    drive(&b, &mut body, 0.3, 1.0, true, 1.0);
    let ahead = body.yaw;
    let mut body = new();
    drive(&b, &mut body, -0.5, 1.0, true, 1.5);
    assert!(
        ahead * body.yaw < 0.0,
        "backwards it turns the same way: {ahead} and {}",
        body.yaw
    );
    let turn = b.vehicles[0].tank.shape.tracks.turn;
    let circle = body.speed.abs() / body.spin.abs();
    assert!(circle > turn * 0.95, "it turns within {circle} m");
}

#[test]
fn shot_tyres_only_slow_it() {
    let b = field(false);
    let speed = |tracks| {
        let mut body = Body::new(&b.ground, &b.vehicles[0].tank, Vec2::new(0.0, 100.0), 0.0);
        drive(&b, &mut body, 1.0, 0.0, tracks, 9.0);
        body.speed
    };
    let (whole, shot) = (speed(true), speed(false));
    println!("{whole:.1} m/s, {shot:.1} with shot tyres");
    assert!(shot > 1.5 && shot < whole * 0.6);
}

#[test]
fn a_bot_turns_it_round() {
    let mut b = field(true);
    let away = |b: &Battle| {
        b.vehicles[0]
            .body
            .flat()
            .distance(b.vehicles[1].body.flat())
    };
    let foe = b.vehicles[1].body.flat();
    let v = &mut b.vehicles[0];
    // With its back to where it wants to go.
    let to = foe - v.body.flat();
    let yaw = (to.x).atan2(to.y);
    v.body = Body::new(&b.ground, &v.tank, v.body.flat(), yaw);
    let start = away(&b);
    let mut inputs = 0;
    while b.time < 40.0 {
        b.set_input(1, Input::default());
        b.step(DT);
        inputs += 1;
    }
    println!(
        "{start:.0} m away, then {:.0} m after {inputs} steps",
        away(&b)
    );
    assert!(away(&b) < start - 60.0, "it does not get round");
}
