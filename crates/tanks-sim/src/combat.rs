//! Shells and what their hits do to tanks.

use glam::Vec3;
use tanks_core::{ModuleKind, ShellKind, tank::ShellStats};

use crate::{
    armor::{self, Thing, Verdict},
    battle::{Battle, Event, Hit, Reason},
    gunnery,
    record::{Blow, Contact, Toll},
    vehicle::Shape,
};

/// How far a roll of penetration and damage strays from the mean.
const STRAY: f32 = 0.2;
/// The share of a flame's damage behind armour too thick for it.
pub const SEEP: f32 = 0.35;
/// What a rack that blows out of the roof costs, as a share of the tank's health.
const BLOWN: f32 = 0.35;
/// The chance that one puff of flame sets a tank on fire.
const KINDLE: f32 = 0.015;

/// Hits on these at random: a shell inside may pass a module by.
fn chance(kind: ModuleKind) -> f32 {
    match kind {
        ModuleKind::TrackL | ModuleKind::TrackR => 1.0,
        ModuleKind::Engine | ModuleKind::Fuel | ModuleKind::TurretRing => 0.45,
        ModuleKind::Optics => 0.45,
        ModuleKind::Gun => 0.33,
        ModuleKind::Ammo => 0.27,
    }
}

/// The share of its damage that a shell does when it bursts on armour it does not
/// get through, however thick.
pub fn burst(kind: ShellKind) -> f32 {
    match kind {
        ShellKind::He | ShellKind::Aphe => 0.4,
        ShellKind::Hesh => 0.55,
        ShellKind::Ap | ShellKind::Apcr | ShellKind::Heat | ShellKind::Flame => 0.0,
    }
}

fn outside(s: &Shell) -> f32 {
    s.stats.damage * burst(s.stats.kind)
}

#[derive(Clone, Debug)]
pub struct Shell {
    pub id: u32,
    pub by: u8,
    pub stats: ShellStats,
    pub caliber: f32,
    pub from: Vec3,
    pub pos: Vec3,
    pub vel: Vec3,
    pub age: f32,
    /// What is left of its penetration after a bounce.
    pub vigor: f32,
    /// The tank it last bounced off, or the one that fired it.
    pub past: u8,
    /// From a main gun.
    pub main: bool,
}

impl Battle {
    pub(crate) fn fire(&mut self, by: usize, gun: usize) {
        let v = &self.vehicles[by];
        let stats = *v.shell(gun);
        let shape = &v.tank.shape.guns[gun];
        let (from, bore) = (v.muzzle(gun), v.bore(gun));
        // A muzzle poked through a wall fires into the wall.
        let pivot = v.places.guns[gun].translation.into();
        let blocked = !self.ground.clear(pivot, from);
        let from = if blocked { pivot } else { from };
        let radius = v.spread(gun) / 100.0;
        let side = bore.cross(Vec3::Y).normalize_or(Vec3::X);
        let up = side.cross(bore);
        let caliber = shape.caliber;
        let main = v.is_main(gun);
        let kind = shape.kind;
        let angle = self.dice.range(0.0, std::f32::consts::TAU);
        let off = self.dice.stray() * radius;
        let dir = (bore + (side * angle.cos() + up * angle.sin()) * off).normalize();
        self.next_shell += 1;
        let shell = Shell {
            id: self.next_shell,
            by: by as u8,
            stats,
            caliber,
            from,
            pos: from,
            vel: dir * stats.velocity,
            age: 0.0,
            vigor: 1.0,
            past: by as u8,
            main,
        };
        self.events.push(Event::Fired {
            tank: by as u8,
            gun: gun as u8,
            gun_kind: kind,
            shell: shell.id,
            kind: stats.kind,
            caliber,
            pos: from,
            vel: shell.vel,
        });
        self.note_shot(&shell);
        self.shells.push(shell);
        self.vehicles[by].log.shots += main as u32;
    }

    pub(crate) fn fly(&mut self, dt: f32) {
        let mut shells = std::mem::take(&mut self.shells);
        shells.retain_mut(|s| {
            s.age += dt;
            let start = s.pos;
            let way = gunnery::fly(&mut s.pos, &mut s.vel, dt);
            let long = way.length();
            let half = self.ground.map.half();
            let out = s.pos.x.abs() > half || s.pos.z.abs() > half;
            if long < 1e-4 || s.age > gunnery::LIFE {
                return false;
            }
            if s.stats.kind == ShellKind::Flame && s.from.distance(start) > gunnery::FLAME {
                return false;
            }
            let dir = way / long;
            let wall = self.ground.ray(start, dir, long);
            let reach = wall.map_or(long, |w| w.distance);
            self.toll = s.main.then(Toll::default);
            if let Some(on) = self.strike(s, start, dir, reach) {
                self.settle_shot(s);
                return on;
            }
            if let Some(w) = wall {
                let pos = start + dir * w.distance;
                let hit = if w.object.is_some() {
                    Hit::Object
                } else {
                    Hit::Ground
                };
                self.touch(Contact {
                    target: None,
                    hit,
                    pos,
                    way: dir,
                    pen: 0.0,
                    armor: 0.0,
                    far: s.from.distance(pos),
                });
                self.events.push(Event::Impact {
                    shell: s.id,
                    pos,
                    normal: w.normal,
                    hit,
                    tank: None,
                });
                self.blast(s, pos + w.normal * 0.1, None);
                self.settle_shot(s);
                return false;
            }
            self.toll = None;
            !out
        });
        self.shells.extend(shells);
    }

    fn touch(&mut self, contact: Contact) {
        if let Some(toll) = &mut self.toll {
            toll.contact = Some(contact);
        }
    }

    /// Whether the shell flies on, or none if it met no tank.
    fn strike(&mut self, s: &mut Shell, start: Vec3, dir: Vec3, reach: f32) -> Option<bool> {
        let mut first: Option<(usize, f32, Vec<armor::Meet>)> = None;
        for (i, v) in self.vehicles.iter().enumerate() {
            if i == s.past as usize {
                continue;
            }
            let size = (v.tank.shape.bounds.max - v.tank.shape.bounds.min).length() * 0.5 + 1.0;
            let to = v.center() - start;
            let near = to - dir * to.dot(dir).clamp(0.0, reach);
            if near.length_squared() > size * size {
                continue;
            }
            // Past `reach` too: what lies behind the first plate matters.
            let met = v.armor.trace(&v.places, start, dir, reach + 12.0);
            let hard = |m: &&armor::Meet| match m.what {
                Thing::Plate { .. } => true,
                Thing::Module { kind, .. } => kind.is_track(),
                Thing::Inside => false,
            };
            if let Some(m) = met.iter().find(hard)
                && m.distance <= reach
                && first.as_ref().is_none_or(|f| m.distance < f.1)
            {
                first = Some((i, m.distance, met));
            }
        }
        let (i, distance, met) = first?;
        let flown = s.from.distance(start) + distance;
        let roll = 1.0 + STRAY * self.dice.bell();
        let pen = armor::pen_at(&s.stats, flown) * s.vigor * roll;
        let mut out = armor::resolve(&met, dir, s.stats.kind, s.caliber, pen);
        // What has a filling bursts where others glance off.
        if out.verdict == Verdict::Bounced && burst(s.stats.kind) > 0.0 {
            out.verdict = Verdict::Stopped;
        }
        if out.verdict == Verdict::Missed && out.modules.is_empty() {
            return None;
        }
        let pos = start + dir * out.distance;
        let mut contact = Contact {
            target: None,
            hit: Hit::Object,
            pos,
            way: dir,
            pen,
            armor: out.armor,
            far: flown,
        };
        if !self.vehicles[i].alive() {
            // Wrecks stop shells.
            self.touch(contact);
            self.impact(s, pos, out.normal, Hit::Object, None);
            self.blast(s, pos, None);
            return Some(false);
        }
        let hit = match out.verdict {
            Verdict::Pierced => Hit::Pierced,
            Verdict::Bounced => Hit::Bounced,
            _ => Hit::Stopped,
        };
        (contact.target, contact.hit) = (Some(i), hit);
        self.touch(contact);
        self.impact(s, pos, out.normal, hit, Some(i as u8));
        let friend = self.vehicles[i].team == self.vehicles[s.by as usize].team;
        if friend && !self.rules.friendly_fire {
            return Some(false);
        }
        if s.main && !friend && out.verdict != Verdict::Missed {
            let through = (out.verdict == Verdict::Pierced) as u32;
            let log = &mut self.vehicles[s.by as usize].log;
            (log.hits, log.pierced) = (log.hits + 1, log.pierced + through);
            let log = &mut self.vehicles[i].log;
            (log.struck, log.holed) = (log.struck + 1, log.holed + through);
            self.vehicles[i].shot = Some((s.by, s.from - pos, self.time));
        }
        if !friend && out.verdict != Verdict::Missed {
            let whole = self.vehicles[i].places.hull.inverse();
            let blow = Blow {
                time: self.time,
                by: s.by,
                kind: s.stats.kind,
                caliber: s.caliber,
                hit,
                damage: 0.0,
                fatal: false,
                at: whole.transform_point3(pos),
                way: whole.transform_vector3(dir),
                far: flown,
                pen,
                armor: out.armor,
            };
            let log = &mut self.vehicles[i].log;
            log.strike(blow);
            if hit != Hit::Pierced && s.stats.kind != ShellKind::Flame {
                // High explosive does some harm all the same.
                let amount = (s.stats.damage - outside(s)) * self.rules.damage_scale;
                log.blocked += amount;
                self.events.push(Event::Blocked {
                    tank: i as u8,
                    by: s.by,
                    shell: s.id,
                    amount,
                });
            }
        }
        for kind in &out.modules {
            if self.dice.unit() < chance(*kind) {
                let amount = s.stats.module_damage * (1.0 + STRAY * self.dice.bell());
                self.hurt_module(i, *kind, amount, s.by);
            }
        }
        if s.stats.kind == ShellKind::Flame {
            // Through grilles and slits some gets in anywhere.
            let share = if out.verdict == Verdict::Pierced {
                1.0
            } else {
                SEEP
            };
            self.hurt(i, s.stats.damage * share, s.by, Reason::Shell);
            let sticky = self.vehicles[s.by as usize].tank.perks.kindle;
            if self.dice.unit() < KINDLE * share * sticky {
                self.ignite(i, s.by);
            }
            return Some(false);
        }
        match out.verdict {
            Verdict::Pierced => {
                let amount = s.stats.damage * (1.0 + STRAY * self.dice.bell());
                self.hurt(i, amount, s.by, Reason::Shell);
                self.blast(s, pos, Some(i));
                Some(false)
            }
            Verdict::Bounced => {
                s.pos = pos;
                s.vel = (dir - out.normal * 2.0 * dir.dot(out.normal)) * s.vel.length() * 0.5;
                s.vigor *= 0.6;
                s.past = i as u8;
                Some(true)
            }
            // It went through a track and out: fly on behind it.
            Verdict::Missed => {
                s.vigor *= 0.8;
                s.past = i as u8;
                Some(true)
            }
            Verdict::Stopped => {
                if burst(s.stats.kind) > 0.0 {
                    self.hurt(i, outside(s), s.by, Reason::Shell);
                    self.blast(s, pos, Some(i));
                }
                Some(false)
            }
        }
    }

    fn impact(&mut self, s: &Shell, pos: Vec3, normal: Vec3, hit: Hit, tank: Option<u8>) {
        self.events.push(Event::Impact {
            shell: s.id,
            pos,
            normal,
            hit,
            tank,
        });
    }

    /// High explosive going off near tanks. `struck` already had its share.
    fn blast(&mut self, s: &Shell, pos: Vec3, struck: Option<usize>) {
        let radius = s.stats.radius;
        if burst(s.stats.kind) <= 0.0 || radius <= 0.0 {
            return;
        }
        for i in 0..self.vehicles.len() {
            let v = &self.vehicles[i];
            let friend = v.team == self.vehicles[s.by as usize].team;
            if Some(i) == struck || !v.alive() || (friend && !self.rules.friendly_fire) {
                continue;
            }
            let to = v.center() - pos;
            let long = to.length();
            if long > radius + 5.0 || long < 0.01 {
                continue;
            }
            let dir = to / long;
            let met = v.armor.trace(&v.places, pos, dir, radius);
            // The thickest plate before the inside takes the blast.
            let mut most = 0.0_f32;
            let plate = met.iter().find_map(|m| match m.what {
                Thing::Plate { thick, main, .. } => {
                    most = most.max(thick);
                    main.then_some((m.distance, most))
                }
                Thing::Inside => Some((m.distance, most)),
                Thing::Module { .. } => None,
            });
            let Some((distance, thick)) = plate else {
                continue;
            };
            if !self
                .ground
                .clear(pos, pos + dir * (distance - 0.05).max(0.0))
            {
                continue;
            }
            let share = 1.0 - distance / radius;
            // A near miss never does more than a hit.
            let amount = (s.stats.damage * 0.5 * share - 1.1 * thick).min(outside(s));
            self.hurt(i, amount, s.by, Reason::Shell);
            if share > 0.5 {
                let side = self.vehicles[i]
                    .body
                    .frame()
                    .inverse()
                    .transform_point3(pos)
                    .x;
                let track = if side < 0.0 {
                    ModuleKind::TrackL
                } else {
                    ModuleKind::TrackR
                };
                self.hurt_module(i, track, s.stats.module_damage * share, s.by);
            }
        }
    }

    pub(crate) fn hurt_module(&mut self, i: usize, kind: ModuleKind, amount: f32, by: u8) {
        if amount > 0.0
            && let Some(toll) = &mut self.toll
            && (self.vehicles[i].modules.iter()).any(|m| m.kind == kind && m.hp > 0.0)
        {
            toll.modules.push((i, kind));
        }
        let Some(shape) = self.vehicles[i].hurt(kind, amount) else {
            return;
        };
        self.events.push(Event::Module {
            tank: i as u8,
            by,
            kind,
            shape,
        });
        if shape != Shape::Broken {
            return;
        }
        match kind {
            ModuleKind::Ammo if self.vehicles[i].tank.perks.blow_out => {
                let v = &mut self.vehicles[i];
                v.guns.iter_mut().for_each(|g| g.ammo /= 2);
                let amount = v.tank.stats.hp * BLOWN;
                self.hurt(i, amount, by, Reason::Ammo);
            }
            ModuleKind::Ammo => self.hurt(i, f32::MAX, by, Reason::Ammo),
            ModuleKind::Fuel => self.ignite(i, by),
            ModuleKind::Engine if self.dice.unit() < 0.2 => self.ignite(i, by),
            _ => {}
        }
    }

    fn ignite(&mut self, i: usize, by: u8) {
        let v = &mut self.vehicles[i];
        if v.fire <= 0.0 && v.alive() {
            v.fire = 8.0;
            v.fire_by = by;
            self.events.push(Event::Fire { tank: i as u8, by });
        }
    }

    /// Tells what the fire in a tank has done since the last time.
    pub(crate) fn tell_burnt(&mut self, i: usize) {
        let v = &mut self.vehicles[i];
        let amount = std::mem::take(&mut v.burnt);
        if amount > 0.0 {
            self.events.push(Event::Damage {
                tank: i as u8,
                by: v.fire_by,
                amount,
                reason: Reason::Fire,
            });
        }
    }

    /// Damage done to a tank that whoever did it cannot see is also the merit of
    /// the friends who do.
    fn thank(&mut self, i: usize, by: usize, amount: f32) {
        let (them, me) = (&self.vehicles[i], &self.vehicles[by]);
        if !self.rules.spotting || self.sees(me, them) {
            return;
        }
        let all = self.vehicles.iter().enumerate();
        let eyes =
            all.filter(|(k, v)| *k != by && v.team == me.team && v.alive() && self.sees(v, them));
        let eyes: Vec<usize> = eyes.map(|e| e.0).collect();
        for k in &eyes {
            self.vehicles[*k].log.spotted += amount / eyes.len() as f32;
        }
    }

    pub(crate) fn hurt(&mut self, i: usize, amount: f32, by: u8, reason: Reason) {
        let v = &mut self.vehicles[i];
        if amount <= 0.0 || !v.alive() {
            return;
        }
        let scale = if amount == f32::MAX {
            1.0
        } else {
            self.rules.damage_scale
        };
        let taken = (amount * scale).min(v.hp);
        v.hp -= taken;
        if v.hp < 1.0 {
            v.hp = 0.0;
        }
        let (dead, team) = (!v.alive(), v.team);
        if let Some(toll) = &mut self.toll {
            toll.hurts.push((i, taken, dead));
        }
        v.log.taken += taken;
        v.log.suffer(self.time, by, taken, dead);
        if dead {
            v.log.died = Some(self.time);
            v.log.killer = (reason != Reason::Water).then_some(by);
        }
        if reason != Reason::Water {
            self.capture_hit(i);
        }
        if self.vehicles[by as usize].team != team {
            self.thank(i, by as usize, taken);
            let killer = &mut self.vehicles[by as usize];
            killer.damage_done += taken;
            killer.kills += dead as u32;
            if dead {
                killer.log.killed.push(i as u8);
            }
        }
        if reason == Reason::Fire {
            self.vehicles[i].burnt += taken;
            if dead {
                self.tell_burnt(i);
            }
        } else {
            self.events.push(Event::Damage {
                tank: i as u8,
                by,
                amount: taken,
                reason,
            });
        }
        if dead {
            self.events.push(Event::Killed {
                tank: i as u8,
                by,
                reason,
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use tanks_core::{Assets, Rules};

    use super::*;
    use crate::{DT, Entry};

    /// Two tanks of two teams, and the shell of the second one's gun flying at
    /// the front of the first, able to go through `pen` mm.
    fn shot_at(kind: ShellKind, pen: f32, scale: f32) -> Battle {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
        let assets = Assets::load(root).unwrap();
        let tank = assets.tank("t7-skoda-t-40").unwrap();
        let entries = (0..2).map(|team| Entry {
            name: String::new(),
            team,
            tank: tank.clone(),
            bot: false,
        });
        let rules = Rules {
            countdown: 0,
            damage_scale: scale,
            ..Rules::default()
        };
        let map = assets.map(&assets.maps[0]).unwrap();
        let mut b = Battle::new(map, rules, entries.collect(), 1);
        b.step(DT);
        b.take_events();
        let mut stats = *b.vehicles[1].shell(0);
        (stats.kind, stats.pen, stats.radius) = (kind, [pen; 2], 0.0);
        let hull = b.vehicles[0].places.hull;
        let from = hull.transform_point3(Vec3::new(0.0, 1.2, -8.0));
        let to = hull.transform_point3(Vec3::new(0.0, 1.2, 0.0));
        let shell = Shell {
            id: 77,
            by: 1,
            stats,
            caliber: 76.0,
            from,
            pos: from,
            vel: (to - from).normalize() * stats.velocity,
            age: 0.0,
            vigor: 1.0,
            past: 1,
            main: true,
        };
        b.note_shot(&shell);
        b.shells.push(shell);
        for _ in 0..3 {
            b.fly(DT);
        }
        b
    }

    /// Damage and blocked damage in the events, both by the second tank to the first.
    fn told(b: &Battle) -> (f32, f32) {
        let mut sums = (0.0, 0.0);
        for e in &b.events {
            match *e {
                Event::Damage {
                    tank: 0,
                    by: 1,
                    amount,
                    ..
                } => sums.0 += amount,
                Event::Blocked {
                    tank: 0,
                    by: 1,
                    shell: 77,
                    amount,
                } => sums.1 += amount,
                _ => {}
            }
        }
        sums
    }

    #[test]
    fn armour_blocks_what_the_shell_would_have_done() {
        let b = shot_at(ShellKind::Ap, 1.0, 0.5);
        let full = b.vehicles[1].shell(0).damage * 0.5;
        assert_eq!(told(&b), (0.0, full));
        assert_eq!(b.vehicles[0].log.blocked, full);
        assert_eq!(b.vehicles[1].damage_done, 0.0);
    }

    #[test]
    fn a_shell_that_pierces_is_not_blocked() {
        let b = shot_at(ShellKind::Ap, 2000.0, 1.0);
        let (done, blocked) = told(&b);
        assert!(done > 0.0 && blocked == 0.0);
        assert_eq!(b.vehicles[0].log.blocked, 0.0);
        assert_eq!(b.vehicles[1].damage_done, done);
    }

    #[test]
    fn high_explosive_blocks_only_what_it_did_not_do() {
        let b = shot_at(ShellKind::He, 1.0, 1.0);
        let (done, blocked) = told(&b);
        let full = b.vehicles[1].shell(0).damage;
        assert!((done - full * 0.4).abs() < 0.01, "{done} of {full}");
        assert!((done + blocked - full).abs() < 0.01);
    }

    #[test]
    fn what_bursts_outside_does_its_share_whatever_the_armour() {
        for (kind, share) in [
            (ShellKind::He, 0.4),
            (ShellKind::Aphe, 0.4),
            (ShellKind::Hesh, 0.55),
        ] {
            // Stopped by a little, and by far.
            for pen in [1.0, 40.0] {
                let b = shot_at(kind, pen, 1.0);
                let full = b.vehicles[1].shell(0).damage;
                let done = told(&b).0;
                assert!(
                    (done - full * share).abs() < 0.01,
                    "{kind:?}: {done} of {full}"
                );
            }
            // HE always goes off on the first thing it meets, here a mudguard.
            if kind != ShellKind::He {
                let b = shot_at(kind, 2000.0, 1.0);
                assert!(told(&b).1 == 0.0, "{kind:?} gets through");
            }
        }
    }

    #[test]
    fn a_shot_keeps_what_it_did_and_where() {
        let b = shot_at(ShellKind::Ap, 2000.0, 1.0);
        let [s] = &b.shots[..] else {
            panic!("{:?}", b.shots)
        };
        assert_eq!((s.shell, s.by, s.target), (77, 1, Some(0)));
        assert_eq!(s.hit, Some(Hit::Pierced));
        assert_eq!((s.damage, s.splash), (told(&b).0, 0.0));
        assert!(s.pen > s.armor && s.armor > 0.0 && s.far > 1.0);
        let strike = s.strike.as_ref().unwrap();
        // From ahead, where the front looks along -Z.
        assert!(strike.way.z > 0.99 && strike.at.z < 0.0 && strike.at.x.abs() < 0.1);
        assert_eq!(strike.guns.len(), b.vehicles[0].guns.len());
        for tank in 0..2 {
            assert_eq!(b.shots_of(tank), b.shots);
        }

        let b = shot_at(ShellKind::Ap, 1.0, 1.0);
        let s = &b.shots[0];
        assert!(matches!(s.hit, Some(Hit::Stopped | Hit::Bounced)), "{s:?}");
        assert!(s.damage == 0.0 && !s.fatal && s.armor > s.pen);
    }

    /// Lets a large shell of the second tank fall on a spot seen from the first.
    fn drop_at(b: &mut Battle, spot: Vec3) {
        let mut stats = *b.vehicles[1].shell(0);
        (stats.kind, stats.damage, stats.radius) = (ShellKind::He, 2000.0, 12.0);
        let from = b.vehicles[0].places.hull.transform_point3(spot) + Vec3::Y * 15.0;
        let shell = Shell {
            id: 78,
            by: 1,
            stats,
            caliber: 150.0,
            from,
            pos: from,
            vel: Vec3::NEG_Y * 600.0,
            age: 0.0,
            vigor: 1.0,
            past: 1,
            main: true,
        };
        b.note_shot(&shell);
        b.shells.push(shell);
        for _ in 0..3 {
            b.fly(DT);
        }
    }

    #[test]
    fn a_burst_beside_a_tank_has_it_for_a_target() {
        let mut b = shot_at(ShellKind::Ap, 1.0, 1.0);
        let before = b.vehicles[0].hp;
        drop_at(&mut b, Vec3::X * 4.0);
        let s = b.shots.last().unwrap();
        assert!(matches!(s.hit, Some(Hit::Ground | Hit::Object)), "{s:?}");
        assert_eq!(s.target, Some(0));
        assert!(s.damage > 0.0 && (before - b.vehicles[0].hp - s.damage).abs() < 1.0);
        assert!(s.strike.as_ref().unwrap().at.x > 2.0);
        assert!(b.toll.is_none());
    }

    #[test]
    fn what_strikes_the_ground_or_a_wreck_has_no_target() {
        let mut b = shot_at(ShellKind::Ap, 1.0, 1.0);
        drop_at(&mut b, Vec3::X * 30.0);
        let s = b.shots.last().unwrap();
        assert!(s.hit.is_some() && s.target.is_none() && s.strike.is_none());
        assert_eq!((b.shots_of(0).len(), b.shots_of(1).len()), (1, 2));

        let mut b = shot_at(ShellKind::Ap, 1.0, 1.0);
        b.vehicles[0].hp = 0.0;
        drop_at(&mut b, Vec3::ZERO);
        let s = b.shots.last().unwrap();
        assert_eq!((s.hit, s.target), (Some(Hit::Object), None));
    }

    #[test]
    fn misses_make_room_for_later_shots() {
        let mut b = shot_at(ShellKind::Ap, 2000.0, 1.0);
        let mut shell = Shell {
            id: 100,
            by: 1,
            stats: *b.vehicles[1].shell(0),
            caliber: 76.0,
            from: Vec3::ZERO,
            pos: Vec3::ZERO,
            vel: Vec3::ZERO,
            age: 0.0,
            vigor: 1.0,
            past: 1,
            main: true,
        };
        for _ in 0..500 {
            shell.id += 1;
            b.note_shot(&shell);
        }
        assert_eq!(b.shots.len(), 400);
        assert_eq!((b.shots[0].shell, b.shots[399].shell), (77, 600));
    }

    #[test]
    fn a_fire_tells_all_it_did_once_a_second() {
        let mut b = shot_at(ShellKind::Ap, 1.0, 1.0);
        b.take_events();
        let before = b.vehicles[0].hp;
        b.ignite(0, 1);
        for _ in 0..(9.0 / DT) as usize {
            b.step(DT);
        }
        let told: Vec<f32> = b
            .events
            .iter()
            .filter_map(|e| match e {
                Event::Damage {
                    reason: Reason::Fire,
                    amount,
                    ..
                } => Some(*amount),
                _ => None,
            })
            .collect();
        assert_eq!(told.len(), 8);
        let lost = before - b.vehicles[0].hp;
        assert!((told.iter().sum::<f32>() - lost).abs() < 0.1);
        assert!((b.vehicles[1].damage_done - lost).abs() < 0.1);
    }

    #[test]
    fn a_rack_that_blows_out_costs_health_and_shells_but_not_the_tank() {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
        let assets = Assets::load(root).unwrap();
        let stock = assets.tank("t7-skoda-t-40").unwrap();
        let safe = assets.equip(stock, &["blow-out-panels".to_string()]);
        let entries = [safe, stock.clone(), stock.clone()];
        let entries = entries.into_iter().enumerate().map(|(i, tank)| Entry {
            name: String::new(),
            team: u8::from(i == 2),
            tank,
            bot: false,
        });
        let map = assets.map(&assets.maps[0]).unwrap();
        let mut b = Battle::new(map, Rules::default(), entries.collect(), 1);
        let full = b.vehicles[0].hp;
        let rounds = b.vehicles[0].guns[0].ammo;
        for i in [0, 1] {
            b.hurt_module(i, ModuleKind::Ammo, 1e6, 2);
        }
        assert!((b.vehicles[0].hp / full - 1.0 + BLOWN).abs() < 0.01);
        assert_eq!(b.vehicles[0].guns[0].ammo, rounds / 2);
        assert!(!b.vehicles[1].alive());
    }
}
