//! How a tank drives. The client runs the same step ahead of the server for
//! the player's own tank, so it depends on nothing but its arguments.

use glam::{Affine3A, FloatExt, Mat3A, Vec2, Vec3};
use tanks_core::{GroundKind, Tank};

use crate::{
    armor::Places,
    geom::{Rect2, approach, facing, turn, wrap},
    ground::Ground,
    gunnery::GRAVITY,
};

/// The steepest grip: tan of about 35 degrees.
const GRIP: f32 = 0.7;
const BRAKE: f32 = 6.0;
/// The drag of a road.
pub(crate) const ROAD: f32 = 0.035;
/// Steps lower than this are climbed.
pub(crate) const STEP: f32 = 0.45;
/// What wheels lose to soft ground, against tracks: resistance and top speed.
const SINK: f32 = 1.8;
const SOFT: f32 = 4.0;
/// How fast it still goes on shot tyres.
const FLAT: f32 = 0.35;
/// Metres the wheels reach down: closer to the ground, the tracks still grip.
const REACH: f32 = 0.12;

#[derive(Clone, Copy, Debug, Default)]
pub struct Steering {
    /// -1 to 1, ahead positive.
    pub throttle: f32,
    /// -1 to 1, left positive.
    pub turn: f32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Body {
    pub pos: Vec3,
    pub yaw: f32,
    /// m/s, ahead positive.
    pub speed: f32,
    /// Radians per second.
    pub spin: f32,
    pub up: Vec3,
    /// m/s upwards. On the ground, as fast as the ground takes it up or down.
    pub rise: f32,
    /// m/s across the hull, right positive. Only a sprung tank slides.
    pub slide: f32,
    /// How fast a sprung tank rocks: radians per second about its right (nose up) and its
    /// back (right side up).
    pub tilt: Vec2,
}

/// What damage leaves of the tank's mobility.
#[derive(Clone, Copy, Debug)]
pub struct Health {
    pub engine: f32,
    pub tracks: bool,
}

/// What engine and brakes do.
pub(crate) struct Drive {
    /// How hard the engine pulls ahead, in m/s².
    pub pull: f32,
    /// How hard it brakes instead.
    pub brake: Option<f32>,
    /// The share of its weight that the ground holds it back with.
    pub drag: f32,
    /// The speed it does not go beyond.
    pub limit: f32,
}

/// Several wheels a side: shot tyres slow a car down but do not stop it.
fn works(tank: &Tank, health: Health) -> bool {
    (health.tracks || tank.shape.tracks.wheeled()) && health.engine > 0.0
}

pub(crate) fn engine(
    tank: &Tank,
    kind: GroundKind,
    speed: f32,
    steering: Steering,
    health: Health,
) -> Drive {
    let stats = &tank.stats;
    let throttle = steering.throttle.clamp(-1.0, 1.0);
    let mut drag = kind.drag();
    let top = if speed >= 0.0 {
        stats.speed
    } else {
        stats.reverse
    };
    let mut top = top / 3.6;
    if tank.shape.tracks.wheeled() {
        let soft = (drag - ROAD).max(0.0) * tank.perks.soft_ground;
        drag += soft * SINK;
        top *= (1.0 - soft * SOFT).max(0.4) * if health.tracks { 1.0 } else { FLAT };
    }
    let braking = throttle == 0.0 || throttle * speed < -0.1 || !works(tank, health);
    let hold = if health.tracks { BRAKE } else { BRAKE * 1.5 };
    let power = stats.power * 1000.0 * health.engine * 0.75;
    // Turning takes its share of the engine.
    let share = 1.0 - 0.35 * steering.turn.abs();
    Drive {
        pull: throttle * power / (tank.shape.mass * speed.abs().max(1.2)) * share,
        brake: braking.then_some(hold),
        drag,
        limit: top * throttle.abs(),
    }
}

/// How fast it is to turn, and how quickly it comes to that.
pub(crate) fn steer(
    tank: &Tank,
    kind: GroundKind,
    speed: f32,
    steering: Steering,
    health: Health,
) -> (f32, f32) {
    let stats = &tank.stats;
    let rate = if works(tank, health) {
        stats.hull_turn.to_radians() * health.engine.max(0.5)
    } else {
        0.0
    };
    let wheeled = tank.shape.tracks.wheeled();
    let mut drag = kind.drag();
    if wheeled {
        drag += (drag - ROAD).max(0.0) * tank.perks.soft_ground * SINK;
    }
    let slow = 1.0 - 0.4 * (speed.abs() / (stats.speed / 3.6)).min(1.0);
    let soft = 1.0 - 2.0 * (drag - ROAD);
    let want = steering.turn.clamp(-1.0, 1.0) * rate * slow * soft;
    // Wheels only turn a car that rolls, and backwards the other way.
    let want = if wheeled {
        let want = if speed < 0.0 { -want } else { want };
        let most = speed.abs() / tank.shape.tracks.turn;
        want.clamp(-most, most)
    } else {
        want
    };
    (want, rate.max(0.5) * 4.0)
}

impl Body {
    pub fn new(ground: &Ground, tank: &Tank, at: Vec2, yaw: f32) -> Self {
        let mut body = Self {
            pos: Vec3::new(at.x, 0.0, at.y),
            yaw,
            speed: 0.0,
            spin: 0.0,
            up: Vec3::Y,
            rise: 0.0,
            slide: 0.0,
            tilt: Vec2::ZERO,
        };
        (body.up, body.pos.y) = body.rest(ground, tank);
        body
    }

    /// A share of the way from here to another place.
    pub fn towards(&self, to: &Self, share: f32) -> Self {
        Self {
            pos: self.pos.lerp(to.pos, share),
            yaw: self.yaw + wrap(to.yaw - self.yaw) * share,
            speed: self.speed.lerp(to.speed, share),
            spin: self.spin.lerp(to.spin, share),
            slide: self.slide.lerp(to.slide, share),
            tilt: self.tilt.lerp(to.tilt, share),
            up: self.up.lerp(to.up, share).normalize(),
            rise: to.rise,
        }
    }

    pub fn flat(&self) -> Vec2 {
        Vec2::new(self.pos.x, self.pos.z)
    }

    pub fn velocity(&self) -> Vec3 {
        let along = Vec3::new(self.slide, 0.0, -self.speed);
        let along = self.frame().transform_vector3(along);
        Vec3::new(along.x, self.rise, along.z)
    }

    pub fn frame(&self) -> Affine3A {
        let f = facing(self.yaw);
        let ahead = Vec3::new(f.x, 0.0, f.y);
        let right = ahead.cross(self.up).normalize();
        let ahead = self.up.cross(right);
        Affine3A::from_mat3_translation(
            Mat3A::from_cols(right.into(), self.up.into(), (-ahead).into()).into(),
            self.pos,
        )
    }

    pub fn outline(&self, tank: &Tank) -> Rect2 {
        let b = &tank.shape.bounds;
        // The gun may reach over things: only the hull collides.
        let long = (tank.shape.tracks.length * 0.6).min((b.max.z - b.min.z) / 2.0);
        let wide = (tank.shape.tracks.gauge + tank.shape.tracks.width) / 2.0;
        Rect2 {
            center: self.flat(),
            half: Vec2::new(wide.max(0.7), long.max(1.0)),
            turn: Vec2::from_angle(self.yaw),
        }
    }

    /// How the tank would lie on the land under its tracks: which way is up for
    /// it, and its height.
    fn rest(&self, ground: &Ground, tank: &Tank) -> (Vec3, f32) {
        let t = Vec2::from_angle(self.yaw);
        let half = Vec2::new(
            tank.shape.tracks.gauge / 2.0,
            tank.shape.tracks.length / 2.0,
        );
        let at = |x: f32, z: f32| {
            let p = self.flat() + turn(half * Vec2::new(x, z), t);
            Vec3::new(p.x, ground.height(p), p.y)
        };
        let [a, b, c, d] = [at(-1.0, -1.0), at(1.0, -1.0), at(-1.0, 1.0), at(1.0, 1.0)];
        let up = (c - b).cross(d - a).normalize();
        let up = if up.y < 0.0 { -up } else { up };
        let corners = (a.y + b.y + c.y + d.y) / 4.0;
        // On a crest the belly rests on the ground between the tracks.
        (up, corners.max(ground.height(self.flat()) - 0.25))
    }

    /// Whether the tracks touch the ground.
    pub fn grounded(&self, ground: &Ground, tank: &Tank) -> bool {
        self.pos.y < self.rest(ground, tank).1 + REACH
    }

    /// Falls, or follows the ground if that is not below it by then.
    fn fall(&mut self, ground: &Ground, tank: &Tank, before: f32, dt: f32) {
        let (up, floor) = self.rest(ground, tank);
        let rise = self.rise - GRAVITY * dt;
        let free = before + rise * dt;
        let share = if free > floor + REACH {
            // In the air it keeps its lie and only slowly drops its nose.
            1.0
        } else {
            10.0
        };
        if free > floor {
            (self.pos.y, self.rise) = (free, rise);
        } else {
            // Only driving over the ground throws it up: being shoved does not.
            let most = self.speed.abs() * 0.7;
            self.rise = ((floor - before) / dt).clamp(-most, most);
            self.pos.y = floor;
        }
        self.up = self.up.lerp(up, (dt * share).min(1.0)).normalize();
    }

    pub fn step(
        &mut self,
        ground: &Ground,
        tank: &Tank,
        steering: Steering,
        health: Health,
        dt: f32,
    ) {
        let before = self.pos.y;
        let touches = self.grounded(ground, tank);
        let kind = ground.kind(self.flat());
        let drive = engine(tank, kind, self.speed, steering, health);

        let climb = self.frame().transform_vector3(Vec3::NEG_Z).y;
        let mut push = -GRAVITY * climb;
        if !touches {
            // Nothing to push against.
        } else if let Some(hold) = drive.brake {
            // Tracks hold on a slope as long as they grip.
            let still = approach(self.speed + push * dt, 0.0, hold * dt);
            self.speed = if climb.abs() > 0.75 {
                self.speed + push * dt
            } else {
                still
            };
        } else {
            let grip = GRAVITY * GRIP * self.up.y;
            push += drive.pull.clamp(-grip, grip);
            push -= self.speed.signum() * GRAVITY * drive.drag;
            self.speed += push * dt;
            if self.speed.abs() > drive.limit {
                self.speed = approach(self.speed, drive.limit * self.speed.signum(), 3.0 * dt);
            }
        }

        let (want, quick) = steer(tank, kind, self.speed, steering, health);
        if touches {
            self.spin = approach(self.spin, want, quick * dt);
        }
        self.yaw = crate::geom::wrap(self.yaw + self.spin * dt);

        let ahead = facing(self.yaw);
        let way = ahead * (self.speed * dt * self.up.y);
        self.pos += Vec3::new(way.x, 0.0, way.y);
        self.collide(ground, tank);
        self.fall(ground, tank, before, dt);
    }

    fn collide(&mut self, ground: &Ground, tank: &Tank) {
        let edge = ground.map.half() - 6.0;
        let inside = self.flat().clamp(Vec2::splat(-edge), Vec2::splat(edge));
        if inside != self.flat() {
            self.speed *= 0.5;
            (self.pos.x, self.pos.z) = (inside.x, inside.y);
        }
        for _ in 0..3 {
            let Some((push, _)) = self.deepest(ground, tank) else {
                break;
            };
            self.shove(push);
        }
    }

    /// The push out of what it stands deepest in, and that.
    pub(crate) fn deepest(&self, ground: &Ground, tank: &Tank) -> Option<(Vec2, Rect2)> {
        let height = tank.shape.bounds.max.y;
        let mine = self.outline(tank);
        let mut deepest: Option<(Vec2, Rect2)> = None;
        ground.near(mine.center, mine.half.length(), |b| {
            let (low, high) = (b.center.y - b.half.y, b.center.y + b.half.y);
            if high < self.pos.y + STEP || low > self.pos.y + height {
                return;
            }
            let block = Rect2 {
                center: Vec2::new(b.center.x, b.center.z),
                half: Vec2::new(b.half.x, b.half.z),
                turn: b.turn,
            };
            if let Some(push) = mine.push_out(&block)
                && deepest.is_none_or(|d| push.length() > d.0.length())
            {
                deepest = Some((push, block));
            }
        });
        deepest
    }

    /// Moves the tank aside.
    pub fn nudge(&mut self, push: Vec2) {
        self.pos += Vec3::new(push.x, 0.0, push.y);
    }

    /// Pushes the tank aside, taking the speed that ran against the push.
    fn shove(&mut self, push: Vec2) {
        self.nudge(push);
        let against = facing(self.yaw).dot(push.normalize_or_zero()) * self.speed.signum();
        if against < 0.0 {
            self.speed *= 1.0 - against.abs().min(1.0) * 0.6;
        }
    }
}

/// Where every part of a tank stands. `guns` are (yaw, pitch).
pub fn places(tank: &Tank, frame: Affine3A, turrets: &[f32], guns: &[(f32, f32)]) -> Places {
    let mut out = Places {
        hull: frame,
        ..Default::default()
    };
    for (i, t) in tank.shape.turrets.iter().enumerate() {
        let parent = if t.parent < 0 {
            frame
        } else {
            out.turrets[t.parent as usize]
        };
        let yaw = turrets.get(i).copied().unwrap_or(0.0);
        out.turrets
            .push(parent * Affine3A::from_translation(t.pos) * Affine3A::from_rotation_y(yaw));
    }
    for (i, g) in tank.shape.guns.iter().enumerate() {
        let parent = if g.turret < 0 {
            frame
        } else {
            out.turrets[g.turret as usize]
        };
        let (yaw, pitch) = guns.get(i).copied().unwrap_or_default();
        out.guns.push(
            parent
                * Affine3A::from_translation(g.pos)
                * Affine3A::from_rotation_y(yaw)
                * Affine3A::from_rotation_x(pitch),
        );
    }
    out
}
