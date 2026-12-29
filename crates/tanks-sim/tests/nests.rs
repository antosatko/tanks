//! Whether tank destroyers use the map's places behind bushes.

use tanks_core::{Assets, Rules, map::NestKind};
use tanks_sim::{Battle, DT, Entry};

/// Seconds for which each team had a tank destroyer standing at one of its places.
fn held(map: &str, seed: u64) -> [f32; 2] {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let ids = ["t6-jagdpanzer-38t", "t6-jagdpanzer-38t", "t6-smk"];
    let entries = (0..2).flat_map(|team| ids.map(|id| (team, id)));
    let entries = entries.map(|(team, id)| Entry {
        name: String::new(),
        team,
        tank: assets.tank(id).unwrap().clone(),
        bot: true,
    });
    let rules = Rules {
        countdown: 0,
        ..Rules::default()
    };
    let map = assets.map(map).unwrap();
    let mut b = Battle::new(map, rules, entries.collect(), seed);
    let mut time = [0.0; 2];
    while b.time < 110.0 && b.winner.is_none() {
        b.step(DT);
        let hides = &b.ground.map.hides;
        for hide in hides.iter().filter(|h| h.kind == NestKind::Gun) {
            let there = b.vehicles.iter().any(|v| {
                v.team == hide.team
                    && v.alive()
                    && v.tank.shape.id == ids[0]
                    && v.body.flat().distance(hide.spot) < 22.0
                    && v.body.speed.abs() < 0.5
            });
            time[hide.team as usize] += if there { DT } else { 0.0 };
        }
    }
    time
}

#[test]
fn tank_destroyers_wait_behind_bushes() {
    // On Vrty they are near enough to be there in time.
    let all: Vec<_> = (0..8).map(|seed| held("vrty", seed)).collect();
    let used = all.iter().filter(|t| t[0].max(t[1]) > 12.0).count();
    assert!(used >= 5, "{used} of 8 battles: {all:?}");
}
