//! Whether bots find the holes in armour that stops them elsewhere.

use glam::{Vec2, Vec3};
use std::sync::Arc;
use tanks_core::{Assets, Tank};
use tanks_sim::{
    Battle, Entry,
    armor::{Verdict, pen_at, resolve},
    bots::best_mark,
    geom::Dice,
};

#[test]
fn bots_aim_at_what_they_can_pierce() {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let find = |id: &str| assets.tank(id).unwrap().clone();
    // Each against a front that mostly stops its gun.
    for (gun, target) in [
        ("t7-skoda-t-40", "t10-skoda-t-60"),
        ("t7-skoda-t-40", "t10-tnh-ta-skarab"),
        ("t4-pm-1", "t4-katzchen-76"),
    ] {
        let (random, chosen) = duel(&assets, find(gun), find(target));
        println!("{gun} at {target}: {random:.0}% anywhere, {chosen:.0}% where bots aim");
        assert!(chosen > 75.0 && chosen > random + 20.0);
    }
}

/// The share of shots that pierce from the front at 120 m: spread over the
/// whole tank, and at the places bots choose. Without scatter.
fn duel(assets: &Assets, gun: Arc<Tank>, target: Arc<Tank>) -> (f32, f32) {
    let map = assets.map(&assets.maps[0]).unwrap();
    let entry = |tank, team| Entry {
        name: String::new(),
        team,
        tank,
        bot: true,
    };
    let entries = vec![entry(gun, 0), entry(target, 1)];
    let mut b = Battle::new(map, Default::default(), entries, 1);
    let at = b.vehicles[0].body.flat();
    for (v, z) in b.vehicles.iter_mut().zip([0.0, -120.0]) {
        let (height, yaw) = (0.0, if z == 0.0 { 0.0 } else { std::f32::consts::PI });
        let p: Vec2 = at + Vec2::Y * z;
        v.body.pos = Vec3::new(p.x, height, p.y);
        v.body.up = Vec3::Y;
        v.body.yaw = yaw;
        v.place();
    }
    let (me, them) = (&b.vehicles[0], &b.vehicles[1]);
    let from: Vec3 = me.places.guns[0].translation.into();
    let shell = me.tank.stats.guns[0].shells[0];
    let caliber = me.tank.shape.guns[0].caliber;
    let shoot = |to: Vec3, shell: &tanks_core::tank::ShellStats| {
        let dir = (to - from).normalize();
        let met = them.armor.trace(&them.places, from, dir, 300.0);
        resolve(
            &met,
            dir,
            shell.kind,
            caliber,
            pen_at(shell, from.distance(to)),
        )
        .verdict
    };
    let (mut hit, mut through) = (0, 0);
    for i in 0..80 {
        for j in 0..50 {
            let off = Vec3::new(i as f32 * 0.1 - 4.0, j as f32 * 0.08, 0.0);
            match shoot(them.body.pos + off, &shell) {
                Verdict::Missed => {}
                v => {
                    hit += 1;
                    through += i32::from(v == Verdict::Pierced);
                }
            }
        }
    }
    let mut good = 0;
    for seed in 0..100 {
        let mut dice = Dice::new(seed + 1);
        let mark = best_mark(me, them, from, 32, &mut dice, |_| true).unwrap();
        let to = them.places.of(mark.node).transform_point3(mark.at);
        let shell = &me.tank.stats.guns[0].shells[mark.shell as usize];
        good += i32::from(shoot(to, shell) == Verdict::Pierced);
    }
    (100.0 * through as f32 / hit.max(1) as f32, good as f32)
}
