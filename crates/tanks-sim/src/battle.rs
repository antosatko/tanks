//! A battle: its tanks, the bases, who sees whom, and who wins.

use std::{collections::HashMap, sync::Arc};

use glam::{Vec2, Vec3, Vec3Swizzles};
use serde::{Deserialize, Serialize};
use tanks_core::{BotSkill, GunKind, MapDef, ModuleKind, Rules, ShellKind, Tank};

use crate::{
    armor::Armor,
    bots::{Bots, Hunch},
    combat::Shell,
    felled::{Down, Felled},
    geom::{Dice, Rect2, facing},
    ground::Ground,
    record::{Shot, Toll},
    sprung,
    vehicle::{Input, Shape, Vehicle},
};

/// Enemies this close are seen through anything.
pub const TOUCH: f32 = 45.0;
/// Within these metres a bush does not hinder who looks out of it, nor hide who
/// fires out of it.
pub const BESIDE: f32 = 15.0;
/// Seconds an enemy stays seen.
const LINGER: f32 = 4.0;
/// Seconds that two tanks must be apart before they can ram each other again.
const APART: f32 = 1.0;
/// m/s below which running into each other does nothing.
const GENTLE: f32 = 3.0;
/// m/s from which it tears at a track.
const TEARS: f32 = 7.0;
/// Damage for each kilojoule that goes into bending steel.
const BENDS: f32 = 0.3;

/// What `me` suffers from meeting `other` at `closing` m/s, `way` leading away
/// from it. The lighter one takes more, and the front takes less than the rest.
pub fn ram_damage(me: &Vehicle, other: &Vehicle, way: Vec2, closing: f32) -> f32 {
    if closing < GENTLE {
        return 0.0;
    }
    let (m, n) = (me.tank.shape.mass, other.tank.shape.mass);
    let energy = m * n / (m + n) * closing * closing / 2000.0;
    let front = facing(me.body.yaw).dot(way) < -0.7;
    let perks = other.tank.perks.ram_deals * me.tank.perks.ram_takes;
    energy * BENDS * n / (m + n) * if front { 0.8 } else { 1.2 } * perks
}

/// Steps between two looks around.
const LOOK: u32 = 8;

/// What a tank ran into.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Hit {
    Ground,
    Object,
    Stopped,
    Bounced,
    Pierced,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Reason {
    Shell,
    Fire,
    Ammo,
    Water,
    Left,
    Ram,
}

/// What happened, for the network and the client's effects.
#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq)]
pub enum Event {
    Fired {
        tank: u8,
        gun: u8,
        gun_kind: GunKind,
        shell: u32,
        kind: ShellKind,
        caliber: f32,
        pos: Vec3,
        vel: Vec3,
    },
    Impact {
        shell: u32,
        pos: Vec3,
        normal: Vec3,
        hit: Hit,
        tank: Option<u8>,
    },
    Damage {
        tank: u8,
        by: u8,
        amount: f32,
        reason: Reason,
    },
    Module {
        tank: u8,
        by: u8,
        kind: ModuleKind,
        shape: Shape,
    },
    /// Armour stopped the shell of the last impact, or some of what it would
    /// have done.
    Blocked {
        tank: u8,
        by: u8,
        shell: u32,
        amount: f32,
    },
    Fire {
        tank: u8,
        by: u8,
    },
    Killed {
        tank: u8,
        by: u8,
        reason: Reason,
    },
    Crushed(Felled),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Winner {
    Team(u8),
    Draw,
}

/// Who takes part.
#[derive(Clone)]
pub struct Entry {
    pub name: String,
    pub team: u8,
    pub tank: Arc<Tank>,
    pub bot: bool,
}

pub struct Battle {
    pub ground: Arc<Ground>,
    pub rules: Rules,
    pub vehicles: Vec<Vehicle>,
    pub shells: Vec<Shell>,
    /// What came of the main guns' shells. [`Battle::shots_of`] tells those of a tank.
    pub shots: Vec<Shot>,
    /// Shots as they were for tanks that their bursts hurt beside the target.
    pub(crate) beside: Vec<Shot>,
    /// What the shell being dealt with does.
    pub(crate) toll: Option<Toll>,
    /// Points each team has towards taking the other's base, up to 100.
    pub capture: [f32; 2],
    /// What each tank added to `capture`, which it loses when hit.
    captured: Vec<f32>,
    /// Seconds before tanks may move, then seconds played.
    pub countdown: f32,
    pub time: f32,
    pub winner: Option<Winner>,
    pub events: Vec<Event>,
    /// Objects flattened so far.
    pub crushed: Down,
    /// Pairs of tanks that touch or just did, and when last.
    touching: Vec<(usize, usize, f32)>,
    pub(crate) dice: Dice,
    pub(crate) next_shell: u32,
    tick: u32,
    bots: Option<Bots>,
}

impl Battle {
    pub fn new(map: MapDef, rules: Rules, entries: Vec<Entry>, seed: u64) -> Self {
        let ground = Arc::new(Ground::new(map));
        // Alike but for upgrades of the skirts.
        let mut armors: HashMap<(String, u32), Arc<Armor>> = HashMap::new();
        let mut taken = [0usize; 2];
        let mut vehicles = Vec::new();
        for e in entries {
            let team = (e.team as usize).min(1);
            let spawns = &ground.map.teams[team].spawns;
            let spawn = spawns[taken[team] % spawns.len()];
            taken[team] += 1;
            let id = (e.tank.shape.id.clone(), e.tank.perks.skirts.to_bits());
            let armor = armors
                .entry(id)
                .or_insert_with(|| Arc::new(Armor::new(&e.tank.shape)));
            let yaw = spawn.yaw.to_radians();
            vehicles.push(Vehicle::new(
                &ground,
                e.tank.clone(),
                armor.clone(),
                e.name,
                team as u8,
                e.bot,
                spawn.pos,
                yaw,
            ));
        }
        for v in &mut vehicles {
            v.sprung = rules.sprung;
        }
        let captured = vec![0.0; vehicles.len()];
        let bots = Some(Bots::new(
            &ground,
            &vehicles,
            rules.bot_skill,
            seed,
            None,
            [Some(Hunch::default()); 2],
            [rules.bot_skill == BotSkill::Hard; 2],
        ));
        Self {
            countdown: rules.countdown as f32,
            ground,
            rules,
            vehicles,
            shells: Vec::new(),
            shots: Vec::new(),
            beside: Vec::new(),
            toll: None,
            capture: [0.0; 2],
            captured,
            time: 0.0,
            winner: None,
            events: Vec::new(),
            crushed: Down::default(),
            touching: Vec::new(),
            dice: Dice::new(seed),
            next_shell: 0,
            tick: 0,
            bots,
        }
    }

    pub fn set_input(&mut self, tank: usize, input: Input) {
        if let Some(v) = self.vehicles.get_mut(tank)
            && input.aim.is_finite()
            && input.throttle.is_finite()
            && input.turn.is_finite()
        {
            v.input = input;
        }
    }

    /// Before the first step: the bots of one team do without tactics, to
    /// compare them with the others.
    pub fn plain_bots(&mut self, team: u8, seed: u64) {
        let skill = self.rules.bot_skill;
        self.bots = Some(Bots::new(
            &self.ground,
            &self.vehicles,
            skill,
            seed,
            Some(team),
            [Some(Hunch::default()); 2],
            [skill == BotSkill::Hard; 2],
        ));
    }

    /// Before the first step: how each team's bots use their guesses about unseen
    /// enemies, or that they do without.
    pub fn tune_bots(&mut self, hunches: [Option<Hunch>; 2], seed: u64) {
        let skill = self.rules.bot_skill;
        self.bots = Some(Bots::new(
            &self.ground,
            &self.vehicles,
            skill,
            seed,
            None,
            hunches,
            [skill == BotSkill::Hard; 2],
        ));
    }

    /// The share of a team's guesses that are within `reach` metres of the unseen enemy they are about.
    pub fn guessed(&self, team: u8, reach: f32) -> Option<f32> {
        self.bots.as_ref()?.guessed(self, team, reach)
    }

    /// Hands a tank to a bot, or back to a player.
    pub fn set_bot(&mut self, tank: usize, bot: bool) {
        // A wreck still counts for whoever drove it.
        if let Some(v) = self.vehicles.get_mut(tank).filter(|v| v.alive()) {
            v.log.shared |= v.bot != bot && self.time > 10.0;
            v.bot = bot;
            v.input = Input {
                aim: v.input.aim,
                ..Input::default()
            };
        }
    }

    pub fn step(&mut self, dt: f32) {
        self.tick += 1;
        if self.countdown > 0.0 {
            self.countdown -= dt;
            for v in &mut self.vehicles {
                (v.input.throttle, v.input.turn) = (0.0, 0.0);
                (v.input.fire, v.input.fire_second, v.input.reload) = (false, false, false);
                v.step(&self.ground, dt);
            }
            return;
        }
        self.time += dt;
        if self.winner.is_none()
            && let Some(mut bots) = self.bots.take()
        {
            bots.step(self, dt);
            self.bots = Some(bots);
        }
        for v in &mut self.vehicles {
            if !v.alive() {
                v.input = Input {
                    aim: v.input.aim,
                    hold: true,
                    ..Input::default()
                };
            }
            v.step(&self.ground, dt);
        }
        self.part();
        self.crush();
        for i in 0..self.vehicles.len() {
            if self.vehicles[i].alive() {
                self.work_guns(i, dt);
                self.suffer(i, dt);
            }
        }
        self.fly(dt);
        if self.tick % LOOK == 0 {
            self.look(dt * LOOK as f32);
        }
        self.take_bases(dt);
        self.judge();
    }

    /// Keeps tanks out of each other; the lighter one gives way more. Running
    /// into an enemy hurts both.
    fn part(&mut self) {
        let now = self.time;
        self.touching.retain(|t| now - t.2 < APART);
        for i in 0..self.vehicles.len() {
            for j in i + 1..self.vehicles.len() {
                let (a, b) = (&self.vehicles[i], &self.vehicles[j]);
                if a.body.pos.distance_squared(b.body.pos) > 150.0 {
                    continue;
                }
                // One may fly over the other.
                let above = a.body.pos.y - b.body.pos.y;
                if above > b.tank.shape.bounds.max.y || -above > a.tank.shape.bounds.max.y {
                    continue;
                }
                let (m, n) = (a.tank.shape.mass, b.tank.shape.mass);
                let (ra, rb): (Rect2, Rect2) = (a.body.outline(&a.tank), b.body.outline(&b.tank));
                let Some(push) = ra.push_out(&rb) else {
                    continue;
                };
                // From b to a.
                let way = push.normalize_or_zero();
                let speed = |v: &Vehicle| v.body.velocity().xz();
                let (va, vb) = (speed(a).dot(way), speed(b).dot(way));
                let mut closing = (vb - va).max(0.0);
                if above.abs() > 0.9 {
                    // Falling onto it counts, too.
                    let fall = (b.body.rise - a.body.rise) * above.signum();
                    closing = closing.hypot(fall.max(0.0));
                }
                let known = self.touching.iter_mut().find(|t| (t.0, t.1) == (i, j));
                let first = known.is_none();
                match known {
                    Some(t) => t.2 = now,
                    None => self.touching.push((i, j, now)),
                }
                // What moves against the other goes on at their common speed.
                let common = (m * va + n * vb) / (m + n);
                if self.rules.sprung {
                    let (left, right) = self.vehicles.split_at_mut(j);
                    let (a, b) = (&mut left[i], &mut right[0]);
                    sprung::collide((&mut a.body, &a.tank), (&mut b.body, &b.tank), way);
                } else if vb > va {
                    for (k, own) in [(i, va), (j, vb)] {
                        let body = &mut self.vehicles[k].body;
                        body.speed += (common - own) * facing(body.yaw).dot(way);
                    }
                }
                self.vehicles[i].body.nudge(push * (n / (m + n)));
                self.vehicles[j].body.nudge(-push * (m / (m + n)));
                if first {
                    self.ram(i, j, way, closing);
                }
            }
        }
    }

    /// The harm of two tanks meeting at `closing` m/s, `way` leading from `j` to `i`.
    fn ram(&mut self, i: usize, j: usize, way: Vec2, closing: f32) {
        let (a, b) = (&self.vehicles[i], &self.vehicles[j]);
        let friends = a.team == b.team && !self.rules.friendly_fire;
        if closing < GENTLE || friends || !a.alive() || !b.alive() || self.winner.is_some() {
            return;
        }
        let hits = [
            ram_damage(a, b, way, closing),
            ram_damage(b, a, -way, closing),
        ];
        for (k, other, toward, amount) in [(i, j, -way, hits[0]), (j, i, way, hits[1])] {
            let amount = amount * self.rules.ram_scale;
            let v = &self.vehicles[k];
            let ahead = facing(v.body.yaw);
            let left = ahead.x * toward.y - ahead.y * toward.x < 0.0;
            let flank = ahead.dot(toward).abs() < 0.6;
            self.hurt(k, amount, other as u8, Reason::Ram);
            if flank && closing > TEARS && self.vehicles[k].alive() {
                let track = if left {
                    ModuleKind::TrackL
                } else {
                    ModuleKind::TrackR
                };
                self.hurt_module(k, track, amount, other as u8);
            }
        }
    }

    fn crush(&mut self) {
        let ground = self.ground.clone();
        for v in &self.vehicles {
            if v.body.speed.abs() < 0.3 && v.body.spin.abs() < 0.05 {
                continue;
            }
            let mine = v.body.outline(&v.tank);
            ground.near_crush(mine.center, mine.half.length(), |b| {
                let block = Rect2 {
                    center: Vec2::new(b.center.x, b.center.z),
                    half: Vec2::new(b.half.x, b.half.z),
                    turn: b.turn,
                };
                let Some(out) = mine.push_out(&block) else {
                    return;
                };
                if self.crushed.has(b.object) {
                    return;
                }
                // The way the tank moves where it strikes, and a little away from it.
                let arm = block.center - mine.center;
                let ahead = v.body.velocity().xz();
                let push = ahead + Vec2::new(arm.y, -arm.x) * v.body.spin;
                if push.length() < 0.3 {
                    return;
                }
                let push = push.normalize() - out.normalize_or_zero() * 0.4;
                let felled = Felled::pushed(&ground, b.object, push);
                self.crushed.add(&ground, felled);
                self.events.push(Event::Crushed(felled));
            });
        }
    }

    fn work_guns(&mut self, i: usize, dt: f32) {
        for g in 0..self.vehicles[i].guns.len() {
            if self.vehicles[i].pull(g, dt, self.winner.is_none()) {
                self.fire(i, g);
                self.vehicles[i].kick(g);
            }
        }
    }

    /// Fire, water and repairs.
    fn suffer(&mut self, i: usize, dt: f32) {
        let depth = self.ground.depth(self.vehicles[i].body.flat());
        let v = &mut self.vehicles[i];
        v.repair(dt, self.rules.repair_scale);
        let height = v.tank.shape.bounds.max.y;
        v.drowning = if depth > (height * 0.6).max(1.2) {
            v.drowning + dt
        } else {
            0.0
        };
        if v.drowning > 10.0 {
            self.hurt(i, f32::MAX, i as u8, Reason::Water);
            return;
        }
        let v = &mut self.vehicles[i];
        if v.fire > 0.0 {
            let before = v.fire;
            v.fire -= dt;
            let second = v.fire.ceil() < before.ceil();
            let (by, burn) = (v.fire_by, v.tank.stats.hp * 0.025 * dt);
            self.hurt(i, burn, by, Reason::Fire);
            if second {
                self.tell_burnt(i);
            }
        }
    }

    /// Whether `a` can see `b`: whether one of its eyes finds one of the points
    /// that show a tank, near enough for the foliage on that very line.
    pub fn sees(&self, a: &Vehicle, b: &Vehicle) -> bool {
        let distance = a.body.pos.distance(b.body.pos);
        if distance < TOUCH {
            return true;
        }
        let reach = a.view_range() * (1.0 - b.camouflage());
        distance <= reach && self.finds(a.eyes(), b.outline(), distance / reach, b.fired())
    }

    /// Whether anything of `points` shows from `eyes` though foliage must leave
    /// at least `need` of the view. Bushes right beside whoever looks do not
    /// hinder them, nor do they hide who has just `fired` from beside them.
    pub fn finds<const M: usize, const N: usize>(
        &self,
        eyes: [Vec3; M],
        points: [Vec3; N],
        need: f32,
        fired: bool,
    ) -> bool {
        let skip = [BESIDE, if fired { BESIDE } else { 0.0 }];
        points.iter().any(|p| {
            eyes.iter().any(|e| {
                self.ground.veil(*e, *p, skip, &self.crushed) >= need && self.ground.clear(*e, *p)
            })
        })
    }

    /// Whether an `eye` that sees `view` metres would find `me` if it stood still
    /// at `at`, or had just `fired` there. A guess from four points of it.
    pub fn exposed(&self, me: &Vehicle, at: Vec2, eye: Vec3, view: f32, fired: bool) -> bool {
        let to = Vec2::new(eye.x, eye.z) - at;
        let distance = to.length();
        if distance < TOUCH || !self.rules.spotting {
            return true;
        }
        let c = &me.tank.stats.concealment;
        let need = distance / (view * (1.0 - if fired { c.fired } else { c.still }));
        if need > 1.0 {
            return false;
        }
        let b = &me.tank.shape.bounds;
        let ground = self.ground.height(at);
        let up = |p: Vec2, y: f32| Vec3::new(p.x, ground + y, p.y);
        let side = Vec2::new(-to.y, to.x) / distance * (b.max.x + 0.7);
        let ends = to / distance * b.max.z * 0.8;
        let (top, middle) = (b.max.y * 0.95, b.max.y * 0.5);
        self.finds(
            [eye],
            [
                up(at, top),
                up(at + side, middle),
                up(at - side, middle),
                up(at + ends, middle),
            ],
            need,
            fired,
        )
    }

    fn look(&mut self, dt: f32) {
        for i in 0..self.vehicles.len() {
            let b = &self.vehicles[i];
            let seen = !self.rules.spotting
                || !b.alive()
                || self
                    .vehicles
                    .iter()
                    .any(|a| a.team != b.team && a.alive() && self.sees(a, b));
            let b = &mut self.vehicles[i];
            b.seen = if seen { LINGER } else { (b.seen - dt).max(0.0) };
        }
    }

    /// Whether a team knows where a tank is.
    pub fn known(&self, tank: usize, team: u8) -> bool {
        let v = &self.vehicles[tank];
        v.team == team || v.seen > 0.0 || !v.alive()
    }

    fn take_bases(&mut self, dt: f32) {
        for team in 0..2 {
            let base = self.ground.map.teams[1 - team].base;
            let within = |v: &Vehicle| v.alive() && v.body.flat().distance(base.pos) < base.radius;
            let held = self
                .vehicles
                .iter()
                .any(|v| v.team as usize != team && within(v));
            let mut points = 0.0;
            let taking = self
                .vehicles
                .iter()
                .filter(|v| v.team as usize == team && within(v));
            let taking = taking.count().max(1) as f32;
            for (v, mine) in self.vehicles.iter().zip(&mut self.captured) {
                if v.team as usize != team {
                    continue;
                }
                if !within(v) {
                    *mine = 0.0;
                } else if !held {
                    *mine +=
                        100.0 / self.rules.capture_time as f32 * dt * 3f32.min(taking) / taking;
                }
                points += *mine;
            }
            self.capture[team] = points.min(100.0);
        }
    }

    /// A hit costs a tank what it had captured.
    pub(crate) fn capture_hit(&mut self, i: usize) {
        self.captured[i] = 0.0;
    }

    fn judge(&mut self) {
        if self.winner.is_some() {
            return;
        }
        let left = |t: u8| {
            self.vehicles
                .iter()
                .filter(|v| v.team == t && v.alive())
                .count()
        };
        let taken = [self.capture[0] >= 100.0, self.capture[1] >= 100.0];
        self.winner = match (left(0), left(1), taken) {
            (0, 0, _) | (_, _, [true, true]) => Some(Winner::Draw),
            (_, 0, _) | (_, _, [true, _]) => Some(Winner::Team(0)),
            (0, _, _) | (_, _, [_, true]) => Some(Winner::Team(1)),
            _ if self.time >= self.rules.time_limit as f32 => Some(Winner::Draw),
            _ => None,
        };
    }

    /// Drives and fights for a tank whose player has gone.
    pub fn leave(&mut self, tank: usize) {
        if self.rules.bots {
            self.set_bot(tank, true);
        } else {
            self.hurt(tank, f32::MAX, tank as u8, Reason::Left);
        }
    }

    /// What the bot in a tank has in mind, in words, for finding faults.
    pub fn bot_state(&self, tank: usize) -> String {
        self.bots
            .as_ref()
            .map(|b| b.state(tank))
            .unwrap_or_default()
    }

    pub fn take_events(&mut self) -> Vec<Event> {
        std::mem::take(&mut self.events)
    }
}
