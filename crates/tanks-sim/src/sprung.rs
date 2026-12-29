//! Driving with weight: the hull stands on springs, leans, dips and slides, and what it
//! runs into turns it round. The rule `sprung` picks this over the plain driving in
//! `drive.rs`. All forces are per kilogram of the tank, so they are accelerations.

use glam::{Mat3, Quat, Vec2, Vec3, Vec3Swizzles};
use tanks_core::Tank;

use crate::{
    drive::{Body, Health, ROAD, STEP, Steering, engine, steer},
    geom::{Rect2, approach, unturn, yaw_of},
    ground::Ground,
    gunnery::GRAVITY,
};

/// The longest step the springs take, in seconds.
const TICK: f32 = 1.0 / 90.0;
/// Wheels on each side.
const WHEELS: usize = 5;
/// Metres the springs give under the tank's own weight.
const SAG: f32 = 0.2;
/// Metres from there until they are pressed flat, and how much stiffer it is then.
const TRAVEL: f32 = 0.2;
const STOP: f32 = 5.0;
/// Share of the damping that lets nothing swing.
const DAMP: f32 = 0.25;
/// The same while they stretch again, and when they are pressed to the stop: a tank lands
/// with a thud and does not leap up again.
const REBOUND: f32 = 0.6;
const THUD: f32 = 1.6;
/// The most that one wheel carries, in shares of what it does standing.
const MOST: f32 = 7.0;
/// Grip of the tracks along and across, and across once they slide.
const ALONG: f32 = 0.7;
const ACROSS: f32 = 0.95;
const SLIDING: f32 = 0.8;
/// Metres the front and the end of a track are above the ground, and how far beyond the wheels.
const NOSE: Vec2 = Vec2::new(0.45, 0.45);
/// Metres under the hull.
const BELLY: f32 = 0.4;
/// Metres that ruts and clods stand out at the most, on the softest ground and for each
/// share of drag above a road's.
const ROUGH: f32 = 0.13;
const ROUGHER: f32 = 2.6;
/// The up of a tank that is helped up again, and that it never tips below.
const TIPPY: f32 = 0.7;
const LEAST: f32 = 0.4;
/// Metres below its middle at which the hull meets walls.
const LOW: f32 = 0.3;
/// How far things bounce off each other, and how much they rub.
const BOUNCE: f32 = 0.1;
const RUB: f32 = 0.25;

/// What the springs need to know of a tank.
struct Frame {
    /// Height of its middle of mass.
    middle: f32,
    /// How hard it is to turn about its right, up and back.
    inertia: Vec3,
    /// Half the gauge, and half the length of the tracks on the ground.
    half: Vec2,
}

impl Frame {
    fn of(tank: &Tank) -> Self {
        let (b, t) = (&tank.shape.bounds, &tank.shape.tracks);
        let tall = b.max.y.clamp(1.2, 3.5);
        let long = t.length * 1.3;
        let wide = t.gauge + t.width;
        let of = |a: f32, b: f32| (a * a + b * b) / 12.0;
        let half = Vec2::new(t.gauge, t.length) / 2.0;
        Self {
            // Short or narrow ones would tip over by braking or turning.
            middle: (tall * 0.38).min(half.x * 0.7).min(half.y * 0.5),
            inertia: Vec3::new(of(tall, long), of(long, wide), of(tall, wide)),
            half,
        }
    }
}

/// Ruts and clods, which the map's heights are too coarse for: metres above or below them.
/// The same for whoever asks, so that a client guesses right.
fn bump(ground: &Ground, at: Vec2) -> f32 {
    let deep = ((ground.kind(at).drag() - ROAD) * ROUGHER).clamp(0.0, ROUGH);
    if deep <= 0.0 {
        return 0.0;
    }
    let wave = |x: f32, y: f32, far: f32| (at.dot(Vec2::new(x, y)) + far).sin();
    // Waves of about 8, 5 and 3 metres that cross each other.
    let bend = wave(0.13, 0.21, 0.0) * 2.0;
    let all = wave(0.62, 0.48, bend) + wave(-0.7, 1.05, 1.3 - bend) + 0.6 * wave(1.9, -0.9, bend);
    deep * all / 2.0
}

/// Low things that wheels climb: what stands higher is a wall.
struct Steps(Vec<(Rect2, f32)>);

impl Steps {
    fn near(ground: &Ground, body: &Body, reach: f32) -> Self {
        let mut all = Vec::new();
        ground.near(body.flat(), reach, |b| {
            let (low, high) = (b.center.y - b.half.y, b.center.y + b.half.y);
            if high < body.pos.y + STEP && low < body.pos.y + STEP {
                let half = b.half.xz();
                all.push((
                    Rect2 {
                        center: b.center.xz(),
                        half,
                        turn: b.turn,
                    },
                    high,
                ));
            }
        });
        Self(all)
    }

    /// The height at a place, with what lies there. Edges are ramps for a wheel.
    fn height(&self, at: Vec2, land: f32) -> f32 {
        let tops = self.0.iter().map(|(r, high)| {
            let off = unturn(at - r.center, r.turn).abs() - r.half;
            let share = 1.0 - (off.max_element() / 0.5).clamp(0.0, 1.0);
            land + (high - land).max(0.0) * share
        });
        tops.fold(land, f32::max)
    }
}

impl Body {
    /// Which way right, up and back are.
    fn axes(&self) -> Mat3 {
        Mat3::from(self.frame().matrix3)
    }

    pub(crate) fn step_sprung(
        &mut self,
        ground: &Ground,
        tank: &Tank,
        steering: Steering,
        health: Health,
        dt: f32,
    ) {
        let frame = Frame::of(tank);
        let steps = Steps::near(ground, self, tank.shape.tracks.length);
        let count = (dt / TICK).ceil().max(1.0);
        for _ in 0..count as usize {
            self.spring(ground, tank, &frame, &steps, steering, health, dt / count);
        }
        self.meet_walls(ground, tank, &frame);
    }

    #[allow(clippy::too_many_arguments)]
    fn spring(
        &mut self,
        ground: &Ground,
        tank: &Tank,
        frame: &Frame,
        steps: &Steps,
        steering: Steering,
        health: Health,
        dt: f32,
    ) {
        let axes = self.axes();
        let mut vel = self.velocity();
        let mut spin = Vec3::new(self.tilt.x, self.spin, self.tilt.y);
        let mass = self.pos + axes.y_axis * frame.middle;

        let share = 1.0 / (2 * WHEELS) as f32;
        let stiff = GRAVITY / SAG * share;
        let damp = 2.0 * (stiff * share).sqrt();
        let (mut force, mut twist) = (Vec3::NEG_Y * GRAVITY, Vec3::ZERO);
        let (mut load, mut up) = (0.0, Vec3::ZERO);
        let mut press = |at: Vec3, sag: f32| {
            let arm = axes * at - axes.y_axis * frame.middle;
            let p = mass + arm;
            let (land, normal) = ground.surface(p.xz());
            let deep = steps.height(p.xz(), land) + bump(ground, p.xz()) - p.y + sag;
            if deep <= 0.0 {
                return;
            }
            let own = vel + (axes * spin).cross(arm);
            let hard = (deep - sag - TRAVEL).max(0.0) * (STOP - 1.0);
            let away = own.dot(normal);
            let slow = if hard > 0.0 {
                THUD
            } else if away > 0.0 {
                REBOUND
            } else {
                DAMP
            };
            let push = stiff * (deep + hard) - damp * slow * away;
            let push = push.clamp(0.0, GRAVITY * share * MOST);
            force += normal * push;
            twist += axes.transpose() * arm.cross(normal * push);
            load += push;
            up += normal * push;
        };
        for side in [-1.0, 1.0] {
            let x = side * frame.half.x;
            for w in 0..WHEELS {
                let along = w as f32 / (WHEELS - 1) as f32 * 2.0 - 1.0;
                press(Vec3::new(x, 0.0, along * frame.half.y), SAG);
            }
            for end in [-1.0, 1.0] {
                press(Vec3::new(x, NOSE.y, end * (frame.half.y + NOSE.x)), 0.0);
            }
        }
        for along in [-0.6, 0.0, 0.6] {
            press(Vec3::new(0.0, BELLY, along * frame.half.y), 0.0);
        }

        let touches = (load / GRAVITY).min(1.0);
        if touches > 0.02 {
            let up = up.normalize_or(Vec3::Y);
            let ahead = (-axes.z_axis).reject_from(up).normalize_or(-axes.z_axis);
            let right = ahead.cross(up);
            let speed = vel.dot(ahead);
            let kind = ground.kind(self.flat());
            let drive = engine(tank, kind, speed, steering, health);

            // What it takes to go just as fast as wanted, within the grip.
            let need = |way: Vec3, want: f32| (want - vel.dot(way)) / dt - force.dot(way);
            let grip = load * ALONG;
            let along = match drive.brake {
                Some(most) => need(ahead, 0.0).clamp(-most * touches, most * touches),
                None => {
                    let pull = drive.pull.clamp(-grip, grip);
                    let still = need(ahead, 0.0);
                    let drag = drive.drag * load;
                    let most = drive.limit * drive.pull.signum();
                    let mut a = pull - speed.signum() * drag;
                    if speed.abs() < 0.05 && pull.abs() < drag {
                        a = still.clamp(-drag, drag);
                    }
                    // Beyond its top speed the engine only holds back.
                    let to = need(ahead, most);
                    if speed.abs() > drive.limit {
                        to.clamp(-3.0 * touches, 3.0 * touches)
                    } else if drive.pull > 0.0 {
                        a.min(to)
                    } else {
                        a.max(to)
                    }
                }
            };
            let hold = need(right, 0.0);
            let across = if hold.abs() > load * ACROSS {
                load * SLIDING * hold.signum()
            } else {
                hold
            };
            let rub = ahead * along + right * across;
            force += rub;
            twist += axes.transpose() * (-up * frame.middle).cross(rub);

            let (want, quick) = steer(tank, kind, speed, steering, health);
            spin.y = approach(spin.y, want, quick * dt * touches);
        }

        // Near to tipping over, something helps it up again.
        if axes.y_axis.y < TIPPY {
            let back = axes.transpose() * axes.y_axis.cross(Vec3::Y);
            let far = (TIPPY - axes.y_axis.y) / (TIPPY - LEAST);
            twist += back * frame.inertia * 25.0 * far;
            spin -= spin * (2.0 * far * dt).min(1.0) * Vec3::new(1.0, 0.0, 1.0);
        }

        vel += force * dt;
        let turned = twist / frame.inertia * dt;
        spin += Vec3::new(turned.x, 0.0, turned.z);
        let mass = mass + vel * dt;
        let about = axes * spin;
        let now = Mat3::from_quat(Quat::from_scaled_axis(about * dt)) * axes;
        let mut up = now.y_axis.normalize();
        if up.y < LEAST {
            let flat = up.xz().normalize_or(Vec2::X) * (1.0 - LEAST * LEAST).sqrt();
            up = Vec3::new(flat.x, LEAST, flat.y);
            (spin.x, spin.z) = (0.0, 0.0);
        }
        self.up = up;
        self.yaw = yaw_of(Vec3::Y.cross(now.x_axis).xz());
        self.pos = mass - up * frame.middle;
        self.spin = spin.y;
        self.tilt = Vec2::new(spin.x, spin.z);
        self.set_velocity(vel);
    }

    /// Keeps `vel` as speeds along the hull, across it and upwards.
    pub(crate) fn set_velocity(&mut self, vel: Vec3) {
        let axes = self.axes();
        let (a, r) = (-axes.z_axis.xz(), axes.x_axis.xz());
        let whole = a.perp_dot(r);
        let v = vel.xz();
        self.speed = v.perp_dot(r) / whole;
        self.slide = a.perp_dot(v) / whole;
        self.rise = vel.y;
    }

    fn meet_walls(&mut self, ground: &Ground, tank: &Tank, frame: &Frame) {
        let edge = ground.map.half() - 6.0;
        let inside = self.flat().clamp(Vec2::splat(-edge), Vec2::splat(edge));
        if inside != self.flat() {
            let way = (inside - self.flat()).normalize();
            self.nudge(inside - self.flat());
            self.strike(way, inside, 0.0, frame);
        }
        for _ in 0..3 {
            let Some((push, wall)) = self.deepest(ground, tank) else {
                break;
            };
            let at = meeting(&self.outline(tank), &wall);
            self.nudge(push);
            self.strike(push.normalize_or_zero(), at, 0.0, frame);
        }
    }

    /// How much a push of 1 along `way` at `at` changes its speed there.
    fn yields(&self, way: Vec2, at: Vec2, frame: &Frame) -> f32 {
        let turn = twist(at - self.flat(), way);
        1.0 + turn * turn / frame.inertia.y
    }

    /// Its speed on the ground at a place.
    fn speed_at(&self, at: Vec2) -> Vec2 {
        let arm = at - self.flat();
        self.velocity().xz() + Vec2::new(arm.y, -arm.x) * self.spin
    }

    /// Stops what runs against `way` at `at`, down to `common` m/s along it.
    fn strike(&mut self, way: Vec2, at: Vec2, common: f32, frame: &Frame) {
        let own = self.speed_at(at);
        let into = common - own.dot(way);
        if into <= 0.0 {
            return;
        }
        let hit = into * (1.0 + BOUNCE) / self.yields(way, at, frame);
        let aside = way.perp();
        let along = own.dot(aside) / self.yields(aside, at, frame);
        let rub = -along.clamp(-hit * RUB, hit * RUB);
        self.kick(way * hit + aside * rub, at, frame);
    }

    /// Changes its speed at once by `push` at a place on the hull.
    fn kick(&mut self, push: Vec2, at: Vec2, frame: &Frame) {
        let vel = self.velocity() + Vec3::new(push.x, 0.0, push.y);
        self.spin += twist(at - self.flat(), push) / frame.inertia.y;
        self.jolt(Vec3::new(push.x, 0.0, push.y), -LOW, frame);
        self.set_velocity(vel);
    }

    /// Tips the hull by a push `above` its middle, without moving it.
    fn jolt(&mut self, push: Vec3, above: f32, frame: &Frame) {
        let axes = self.axes();
        let turn = axes.transpose() * (axes.y_axis * above).cross(push) / frame.inertia;
        self.tilt += Vec2::new(turn.x, turn.z);
        self.tilt = self.tilt.clamp_length_max(1.5);
    }

    /// What firing does to the hull: `push` is the change of speed, `high` where the gun is.
    pub(crate) fn recoil(&mut self, tank: &Tank, push: Vec3, high: f32) {
        let frame = Frame::of(tank);
        self.jolt(push, high - frame.middle, &frame);
    }
}

/// How much a push at `arm` turns something to the left.
fn twist(arm: Vec2, push: Vec2) -> f32 {
    arm.y * push.x - arm.x * push.y
}

/// About where two rectangles touch.
fn meeting(a: &Rect2, b: &Rect2) -> Vec2 {
    let corners = |r: &Rect2| {
        let r = *r;
        [(-1.0, -1.0), (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0)]
            .map(|(x, y)| r.center + crate::geom::turn(r.half * Vec2::new(x, y), r.turn))
    };
    let within = |p: Vec2, r: &Rect2| {
        unturn(p - r.center, r.turn)
            .abs()
            .cmple(r.half + 0.01)
            .all()
    };
    let mine = corners(a).into_iter().filter(|p| within(*p, b));
    let theirs = corners(b).into_iter().filter(|p| within(*p, a));
    let (sum, n) = mine
        .chain(theirs)
        .fold((Vec2::ZERO, 0.0), |s, p| (s.0 + p, s.1 + 1.0));
    if n > 0.0 {
        sum / n
    } else {
        (a.center + b.center) / 2.0
    }
}

/// Two tanks that touch: they push each other apart, and turn by it. `way` leads from the
/// second to the first.
pub(crate) fn collide(a: (&mut Body, &Tank), b: (&mut Body, &Tank), way: Vec2) {
    let (fa, fb) = (Frame::of(a.1), Frame::of(b.1));
    let (m, n) = (a.1.shape.mass, b.1.shape.mass);
    let at = meeting(&a.0.outline(a.1), &b.0.outline(b.1));
    let closing = b.0.speed_at(at) - a.0.speed_at(at);
    let into = closing.dot(way);
    if into <= 0.0 {
        return;
    }
    let give = |way: Vec2| a.0.yields(way, at, &fa) / m + b.0.yields(way, at, &fb) / n;
    let hit = into * (1.0 + BOUNCE) / give(way);
    let aside = way.perp();
    let rub = (closing.dot(aside) / give(aside)).clamp(-hit * RUB, hit * RUB);
    let push = way * hit + aside * rub;
    a.0.kick(push / m, at, &fa);
    b.0.kick(-push / n, at, &fb);
}
