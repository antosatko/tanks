//! How a tank drives. The client runs the same step ahead of the server for
//! the player's own tank, so it depends on nothing but its arguments.

use glam::{Affine3A, Mat3A, Vec2, Vec3};
use tanks_core::Tank;

use crate::{
    armor::Places,
    geom::{Rect2, approach, facing, turn},
    ground::Ground,
    gunnery::GRAVITY,
};

/// The steepest grip: tan of about 35 degrees.
const GRIP: f32 = 0.7;
const BRAKE: f32 = 6.0;
/// The drag of a road.
const ROAD: f32 = 0.035;
/// Steps lower than this are climbed.
const STEP: f32 = 0.45;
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
}

/// What damage leaves of the tank's mobility.
#[derive(Clone, Copy, Debug)]
pub struct Health {
    pub engine: f32,
    pub tracks: bool,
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
        };
        (body.up, body.pos.y) = body.rest(ground, tank);
        body
    }

    pub fn flat(&self) -> Vec2 {
        Vec2::new(self.pos.x, self.pos.z)
    }

    pub fn velocity(&self) -> Vec3 {
        let along = self.frame().transform_vector3(Vec3::NEG_Z) * self.speed;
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
        let stats = &tank.stats;
        let throttle = steering.throttle.clamp(-1.0, 1.0);
        let before = self.pos.y;
        let touches = self.grounded(ground, tank);
        // Several wheels a side: shot tyres slow it down but do not stop it.
        let wheeled = tank.shape.tracks.wheeled();
        let works = (health.tracks || wheeled) && health.engine > 0.0;
        let drag = ground.kind(self.flat()).drag();
        let mut top = if self.speed >= 0.0 {
            stats.speed
        } else {
            stats.reverse
        } / 3.6;
        let soft = (drag - ROAD).max(0.0) * tank.perks.soft_ground;
        let mut drag = drag;
        if wheeled {
            drag += soft * SINK;
            top *= (1.0 - soft * SOFT).max(0.4) * if health.tracks { 1.0 } else { FLAT };
        }

        let climb = self.frame().transform_vector3(Vec3::NEG_Z).y;
        let mut push = -GRAVITY * climb;
        let braking = throttle == 0.0 || throttle * self.speed < -0.1 || !works;
        if !touches {
            // Nothing to push against.
        } else if braking {
            // Tracks hold on a slope as long as they grip.
            let hold = if health.tracks { BRAKE } else { BRAKE * 1.5 };
            let still = approach(self.speed + push * dt, 0.0, hold * dt);
            self.speed = if climb.abs() > 0.75 {
                self.speed + push * dt
            } else {
                still
            };
        } else {
            let power = stats.power * 1000.0 * health.engine * 0.75;
            let pull = power / (tank.shape.mass * self.speed.abs().max(1.2));
            // Turning takes its share of the engine.
            let share = 1.0 - 0.35 * steering.turn.abs();
            push += throttle * (pull * share).min(GRAVITY * GRIP * self.up.y);
            push -= self.speed.signum() * GRAVITY * drag;
            self.speed += push * dt;
            let limit = top * throttle.abs();
            if self.speed.abs() > limit {
                self.speed = approach(self.speed, limit * self.speed.signum(), 3.0 * dt);
            }
        }

        let rate = if works {
            stats.hull_turn.to_radians() * health.engine.max(0.5)
        } else {
            0.0
        };
        let slow = 1.0 - 0.4 * (self.speed.abs() / (stats.speed / 3.6)).min(1.0);
        let soft = 1.0 - 2.0 * (drag - ROAD);
        let want = steering.turn.clamp(-1.0, 1.0) * rate * slow * soft;
        // Wheels only turn a car that rolls, and backwards the other way.
        let want = if wheeled {
            let want = if self.speed < 0.0 { -want } else { want };
            let most = self.speed.abs() / tank.shape.tracks.turn;
            want.clamp(-most, most)
        } else {
            want
        };
        if touches {
            self.spin = approach(self.spin, want, rate.max(0.5) * 4.0 * dt);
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
        let height = tank.shape.bounds.max.y;
        for _ in 0..3 {
            let mine = self.outline(tank);
            let mut deepest = Vec2::ZERO;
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
                    && push.length() > deepest.length()
                {
                    deepest = push;
                }
            });
            if deepest == Vec2::ZERO {
                break;
            }
            self.shove(deepest);
        }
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
