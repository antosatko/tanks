//! The BVP-78's missiles stand in four tubes, two on each side of the turret.

use std::collections::HashSet;

use tanks_core::{Assets, GunKind, Rules};
use tanks_sim::{Battle, DT, Entry, Event};

#[test]
fn bots_fire_missiles_from_every_tube() {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let tank = |id: &str| assets.tanks.iter().find(|t| t.shape.id == id).unwrap();
    let (mut tubes, mut hits) = ([0; 4], 0);
    for (n, id) in assets.maps.iter().enumerate().take(4) {
        let entries = (0..8)
            .map(|i| Entry {
                name: String::new(),
                team: (i % 2) as u8,
                tank: tank(["t9-bvp-78", "t9-tr-38"][i % 2]).clone(),
                bot: true,
            })
            .collect();
        let rules = Rules {
            countdown: 0,
            ..Rules::default()
        };
        let mut flying = HashSet::new();
        let mut b = Battle::new(assets.map(id).unwrap(), rules, entries, n as u64);
        while b.time < 150.0 && b.winner.is_none() {
            b.step(DT);
            for event in b.take_events() {
                match event {
                    Event::Impact { shell, tank, .. } if flying.remove(&shell) => {
                        hits += u32::from(tank.is_some());
                    }
                    _ => {}
                }
                let Event::Fired {
                    tank,
                    gun,
                    gun_kind: GunKind::Rocket,
                    shell,
                    pos,
                    ..
                } = event
                else {
                    continue;
                };
                flying.insert(shell);
                let at = b.vehicles[tank as usize].places.guns[gun as usize]
                    .inverse()
                    .transform_point3(pos);
                assert!((at.x.abs() - 0.975).abs() < 0.15, "{at}");
                tubes[(at.x > 0.0) as usize * 2 + (at.y > 0.0) as usize] += 1;
            }
        }
    }
    println!("{tubes:?}, {hits} hits");
    assert!(tubes.iter().all(|n| *n > 0), "{tubes:?}");
}
