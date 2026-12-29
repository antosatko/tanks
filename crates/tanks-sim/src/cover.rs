//! How well a tank's armour covers it, by the angle at which the enemy stands
//! to its hull. `examples/coverage.rs` prints it; bots stand by it.

use glam::{Affine3A, Quat, Vec3};
use tanks_core::{ShellKind, Tank};

use crate::{
    armor::{Armor, Verdict, resolve},
    drive,
};

/// Share of the hits on a tank that do not go through, with the enemy at
/// `bearing` from its bow; positive is left. All in radians. `turrets` are the
/// yaws of its turrets, `step` the metres between two rays.
pub fn share(
    tank: &Tank,
    armor: &Armor,
    bearing: f32,
    turrets: &[f32],
    (pen, caliber): (f32, f32),
    step: f32,
) -> f32 {
    let level = vec![(0.0, 0.0); tank.shape.guns.len()];
    let places = drive::places(tank, Affine3A::IDENTITY, turrets, &level);
    let from = Quat::from_rotation_y(bearing) * Vec3::NEG_Z;
    let side = from.cross(Vec3::Y).normalize();
    let (mut hit, mut through) = (0, 0);
    for i in 0..(9.0 / step) as i32 {
        for j in 0..(4.2 / step) as i32 {
            let at = side * (i as f32 * step - 4.5) + Vec3::Y * (j as f32 * step);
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
    (hit - through) as f32 / hit.max(1) as f32
}

/// How to stand to an enemy: where it should be from the bow, and the share of
/// its hits that then do no harm.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Stance {
    pub bearing: f32,
    pub cover: f32,
}

/// The farthest a hull is turned from the enemy, in steps of 10 degrees.
const MOST: i32 = 6;

/// The best stance with the enemy to the left and to the right of the bow, as
/// far as the gun can still point at it. The turret faces the enemy.
pub fn stances(tank: &Tank, armor: &Armor, gun: (f32, f32)) -> [Stance; 2] {
    let main = &tank.shape.guns[0];
    let [low, high] = match main.turret {
        t if t >= 0 => tank.shape.turrets[t as usize].yaw,
        _ => main.yaw,
    };
    let at = |degrees: i32| {
        let bearing = (degrees as f32).to_radians();
        let free = high - low >= 359.0;
        let within = |yaw: [f32; 2]| bearing.clamp(yaw[0].to_radians(), yaw[1].to_radians());
        let reach = free || (degrees as f32) > low + 5.0 && (degrees as f32) < high - 5.0;
        (degrees == 0 || reach).then(|| {
            let shape = tank.shape.turrets.iter();
            let turrets: Vec<f32> = shape
                .map(|t| if t.parent < 0 { within(t.yaw) } else { 0.0 })
                .collect();
            Stance {
                bearing,
                cover: share(tank, armor, bearing, &turrets, gun, 0.2),
            }
        })
    };
    let ahead = at(0).unwrap_or_default();
    // Turned far, it shows its side to everyone else: that must be worth it.
    let worth = |s: &Stance| s.cover - s.bearing.abs().to_degrees() * 0.001;
    [1, -1].map(|side| {
        let turned = (1..=MOST).filter_map(|i| at(i * 10 * side));
        turned.fold(ahead, |best, s| {
            if worth(&s) > worth(&best) + 0.01 {
                s
            } else {
                best
            }
        })
    })
}
