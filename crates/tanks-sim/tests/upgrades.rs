//! What upgrades change in a battle, beyond the tanks' figures.

use tanks_core::{Assets, ModuleKind, Rules};
use tanks_sim::{
    Battle, DT, Entry, Vehicle,
    battle::ram_damage,
    vehicle::{FLASH, Shape},
};

/// One tank with these upgrades against one without, neither moving.
fn pair(id: &str, upgrades: &[&str]) -> Battle {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let ids: Vec<String> = upgrades.iter().map(|u| u.to_string()).collect();
    let stock = assets.tank(id).unwrap();
    let changed = assets.equip(stock, &ids);
    assert_eq!(changed.upgrades, ids);
    let entries = [changed, stock.clone()].into_iter().enumerate();
    let entries = entries.map(|(i, tank)| Entry {
        name: String::new(),
        team: i as u8,
        tank,
        bot: false,
    });
    let map = assets.map(&assets.maps[0]).unwrap();
    let rules = Rules {
        countdown: 0,
        ..Rules::default()
    };
    Battle::new(map, rules, entries.collect(), 1)
}

/// Hurts a module of both tanks and gives their crews some time.
fn mended(b: &mut Battle, kind: ModuleKind, seconds: f32) -> [Shape; 2] {
    [0, 1].map(|i| {
        let v: &mut Vehicle = &mut b.vehicles[i];
        v.hurt(kind, 1e6);
        for _ in 0..(seconds / DT) as usize {
            v.repair(DT, 1.0);
        }
        v.module(kind)
    })
}

#[test]
fn better_tools_mend_sooner_and_further() {
    let mut b = pair("t7-skoda-t-40", &["repair-kit"]);
    let shapes = mended(&mut b, ModuleKind::Engine, 11.0);
    assert_ne!(shapes[0], Shape::Broken);
    assert_eq!(shapes[1], Shape::Broken);
    mended(&mut b, ModuleKind::Engine, 40.0);
    let share = |v: &Vehicle| v.modules[0].hp / v.modules[0].full;
    assert!(share(&b.vehicles[0]) > 0.99);
    assert!((share(&b.vehicles[1]) - 0.5).abs() < 0.01);

    let mut b = pair("t7-skoda-t-40", &["spare-tracks"]);
    let shapes = mended(&mut b, ModuleKind::TrackL, 6.0);
    assert_ne!(shapes[0], Shape::Broken);
    assert_eq!(shapes[1], Shape::Broken);
}

#[test]
fn sight_and_hiding_depend_on_what_the_tank_does() {
    let mut b = pair("t7-skoda-t-40", &["scissors-telescope", "flash-hider"]);
    for speed in [0.0, 5.0] {
        b.vehicles.iter_mut().for_each(|v| v.body.speed = speed);
        let [a, b] = [0, 1].map(|i| b.vehicles[i].view_range());
        assert_eq!(a > b, speed == 0.0);
    }
    b.vehicles.iter_mut().for_each(|v| v.quiet = FLASH * 0.7);
    assert_eq!([0, 1].map(|i| b.vehicles[i].fired()), [false, true]);
}

#[test]
fn a_ram_bow_hurts_the_other_more() {
    let mut b = pair("t10-t105e1", &["ram-bow"]);
    b.vehicles[1].body.yaw = b.vehicles[0].body.yaw;
    let (a, b) = (&b.vehicles[0], &b.vehicles[1]);
    let way = glam::Vec2::X;
    assert!(ram_damage(b, a, way, 9.0) > 3.0 * ram_damage(a, b, way, 9.0));
}
