//! How hard bots play their class with the tank they have. Everything here comes from what a player has,
//! too: the figures of its own tank, those of the enemies' types, and what its team sees.

use glam::{Vec2, Vec3};
use tanks_core::Class;

use super::{Mark, aim};
use crate::{battle::Battle, ground::Ground, gunnery, nav::above, vehicle::Vehicle};

/// Shots stray like this, as shares of the aim's radius: a third of them about so far each.
const RINGS: [(f32, usize); 3] = [(0.036, 1), (0.155, 3), (0.38, 4)];

/// The share of a shell's damage to expect of a shot laid on `at` with an aim `wide` metres in radius there.
pub(super) fn expected(
    me: &Vehicle,
    them: &Vehicle,
    from: Vec3,
    at: Vec3,
    shell: u8,
    wide: f32,
) -> f32 {
    let dir = (at - from).normalize_or(Vec3::NEG_Z);
    let side = dir.cross(Vec3::Y).normalize_or(Vec3::X);
    let up = side.cross(dir);
    RINGS
        .iter()
        .map(|(far, count)| {
            let one = |k: usize| {
                let a = (k as f32 / *count as f32 + far) * std::f32::consts::TAU;
                let off = Vec2::from_angle(a) * *far * wide;
                aim::through(me, them, from, at + side * off.x + up * off.y, shell)
            };
            (0..*count).map(one).sum::<f32>() / *count as f32 / RINGS.len() as f32
        })
        .sum()
}

/// Whether to pull the trigger now: what it expects of the shot as the gun lies, against what
/// it would gain by letting the aim close, less the fire it would lose by then.
pub(super) fn fires(
    me: &Vehicle,
    them: &Vehicle,
    mark: &Mark,
    from: Vec3,
    at: Vec3,
    aimed: Vec3,
) -> bool {
    let stats = &me.tank.stats.guns[0];
    let distance = from.distance(at);
    let (dir, _) = gunnery::lay(from, aimed, me.shell(0).velocity);
    let lies = at + (me.bore(0) - dir) * distance;
    let wide = me.spread(0) * distance / 100.0;
    let now = expected(me, them, from, lies, mark.shell, wide);
    if now < 0.1 {
        return false;
    }
    // In one cycle it fires the whole magazine.
    let rate = now * stats.burst.max(1) as f32 / stats.reload.max(0.1);
    [0.3, 0.9].iter().all(|share| {
        let wait = stats.aim_time * share;
        let closed = (wide * 3f32.powf(-share)).max(stats.dispersion * distance / 100.0);
        now >= expected(me, them, from, at, mark.shell, closed) - wait * rate
    })
}

/// Whether a tank on the move should stand to shoot: its gun is about to be ready, and standing makes
/// the shot much better than driving on.
pub(super) fn halts(me: &Vehicle, them: &Vehicle, mark: &Mark, from: Vec3, at: Vec3) -> bool {
    let stats = &me.tank.stats.guns[0];
    let distance = from.distance(at);
    let here = |bloom: f32| {
        expected(
            me,
            them,
            from,
            at,
            mark.shell,
            stats.dispersion * bloom * distance / 100.0,
        )
    };
    let still = here(1.3);
    let speed = (me.body.speed.abs() / (me.tank.stats.speed / 3.6)).min(1.0);
    let driven = (me.tank.stats.moving_spread.powi(2) - 1.0).max(0.0).sqrt() * speed.max(0.6);
    still > 0.25 && still > 1.15 * here((1.0 + driven * driven).sqrt())
}

/// Whether a class lives by not being seen and by the reach of its gun.
pub(super) fn distant(class: Class) -> bool {
    matches!(class, Class::Td | Class::Spg)
}

/// Square metres of cover that a place too near or too far for the class is worth giving up.
pub(super) fn ring(class: Class, distance: f32) -> f32 {
    let (near, far) = match class {
        Class::Light => (150.0, 260.0),
        Class::Medium => (90.0, 200.0),
        Class::Heavy => (30.0, 200.0),
        Class::Td => (230.0, 420.0),
        Class::Spg => (250.0, 450.0),
    };
    3.0 * ((near - distance).max(0.0) / near + (distance - far).max(0.0) / far)
}

/// How open the land is, in squares: 0 between houses, 1 in a bare field.
pub(super) struct Open {
    squares: Vec<f32>,
    across: i32,
    half: f32,
}

impl Open {
    const WIDE: f32 = 12.0;

    pub fn new(ground: &Ground) -> Self {
        let half = ground.map.half();
        let across = (half * 2.0 / Self::WIDE).ceil() as i32;
        let one = |i: i32| {
            let at =
                Vec2::new((i % across) as f32 + 0.5, (i / across) as f32 + 0.5) * Self::WIDE - half;
            let eye = above(ground, at, 2.0);
            let rays = (0..12).map(|k| {
                let d = Vec2::from_angle(k as f32 * std::f32::consts::TAU / 12.0);
                ground
                    .ray(eye, Vec3::new(d.x, 0.0, d.y), 200.0)
                    .map_or(200.0, |m| m.distance)
            });
            rays.sum::<f32>() / 2400.0
        };
        Self {
            squares: (0..across * across).map(one).collect(),
            across,
            half,
        }
    }

    pub fn at(&self, at: Vec2) -> f32 {
        let c = ((at + self.half) / Self::WIDE).floor().as_ivec2();
        if c.min_element() < 0 || c.max_element() >= self.across {
            return 1.0;
        }
        self.squares[(c.y * self.across + c.x) as usize]
    }
}

/// Whether so few tanks are left, as everybody sees in the list, that routes and flanks mean nothing.
pub(super) fn late(battle: &Battle) -> bool {
    let left = |t: u8| {
        battle
            .vehicles
            .iter()
            .filter(|v| v.alive() && v.team == t)
            .count()
    };
    left(0).min(left(1)) <= 3 || battle.time > 360.0
}
