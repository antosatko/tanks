//! Rays, boxes and small random numbers.

use glam::{Affine3A, Vec2, Vec3};

/// A box standing upright and turned about Y.
#[derive(Clone, Copy, Debug)]
pub struct Block {
    pub center: Vec3,
    pub half: Vec3,
    /// Cosine and sine of its yaw.
    pub turn: Vec2,
    /// Which map object it belongs to.
    pub object: u32,
}

/// Turns (x, z) by a yaw given as (cos, sin): positive turns left.
pub fn turn(v: Vec2, t: Vec2) -> Vec2 {
    Vec2::new(v.x * t.x + v.y * t.y, v.y * t.x - v.x * t.y)
}

pub fn unturn(v: Vec2, t: Vec2) -> Vec2 {
    turn(v, Vec2::new(t.x, -t.y))
}

/// The way a yaw faces on the ground: 0 is -Z.
pub fn facing(yaw: f32) -> Vec2 {
    Vec2::new(-yaw.sin(), -yaw.cos())
}

/// The yaw that faces along `d`.
pub fn yaw_of(d: Vec2) -> f32 {
    (-d.x).atan2(-d.y)
}

/// An angle brought into -PI..PI.
pub fn wrap(a: f32) -> f32 {
    use std::f32::consts::{PI, TAU};
    (a + PI).rem_euclid(TAU) - PI
}

/// Moves `from` towards `to` by at most `step`.
pub fn approach(from: f32, to: f32, step: f32) -> f32 {
    from + (to - from).clamp(-step, step)
}

/// Where a ray enters and leaves a box about the origin of its own frame.
pub fn ray_box(from: Vec3, dir: Vec3, min: Vec3, max: Vec3) -> Option<(f32, f32)> {
    let inv = dir.recip();
    let (a, b) = ((min - from) * inv, (max - from) * inv);
    // `min`/`max` of glam drop the NaN of a ray lying in a face.
    let near = a.min(b).max_element();
    let far = a.max(b).min_element();
    (far >= near.max(0.0)).then_some((near, far))
}

impl Block {
    /// Distance to where the ray enters, with the surface's normal.
    pub fn ray(&self, from: Vec3, dir: Vec3) -> Option<(f32, Vec3)> {
        let p = from - self.center;
        let p2 = unturn(Vec2::new(p.x, p.z), self.turn);
        let d2 = unturn(Vec2::new(dir.x, dir.z), self.turn);
        let (p, d) = (Vec3::new(p2.x, p.y, p2.y), Vec3::new(d2.x, dir.y, d2.y));
        let (near, _) = ray_box(p, d, -self.half, self.half)?;
        if near < 0.0 {
            return Some((0.0, -dir));
        }
        let q = (p + d * near) / self.half;
        let a = q.abs();
        let n = if a.y >= a.x && a.y >= a.z {
            Vec3::Y * q.y.signum()
        } else if a.x >= a.z {
            Vec3::X * q.x.signum()
        } else {
            Vec3::Z * q.z.signum()
        };
        let n2 = turn(Vec2::new(n.x, n.z), self.turn);
        Some((near, Vec3::new(n2.x, n.y, n2.y)))
    }

    /// Its reach on the ground from the centre.
    pub fn reach(&self) -> f32 {
        Vec2::new(self.half.x, self.half.z).length()
    }
}

/// A rectangle on the ground.
#[derive(Clone, Copy, Debug)]
pub struct Rect2 {
    pub center: Vec2,
    pub half: Vec2,
    pub turn: Vec2,
}

impl Rect2 {
    /// The shortest push that takes `self` out of `other`.
    pub fn push_out(&self, other: &Rect2) -> Option<Vec2> {
        let axes = |r: &Rect2| [turn(Vec2::X, r.turn), turn(Vec2::Y, r.turn)];
        let (mine, theirs) = (axes(self), axes(other));
        let apart = self.center - other.center;
        let mut best: Option<Vec2> = None;
        for axis in mine.into_iter().chain(theirs) {
            let reach = |half: Vec2, a: [Vec2; 2]| {
                half.x * a[0].dot(axis).abs() + half.y * a[1].dot(axis).abs()
            };
            let along = apart.dot(axis);
            let deep = reach(self.half, mine) + reach(other.half, theirs) - along.abs();
            if deep <= 0.0 {
                return None;
            }
            if best.is_none_or(|b| deep < b.length()) {
                best = Some(axis * deep * if along < 0.0 { -1.0 } else { 1.0 });
            }
        }
        best
    }
}

/// Where a ray crosses a triangle, if it comes from its front.
pub fn ray_tri(from: Vec3, dir: Vec3, a: Vec3, b: Vec3, c: Vec3) -> Option<f32> {
    let (ab, ac) = (b - a, c - a);
    let n = ab.cross(ac);
    let det = -dir.dot(n);
    if det <= 1e-9 {
        return None;
    }
    let ao = from - a;
    let t = ao.dot(n) / det;
    let dao = ao.cross(dir);
    let (u, v) = (ac.dot(dao) / det, -ab.dot(dao) / det);
    // A hair of overlap, so that nothing slips between two plates.
    (t >= 0.0 && u >= -1e-4 && v >= -1e-4 && u + v <= 1.0002).then_some(t)
}

/// A ray in the frame `place` stands for.
pub fn into_frame(place: &Affine3A, from: Vec3, dir: Vec3) -> (Vec3, Vec3) {
    let back = place.inverse();
    (back.transform_point3(from), back.transform_vector3(dir))
}

/// A small, quick source of random numbers (xorshift).
#[derive(Clone, Debug)]
pub struct Dice(u64);

impl Dice {
    pub fn new(seed: u64) -> Self {
        Self(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1)
    }

    pub fn next(&mut self) -> u32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 32) as u32
    }

    /// 0 up to 1.
    pub fn unit(&mut self) -> f32 {
        (self.next() >> 8) as f32 / (1u32 << 24) as f32
    }

    pub fn range(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * self.unit()
    }

    pub fn below(&mut self, n: usize) -> usize {
        (self.next() as usize) % n.max(1)
    }

    /// Bell-shaped, about -1 to 1 and most often near 0.
    pub fn bell(&mut self) -> f32 {
        (self.unit() + self.unit() + self.unit()) * 2.0 / 3.0 - 1.0
    }

    /// How far a shot strays, as a share of the aim's radius: half of them stay within
    /// about a sixth of it, and few come near the edge.
    pub fn stray(&mut self) -> f32 {
        self.bell().abs().min(1.0).powf(1.25)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn most_shots_land_near_the_middle_of_the_aim() {
        let mut dice = Dice::new(7);
        let shots: Vec<f32> = (0..100_000).map(|_| dice.stray()).collect();
        let within = |r: f32| shots.iter().filter(|s| **s <= r).count() as f32 / 1e5;
        assert!(shots.iter().all(|s| (0.0..=1.0).contains(s)));
        assert!((0.45..0.55).contains(&within(0.16)), "{}", within(0.16));
        assert!(within(1.0 / 3.0) > 0.75, "{}", within(1.0 / 3.0));
        assert!(within(0.75) < 0.999);
    }
}
