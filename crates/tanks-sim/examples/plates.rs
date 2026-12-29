//! How much of each tank the usual gun of its tier pierces, from the front,
//! aslant and from the side: `cargo run -p tanks-sim --example plates`.

use glam::{Affine3A, Vec3};
use tanks_core::{Assets, GunKind, ShellKind};
use tanks_sim::{
    armor::{Armor, Verdict, resolve},
    drive,
};

fn main() {
    let assets = Assets::load(Assets::folder()).unwrap_or_else(|e| panic!("{e}"));
    println!(
        "{:34} {:>4} {:>5} {:>6} {:>7} {:>6}",
        "tank", "tier", "pen", "front", "aslant", "side"
    );
    for tank in &assets.tanks {
        // The middle one of the tier's guns, with its first shell.
        let mut guns: Vec<(f32, f32)> = assets
            .tanks
            .iter()
            .filter(|t| t.shape.tier == tank.shape.tier && t.shape.guns[0].kind == GunKind::Cannon)
            .filter(|t| t.stats.guns[0].shells[0].kind != ShellKind::He)
            .map(|t| (t.stats.guns[0].shells[0].pen[0], t.shape.guns[0].caliber))
            .collect();
        guns.sort_by(|a, b| a.0.total_cmp(&b.0));
        let Some(&(pen, caliber)) = guns.get(guns.len() / 2) else {
            continue;
        };
        let armor = Armor::new(&tank.shape);
        let turrets = vec![0.0; tank.shape.turrets.len()];
        let level = vec![(0.0, 0.0); tank.shape.guns.len()];
        let places = drive::places(tank, Affine3A::IDENTITY, &turrets, &level);
        let share = |degrees: f32| {
            let from = glam::Quat::from_rotation_y(degrees.to_radians()) * Vec3::NEG_Z;
            let side = from.cross(Vec3::Y).normalize();
            let (mut hit, mut through) = (0, 0);
            for i in 0..90 {
                for j in 0..60 {
                    let at = side * (i as f32 * 0.1 - 4.5) + Vec3::Y * (j as f32 * 0.07);
                    let met = armor.trace(&places, at + from * 30.0, -from, 60.0);
                    match resolve(&met, -from, ShellKind::Ap, caliber, pen).verdict {
                        Verdict::Missed => {}
                        v => {
                            hit += 1;
                            through += i32::from(v == Verdict::Pierced);
                        }
                    }
                }
            }
            100.0 * through as f32 / hit.max(1) as f32
        };
        println!(
            "{:34} {:>4} {:>5.0} {:>5.0}% {:>6.0}% {:>5.0}%",
            tank.shape.id,
            tank.shape.tier,
            pen,
            share(0.0),
            share(35.0),
            share(90.0)
        );
    }
}
