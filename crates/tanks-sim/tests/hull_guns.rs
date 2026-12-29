//! Whether bots turn the hull for guns that hardly turn themselves.

use glam::Vec2;
use tanks_core::{Assets, Rules};
use tanks_sim::{Battle, DT, Entry, Event};

#[test]
fn bots_bring_hull_guns_to_bear() {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let guns = [
        "t5-char-g1",
        "t4-katzchen-76",
        "t6-jagdpanzer-38t",
        "t9-mizrak",
    ];
    for id in guns {
        for turned in [-1.2_f32, 0.05, 2.5] {
            let took = first_shot(&assets, id, turned);
            println!("{id} turned by {turned}: {took:?} s");
            assert!(
                took.is_some_and(|t| t < 14.0),
                "{id} turned by {turned} did not fire"
            );
        }
    }
}

/// Seconds until a bot fires its main gun at a tank 60 m away, standing
/// `turned` radians off it.
fn first_shot(assets: &Assets, id: &str, turned: f32) -> Option<f32> {
    let map = assets.map(&assets.maps[0]).unwrap();
    let entry = |id: &str, team, bot| Entry {
        name: String::new(),
        team,
        tank: assets.tank(id).unwrap().clone(),
        bot,
    };
    let entries = vec![entry(id, 0, true), entry("t6-smk", 1, false)];
    let mut b = Battle::new(
        map,
        Rules {
            countdown: 0,
            ..Rules::default()
        },
        entries,
        1,
    );
    // Somewhere open, with the other in plain sight.
    let start = b.vehicles[0].body.flat();
    let spot = (0..32).map(|i| start + Vec2::from_angle(i as f32 * 0.196) * 60.0);
    let spot = spot.into_iter().find(|s| {
        b.vehicles[1].body.pos = glam::Vec3::new(s.x, b.vehicles[1].body.pos.y, s.y);
        b.step(DT);
        b.ground
            .clear(b.vehicles[0].center(), b.vehicles[1].center())
    })?;
    let to = spot - start;
    b.vehicles[0].body.yaw = (-to.x).atan2(-to.y) + turned;
    b.take_events();
    let from = b.time;
    while b.time - from < 20.0 {
        b.step(DT);
        let main = b.vehicles[0].log.shots > 0;
        if main
            && b.take_events()
                .iter()
                .any(|e| matches!(e, Event::Fired { .. }))
        {
            return Some(b.time - from);
        }
    }
    None
}
