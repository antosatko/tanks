//! Shells in flight and how to lay a gun so that they arrive.

use glam::{Vec2, Vec3};

pub const GRAVITY: f32 = 9.81;
/// The share of its speed a shell loses in a second.
const AIR: f32 = 0.06;
/// Shells are forgotten after this many seconds.
pub const LIFE: f32 = 12.0;
/// How far a flamethrower reaches, in metres.
pub const FLAME: f32 = 75.0;

/// Moves a shell on and returns the way it went. Server and client share it,
/// so a tracer is drawn where the shell is.
pub fn fly(pos: &mut Vec3, vel: &mut Vec3, dt: f32) -> Vec3 {
    let before = *pos;
    *vel -= *vel * (AIR * dt);
    vel.y -= GRAVITY * dt;
    *pos += *vel * dt;
    *pos - before
}

/// Direction to fire in to hit `to`, and the shell's time of flight. Beyond
/// the gun's reach it gives the farthest shot.
pub fn lay(from: Vec3, to: Vec3, speed: f32) -> (Vec3, f32) {
    let d = to - from;
    let flat = Vec2::new(d.x, d.z);
    let x = flat.length().max(0.1);
    let mut v = speed;
    let mut angle = 0.0_f32;
    // The drag is small: fly with the mean speed on the way, found in a few turns.
    for _ in 0..3 {
        let (v2, g) = (v * v, GRAVITY);
        let root = v2 * v2 - g * (g * x * x + 2.0 * d.y * v2);
        angle = if root < 0.0 {
            std::f32::consts::FRAC_PI_4
        } else {
            // The low arc, in a form that stays exact for flat shots.
            ((g * x * x + 2.0 * d.y * v2) / (x * (v2 + root.sqrt()))).atan()
        };
        let time = x / (v * angle.cos());
        v = speed * (1.0 - AIR * time * 0.5).max(0.5);
    }
    let flat = flat / x;
    let dir = Vec3::new(flat.x * angle.cos(), angle.sin(), flat.y * angle.cos());
    (dir, x / (v * angle.cos()))
}

/// Where to aim at something that moves.
pub fn lead(from: Vec3, to: Vec3, moving: Vec3, speed: f32) -> Vec3 {
    let mut at = to;
    for _ in 0..3 {
        let (_, time) = lay(from, at, speed);
        at = to + moving * time;
    }
    at
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_laid_gun_hits() {
        for (to, speed) in [
            (Vec3::new(400.0, 12.0, -300.0), 800.0),
            (Vec3::new(-250.0, -20.0, 90.0), 320.0),
        ] {
            let (dir, _) = lay(Vec3::ZERO, to, speed);
            let (mut pos, mut vel) = (Vec3::ZERO, dir * speed);
            let mut nearest = f32::MAX;
            for _ in 0..4000 {
                fly(&mut pos, &mut vel, 0.0005);
                nearest = nearest.min(pos.distance(to));
            }
            assert!(nearest < 0.6, "missed by {nearest}");
        }
    }
}
