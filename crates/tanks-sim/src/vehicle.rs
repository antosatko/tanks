//! One tank in a battle: its state, turrets, guns and modules.

use std::sync::Arc;

use glam::{Mat3A, Vec2, Vec3, Vec3A};
use serde::{Deserialize, Serialize};
use tanks_core::{GunKind, ModuleKind, Tank, tank::ShellStats};

use crate::{
    armor::{Armor, Node, Places},
    drive::{self, Body, Health, Steering},
    geom::{approach, wrap, yaw_of},
    ground::Ground,
    gunnery,
    record::Log,
};

/// Seconds for which a shot gives a tank away.
pub const FLASH: f32 = 4.0;
/// How much wider the aim gets at most.
const WIDEST: f32 = 6.0;

/// What a player or bot wants the tank to do.
#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize, PartialEq)]
pub struct Input {
    pub throttle: f32,
    pub turn: f32,
    /// The place in the world the guns should hit.
    pub aim: Vec3,
    /// Fires the main guns: every gun of the first one's calibre.
    pub fire: bool,
    /// Fires all others.
    pub fire_second: bool,
    /// Which of the main gun's shells to load. The others load the same kind, if they have it.
    pub shell: u8,
    /// Fills up a magazine that is partly used.
    pub reload: bool,
    /// Keeps turrets and guns where they are.
    pub hold: bool,
}

#[derive(Clone, Debug)]
pub struct Gun {
    pub yaw: f32,
    pub pitch: f32,
    /// Seconds until it can fire.
    pub reload: f32,
    pub burst_left: u32,
    pub ammo: u32,
    pub shell: u8,
    /// How many times wider than fully aimed.
    pub bloom: f32,
}

#[derive(Clone, Copy, Debug)]
pub struct Module {
    pub kind: ModuleKind,
    pub full: f32,
    pub hp: f32,
    /// Set at 0 hit points, until it is mended to half.
    pub broken: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Shape {
    Whole,
    Damaged,
    Broken,
}

impl Module {
    pub fn shape(&self) -> Shape {
        if self.broken {
            Shape::Broken
        } else if self.hp < self.full * 0.5 {
            Shape::Damaged
        } else {
            Shape::Whole
        }
    }
}

#[derive(Clone)]
pub struct Vehicle {
    pub tank: Arc<Tank>,
    pub armor: Arc<Armor>,
    pub name: String,
    pub team: u8,
    pub bot: bool,
    pub body: Body,
    /// Whether it drives on springs (`sprung.rs`).
    pub sprung: bool,
    pub turrets: Vec<f32>,
    pub guns: Vec<Gun>,
    pub modules: Vec<Module>,
    pub hp: f32,
    /// Seconds it burns on.
    pub fire: f32,
    /// Who set it on fire.
    pub fire_by: u8,
    /// What the fire did since it was last told: that happens once a second.
    pub burnt: f32,
    /// The enemy whose shell last struck it, the way it came from, and when.
    pub shot: Option<(u8, Vec3, f32)>,
    /// Seconds under water.
    pub drowning: f32,
    pub input: Input,
    /// Seconds since its last shot.
    pub quiet: f32,
    /// Seconds the enemy still sees it.
    pub seen: f32,
    pub damage_done: f32,
    pub kills: u32,
    /// For balancing.
    pub log: Log,
    pub places: Places,
}

impl Vehicle {
    pub fn new(
        ground: &Ground,
        tank: Arc<Tank>,
        armor: Arc<Armor>,
        name: String,
        team: u8,
        bot: bool,
        at: Vec2,
        yaw: f32,
    ) -> Self {
        let body = Body::new(ground, &tank, at, yaw);
        let guns = tank.stats.guns.iter().map(|g| Gun {
            yaw: 0.0,
            pitch: 0.0,
            reload: 0.0,
            burst_left: g.burst,
            ammo: g.ammo,
            shell: 0,
            bloom: WIDEST,
        });
        let modules = ModuleKind::ALL.iter().filter_map(|kind| {
            let full = tank.stats.modules.get(kind).copied()?;
            Some(Module {
                kind: *kind,
                full,
                hp: full,
                broken: false,
            })
        });
        let (guns, modules) = (guns.collect(), modules.collect());
        let mut v = Self {
            armor,
            name,
            team,
            bot,
            body,
            sprung: false,
            // Some rest facing the side or the rear.
            turrets: tank.shape.turrets.iter().map(|t| t.rest()).collect(),
            guns,
            modules,
            hp: tank.stats.hp,
            fire: 0.0,
            fire_by: 0,
            burnt: 0.0,
            shot: None,
            drowning: 0.0,
            input: Input::default(),
            quiet: 99.0,
            seen: 0.0,
            damage_done: 0.0,
            kills: 0,
            log: Log::default(),
            places: Places::default(),
            tank,
        };
        v.input.aim = body.pos + body.velocity() + v.ahead() * 200.0;
        v.place();
        v
    }

    pub fn alive(&self) -> bool {
        self.hp > 0.0
    }

    pub fn ahead(&self) -> Vec3 {
        self.body.frame().transform_vector3(Vec3::NEG_Z)
    }

    /// The middle of its body.
    pub fn center(&self) -> Vec3 {
        let b = &self.tank.shape.bounds;
        self.body
            .frame()
            .transform_point3(Vec3::Y * (b.min.y + b.max.y) * 0.45)
    }

    /// Where its commander looks from.
    pub fn eye(&self) -> Vec3 {
        self.body
            .frame()
            .transform_point3(Vec3::Y * (self.tank.shape.bounds.max.y + 0.1))
    }

    pub fn module(&self, kind: ModuleKind) -> Shape {
        let found = self.modules.iter().find(|m| m.kind == kind);
        found.map_or(Shape::Whole, Module::shape)
    }

    pub fn health(&self) -> Health {
        let engine = match self.module(ModuleKind::Engine) {
            Shape::Whole => 1.0,
            Shape::Damaged => 0.5,
            Shape::Broken => 0.0,
        };
        let broken = |k| self.module(k) == Shape::Broken;
        Health {
            engine,
            tracks: !broken(ModuleKind::TrackL) && !broken(ModuleKind::TrackR),
        }
    }

    /// How far a gun turns right and left of the bow with all it stands on, in
    /// radians. None if it turns all the way round.
    pub fn arc(&self, gun: usize) -> Option<[f32; 2]> {
        let shape = &self.tank.shape;
        let gun = shape.guns.get(gun)?;
        let ([mut low, mut high], mut on) = (gun.yaw, gun.turret);
        while on >= 0 {
            let t = &shape.turrets[on as usize];
            (low, high, on) = (low + t.yaw[0], high + t.yaw[1], t.parent);
        }
        (high - low < 359.0).then(|| [low.to_radians(), high.to_radians()])
    }

    /// Where a place is from a gun, as an angle off the bow; positive is left.
    pub fn bearing(&self, gun: usize, at: Vec3) -> f32 {
        let to = at - Vec3::from(self.places.guns[gun].translation);
        wrap(yaw_of(Vec2::new(to.x, to.z)) - self.body.yaw)
    }

    /// Whether a gun answers to the first trigger.
    pub fn is_main(&self, gun: usize) -> bool {
        self.tank.is_main(gun)
    }

    pub fn shell(&self, gun: usize) -> &ShellStats {
        let shells = &self.tank.stats.guns[gun].shells;
        &shells[(self.guns[gun].shell as usize).min(shells.len() - 1)]
    }

    pub fn muzzle(&self, gun: usize) -> Vec3 {
        let shape = &self.tank.shape.guns[gun];
        let mut at = shape.muzzle;
        if !shape.tubes.is_empty() {
            let [x, y] = shape.tubes[self.guns[gun].burst_left as usize % shape.tubes.len()];
            at += Vec3::new(x, y, 0.0);
        } else if shape.kind == GunKind::Rocket {
            // Two rows of tubes, fired one after another.
            let n = self.guns[gun].burst_left % 16;
            at += Vec3::new(
                (n % 8) as f32 * 0.11 - 0.385,
                if n < 8 { -0.055 } else { 0.055 },
                0.0,
            );
        }
        self.places.guns[gun].transform_point3(at)
    }

    pub fn bore(&self, gun: usize) -> Vec3 {
        self.places.guns[gun]
            .transform_vector3(Vec3::NEG_Z)
            .normalize()
    }

    /// The radius of the aim at 100 m, in metres.
    pub fn spread(&self, gun: usize) -> f32 {
        let worn = if self.module(ModuleKind::Gun) == Shape::Damaged {
            1.8
        } else {
            1.0
        };
        self.tank.stats.guns[gun].dispersion * self.guns[gun].bloom * worn
    }

    pub fn view_range(&self) -> f32 {
        let eyes = match self.module(ModuleKind::Optics) {
            Shape::Whole => 1.0,
            Shape::Damaged => 0.75,
            Shape::Broken => 0.5,
        };
        let perks = &self.tank.perks;
        let rest = if self.still() {
            perks.view_still
        } else {
            perks.view_moving
        };
        self.tank.stats.view_range * eyes * rest
    }

    /// The share of an enemy's view range that hides it in the open.
    pub fn camouflage(&self) -> f32 {
        let c = &self.tank.stats.concealment;
        match () {
            _ if self.fired() => c.fired,
            _ if self.still() => c.still,
            _ => c.moving,
        }
    }

    fn still(&self) -> bool {
        self.body.speed.abs() < 0.5
    }

    /// Whether a shot still gives it away.
    pub fn fired(&self) -> bool {
        self.quiet < FLASH * self.tank.perks.flash
    }

    /// Where it looks from: the commander's eye and the main gun's sight.
    pub fn eyes(&self) -> [Vec3; 2] {
        let sight = self.places.guns.first().map(|g| Vec3::from(g.translation));
        [self.eye(), sight.unwrap_or(self.eye())]
    }

    /// The points of it that enemies look for: the top, the gun, and the
    /// middles of the hull's four sides.
    pub fn outline(&self) -> [Vec3; 6] {
        let b = &self.tank.shape.bounds;
        let at = |x: f32, y: f32, z: f32| self.places.hull.transform_point3(Vec3::new(x, y, z));
        let high = b.max.y * 0.5;
        let [top, gun] = self.eyes();
        [
            top - Vec3::Y * 0.15,
            gun,
            at(0.0, high, b.min.z * 0.9),
            at(0.0, high, b.max.z * 0.9),
            at(b.min.x * 0.9, high, 0.0),
            at(b.max.x * 0.9, high, 0.0),
        ]
    }

    pub fn place(&mut self) {
        let mut guns = [(0.0, 0.0); 16];
        let n = self.guns.len().min(guns.len());
        for (to, g) in guns.iter_mut().zip(&self.guns) {
            *to = (g.yaw, g.pitch);
        }
        self.places = drive::places(&self.tank, self.body.frame(), &self.turrets, &guns[..n]);
    }

    /// Drives and turns the guns. Firing is up to the battle.
    pub fn step(&mut self, ground: &Ground, dt: f32) {
        let steering = Steering {
            throttle: self.input.throttle,
            turn: self.input.turn,
        };
        let tank = self.tank.clone();
        let up = self.body.up;
        if self.sprung {
            let health = self.health();
            self.body.step_sprung(ground, &tank, steering, health, dt);
        } else {
            self.body.step(ground, &tank, steering, self.health(), dt);
        }
        self.quiet += dt;
        let turned = self.lay(up, dt);

        // The aim widens by moving and turning, and settles otherwise.
        let speed = self.body.speed.abs() / (tank.stats.speed / 3.6);
        // What top speed adds, so that the aim is `moving_spread` times as wide at it.
        let full = (tank.stats.moving_spread.powi(2) - 1.0).max(0.0).sqrt();
        // Turning by 48 degrees a second is as bad as top speed.
        let driven = speed.min(1.0) + self.body.spin.abs() / 0.84;
        let moved = full * driven + turned;
        let moved = moved * tank.perks.steady;
        for (gun, stats) in self.guns.iter_mut().zip(&tank.stats.guns) {
            let floor = (1.0 + moved * moved).sqrt().min(WIDEST);
            // `aim_time` is how long the aim takes to close to a third.
            let settle = (-dt * 3f32.ln() / stats.aim_time.max(0.05)).exp();
            gun.bloom = (gun.bloom * settle).max(floor);
        }
    }

    /// The vehicle `since` seconds after its last step, less than `dt` before its next.
    /// Pictures drawn between two steps glide from one to the other, with no jump at either.
    pub fn between_steps(&self, ground: &Ground, since: f32, dt: f32) -> Self {
        let since = since.clamp(0.0, dt);
        let share = since / dt;
        let mut next = self.clone();
        if share <= 0.0 {
            next.place();
            return next;
        }
        next.step(ground, dt);
        next.body = self.body.towards(&next.body, share);
        next.turrets.clone_from(&self.turrets);
        for (gun, old) in next.guns.iter_mut().zip(&self.guns) {
            (gun.yaw, gun.pitch) = (old.yaw, old.pitch);
            gun.bloom = old.bloom + (gun.bloom - old.bloom) * share;
        }
        // The guns are laid anew, or they would trail behind the aim.
        next.lay(self.body.up, since);
        next
    }

    /// Turns turrets and guns to the aim, and places them. Returns how much the turning
    /// unsettles. `up` is the hull's before it moved: the crew makes up for its rocking,
    /// but not for its turning.
    fn lay(&mut self, up: Vec3, dt: f32) -> f32 {
        self.place();
        if self.input.hold {
            return 0.0;
        }
        let tank = self.tank.clone();
        let ring = match self.module(ModuleKind::TurretRing) {
            Shape::Whole => 1.0,
            Shape::Damaged => 0.5,
            Shape::Broken => 0.0,
        };
        let frame = self.body.frame();
        // What pointed somewhere from the hull before it rocked, seen from it now.
        let rocked = frame.matrix3.transpose() * Body { up, ..self.body }.frame().matrix3;
        let mut turned = 0.0_f32;
        for (i, t) in tank.shape.turrets.iter().enumerate() {
            let parent = if t.parent < 0 {
                frame
            } else {
                self.places.turrets[t.parent as usize]
            };
            let aim = parent.inverse().transform_point3(self.input.aim) - t.pos;
            if aim.x.abs() + aim.z.abs() < 0.5 {
                continue;
            }
            // The barrel has to point there, which may be beside the turret's middle. Of
            // several main guns, the middle between them.
            let on = |g: usize| tank.shape.guns[g].turret == i as i32;
            let main = (0..tank.shape.guns.len()).any(|g| on(g) && tank.is_main(g));
            let beside = tank.middle(
                |g| on(g) && (tank.is_main(g) || !main),
                |g| tank.shape.guns[g].pos + tank.shape.guns[g].muzzle,
            );
            let away = Vec2::new(aim.x, aim.z).length();
            let want = (-aim.x).atan2(-aim.z) + aside(beside.x, away);
            let step = tank.stats.turret_turn.to_radians() * ring * dt;
            let before = steadied(rocked, self.turrets[i], 0.0).0;
            let before = swing(self.turrets[i], before, f32::MAX, t.yaw);
            self.turrets[i] = swing(before, want, step, t.yaw);
            let share = wrap(self.turrets[i] - before).abs() / dt / 0.7;
            turned = turned.max(share * 1.5);
            // Guns and turrets on this one go along.
            self.place();
        }
        for (i, g) in tank.shape.guns.iter().enumerate() {
            let speed = self.shell(i).velocity;
            let mount = if g.turret < 0 {
                frame
            } else {
                self.places.turrets[g.turret as usize]
            };
            let pivot = mount.transform_point3(g.pos);
            let (dir, _) = gunnery::lay(pivot, self.input.aim, speed);
            let dir = mount.inverse().transform_vector3(dir);
            let step = tank.stats.guns[i].gun_turn.to_radians() * dt;
            let on = mount.matrix3.transpose() * frame.matrix3;
            let rocked = on * rocked * on.transpose();
            let gun = &mut self.guns[i];
            let (yaw, pitch) = steadied(rocked, gun.yaw, gun.pitch);
            gun.yaw = swing(gun.yaw, yaw, f32::MAX, g.yaw);
            // The barrel may lie beside or above the point it turns about.
            let away = pivot.distance(self.input.aim);
            let want = (-dir.x).atan2(-dir.z) + aside(g.muzzle.x, away);
            gun.yaw = swing(gun.yaw, want, step, g.yaw);
            let level = dir.y.atan2(Vec2::new(dir.x, dir.z).length()) - aside(g.muzzle.y, away);
            let [low, high] = g.pitch.map(f32::to_radians);
            let high = high.max(low);
            gun.pitch = approach(pitch.clamp(low, high), level.clamp(low, high), step);
        }
        self.place();
        turned
    }

    /// Loads a gun and works its trigger. Returns whether it fires now.
    pub fn pull(&mut self, g: usize, dt: f32, may: bool) -> bool {
        let stats = &self.tank.stats.guns[g];
        let (reload, burst, gap) = (stats.reload, stats.burst.max(1), stats.burst_gap);
        let shells = stats.shells.len() as u8;
        let main = self.is_main(g);
        // The other guns load what the main gun loads, if they have it.
        let wanted = if main {
            self.input.shell
        } else {
            let kind = self.tank.stats.guns[0]
                .shells
                .get(self.input.shell as usize)
                .map(|s| s.kind);
            stats
                .shells
                .iter()
                .position(|s| Some(s.kind) == kind)
                .unwrap_or(0) as u8
        };
        // Damaged racks load slower, and so do those that burnt out.
        let slow = if self.module(ModuleKind::Ammo) != Shape::Whole {
            1.5
        } else {
            1.0
        };
        let trigger = if main {
            self.input.fire
        } else {
            self.input.fire_second
        };
        let works = !main || self.module(ModuleKind::Gun) != Shape::Broken;
        let quiet = self.quiet > reload;
        let load = (reload - gap * (burst - 1) as f32).max(0.05);
        let gun = &mut self.guns[g];
        if wanted < shells && wanted != gun.shell {
            gun.shell = wanted;
            gun.burst_left = burst;
            gun.reload = reload * slow;
        }
        // A full magazine, also one being loaded, is left alone.
        if main && self.input.reload && gun.burst_left < burst.min(gun.ammo) {
            gun.burst_left = burst;
            gun.reload = load * slow;
        }
        gun.reload = (gun.reload - dt).max(0.0);
        // In a lull the crew puts in a full belt.
        if !trigger && quiet && gun.burst_left < burst {
            gun.burst_left = burst;
        }
        if !trigger || !works || gun.reload > 0.0 || gun.ammo == 0 || !may {
            return false;
        }
        gun.ammo -= 1;
        gun.burst_left = gun.burst_left.saturating_sub(1);
        if gun.burst_left > 0 && gun.ammo > 0 {
            gun.reload = gap;
        } else {
            gun.burst_left = burst;
            gun.reload = load * slow;
        }
        self.quiet = 0.0;
        true
    }

    /// What a shot does to the aim, and to guns that share the trigger.
    pub fn kick(&mut self, g: usize) {
        let cannon = self.tank.shape.guns[g].kind == GunKind::Cannon;
        let kick = if cannon { 3.5 } else { 1.05 };
        self.guns[g].bloom = (self.guns[g].bloom * kick).min(WIDEST);
        if self.sprung && cannon {
            // About what a shell of that caliber weighs, and the powder's gas.
            let weight = 1.45e-5 * self.tank.shape.guns[g].caliber.powi(3) * 1.5;
            let push = weight * self.shell(g).velocity / self.tank.shape.mass;
            let high = self.muzzle(g).y - self.body.pos.y;
            let way = -self.bore(g) * push;
            let tank = self.tank.clone();
            self.body.recoil(&tank, way, high);
        }
        if cannon && self.is_main(g) {
            // Cannons take turns; machine guns fire side by side.
            for other in 0..self.guns.len() {
                if other != g && self.is_main(other) && self.guns[other].reload < 0.3 {
                    self.guns[other].reload = 0.3;
                }
            }
        }
    }

    /// Damages a module. Returns its new shape if that changed.
    pub fn hurt(&mut self, kind: ModuleKind, amount: f32) -> Option<Shape> {
        let m = self.modules.iter_mut().find(|m| m.kind == kind)?;
        let before = m.shape();
        m.hp = (m.hp - amount).max(0.0);
        m.broken |= m.hp == 0.0;
        let after = m.shape();
        (after != before).then_some(after)
    }

    /// The crew mends broken modules, tracks and all: up to half, unless the tank
    /// carries better tools.
    pub fn repair(&mut self, dt: f32, scale: f32) {
        let perks = &self.tank.perks;
        for m in &mut self.modules {
            let (worn, most) = (m.full * 0.5, m.full * perks.mend_to);
            if m.hp < most {
                let time = if m.kind.is_track() {
                    3.6 * perks.track_mend
                } else {
                    16.0
                };
                m.hp = (m.hp + worn / (time * perks.mend * scale) * dt).min(most);
                m.broken &= m.hp < worn;
            }
        }
    }

    /// The node a gun's or turret's parts belong to.
    pub fn node_place(&self, node: Node) -> &glam::Affine3A {
        self.places.of(node)
    }
}

/// Turns towards `want` within limits in degrees, going the way they allow.
/// Where a gun points after a turn of what it stands on, seen from there: yaw and pitch.
fn steadied(turn: Mat3A, yaw: f32, pitch: f32) -> (f32, f32) {
    let flat = pitch.cos();
    let dir = turn * Vec3A::new(-yaw.sin() * flat, pitch.sin(), -yaw.cos() * flat);
    ((-dir.x).atan2(-dir.z), dir.y.clamp(-1.0, 1.0).asin())
}

/// How far to turn so that a line this far beside the turning point meets what is `away`.
fn aside(beside: f32, away: f32) -> f32 {
    (beside / away.max(0.1)).clamp(-0.5, 0.5).asin()
}

fn swing(from: f32, want: f32, step: f32, limits: [f32; 2]) -> f32 {
    let [low, high] = limits.map(f32::to_radians);
    if high - low >= std::f32::consts::TAU - 0.01 {
        return wrap(from + wrap(want - from).clamp(-step, step));
    }
    // Out of the limits, the nearer end is the best it can do.
    let middle = (low + high) / 2.0;
    let want = (middle + wrap(want - middle)).clamp(low, high.max(low));
    approach(from, want, step)
}
