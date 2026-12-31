//! What the player's shells did to others and what was done to the player, blow
//! by blow, put together from the battle's events. `feed.rs` puts it into words,
//! `marks.rs` shows it around the cross.

use bevy::prelude::*;
use tanks_core::{ModuleKind, ShellKind};
use tanks_sim::{Event, Hit, Reason, vehicle::Shape};

/// Seconds a blow is told of, and one with an explanation to read.
pub const KEEP: f32 = 4.5;
const READ: f32 = 7.0;
/// Seconds within which small shells count as one burst.
const BURST: f32 = 1.5;
/// Blows told of at a time, on each side.
pub const MOST: usize = 3;
/// Shells remembered while they fly, of all tanks.
const SHOTS: usize = 600;

/// A shell on its way.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Shot {
    id: u32,
    by: u8,
    pub gun: u8,
    pub kind: ShellKind,
    pub caliber: f32,
    pub pos: Vec3,
    pub vel: Vec3,
}

impl Shot {
    pub fn is(&self, shell: u32) -> bool {
        self.id == shell
    }

    /// One of many: they are told of together.
    fn small(&self) -> bool {
        self.caliber < 20.0 || self.kind == ShellKind::Flame
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum How {
    Pierced,
    Bounced,
    Stopped,
    /// High explosive that went off beside the tank.
    Near,
    Burnt,
    Rammed,
    /// Not a blow: the crew has mended something.
    Mended,
}

/// One blow, or a burst of small ones.
#[derive(Clone, Debug, PartialEq)]
pub struct Strike {
    /// Who suffered it, or who dealt it to the player.
    pub other: u8,
    pub how: How,
    pub shot: Option<Shot>,
    pub damage: f32,
    pub blocked: f32,
    pub modules: Vec<(ModuleKind, Shape)>,
    pub fire: bool,
    pub killed: bool,
    /// Why it failed, and what to do about it.
    pub why: String,
    /// Where it came from.
    pub from: Option<Vec3>,
    pub age: f32,
}

impl Strike {
    fn new(other: u8, how: How, shot: Option<Shot>) -> Self {
        Self {
            other,
            how,
            shot,
            damage: 0.0,
            blocked: 0.0,
            modules: Vec::new(),
            fire: false,
            killed: false,
            why: String::new(),
            from: shot.map(|s| s.pos),
            age: 0.0,
        }
    }

    pub fn small(&self) -> bool {
        self.shot.is_some_and(|s| s.small())
    }

    pub fn flame(&self) -> bool {
        self.shot.is_some_and(|s| s.kind == ShellKind::Flame)
    }

    /// Whether it did any harm at all.
    pub fn harmed(&self) -> bool {
        self.damage > 0.0 || self.killed || self.fire || !self.modules.is_empty()
    }
}

/// How a shot of the player's went, for the marker around the cross.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Mark {
    Failed,
    Harmed,
    Killed,
}

impl Mark {
    /// Seconds it shows.
    pub fn lasts(self) -> f32 {
        match self {
            Self::Killed => 0.8,
            _ => 0.35,
        }
    }
}

#[derive(Resource, Default)]
pub struct Strikes {
    shots: Vec<Shot>,
    /// The shell of the last impact: what comes right after it is its doing.
    last: Option<Shot>,
    /// By the player and against them, the newest last.
    pub dealt: Vec<Strike>,
    pub got: Vec<Strike>,
    /// The last mark, and its age.
    pub mark: Option<(Mark, f32)>,
}

impl Strikes {
    pub fn tick(&mut self, dt: f32) {
        for list in [&mut self.dealt, &mut self.got] {
            list.iter_mut().for_each(|s| s.age += dt);
            list.retain(|s| s.age < if s.why.is_empty() { KEEP } else { READ });
        }
        if let Some((mark, age)) = &mut self.mark {
            *age += dt;
            if *age > mark.lasts() {
                self.mark = None;
            }
        }
    }

    /// Drops the oldest beyond what there is room for.
    pub fn trim(&mut self) {
        for list in [&mut self.dealt, &mut self.got] {
            let extra = list.len().saturating_sub(MOST);
            list.drain(..extra);
        }
        let old = self.shots.len().saturating_sub(SHOTS);
        self.shots.drain(..old);
    }

    /// The server's number for a shot already shown under another.
    pub fn confirm(&mut self, shown: u32, id: u32) {
        if let Some(shot) = self.shots.iter_mut().rev().find(|s| s.id == shown) {
            shot.id = id;
        }
    }

    pub fn mended(&mut self, you: u8, kind: ModuleKind) {
        let mut strike = Strike::new(you, How::Mended, None);
        strike.modules.push((kind, Shape::Whole));
        self.got.push(strike);
    }

    fn set_mark(&mut self, mark: Mark) {
        if self.mark.is_none_or(|(old, _)| old <= mark) {
            self.mark = Some((mark, 0.0));
        }
    }

    /// The list a blow between two tanks belongs to, and who else is in it.
    fn side(&mut self, you: u8, tank: u8, by: u8) -> Option<(&mut Vec<Strike>, u8)> {
        match (tank == you, by == you) {
            (false, true) => Some((&mut self.dealt, tank)),
            (true, false) => Some((&mut self.got, by)),
            _ => None,
        }
    }

    /// The blow of this very moment between two tanks. Without one, something
    /// went off near the tank.
    fn fresh(&mut self, you: u8, tank: u8, by: u8) -> Option<&mut Strike> {
        let shot = self.last.filter(|s| s.by == by);
        let (list, other) = self.side(you, tank, by)?;
        // Several shells may strike at once. A collision has none.
        let its = |s: &Strike| match s.how {
            How::Burnt | How::Mended => false,
            How::Rammed => true,
            _ => s.shot.map(|s| s.id) == shot.map(|s| s.id),
        };
        let now = |s: &Strike| s.other == other && s.age == 0.0 && its(s);
        let at = list.iter().rposition(now).unwrap_or_else(|| {
            list.push(Strike::new(other, How::Near, shot));
            list.len() - 1
        });
        Some(&mut list[at])
    }

    /// Takes in an event. All of one moment have to come before the next `tick`.
    pub fn take(&mut self, event: &Event, you: u8) {
        match *event {
            Event::Fired {
                tank,
                gun,
                shell,
                kind,
                caliber,
                pos,
                vel,
                ..
            } => self.shots.push(Shot {
                id: shell,
                by: tank,
                gun,
                kind,
                caliber,
                pos,
                vel,
            }),
            Event::Impact {
                shell, hit, tank, ..
            } => {
                self.last = self.shots.iter().rev().find(|s| s.id == shell).copied();
                let (Some(shot), Some(tank)) = (self.last, tank) else {
                    return;
                };
                let how = match hit {
                    Hit::Pierced => How::Pierced,
                    Hit::Bounced => How::Bounced,
                    _ => How::Stopped,
                };
                let Some((list, other)) = self.side(you, tank, shot.by) else {
                    return;
                };
                let same = |s: &&mut Strike| {
                    let old = s.shot.map(|o| (o.kind, o.caliber));
                    (s.other, old) == (other, Some((shot.kind, shot.caliber)))
                        && s.age < BURST
                        && !s.killed
                };
                if shot.small()
                    && let Some(burst) = list.iter_mut().rev().find(same)
                {
                    if how == How::Pierced {
                        burst.how = how;
                    }
                    (burst.shot, burst.from, burst.age) = (Some(shot), Some(shot.pos), 0.0);
                } else {
                    list.push(Strike::new(other, how, Some(shot)));
                }
                if shot.by == you {
                    let through = how == How::Pierced || shot.kind == ShellKind::Flame;
                    self.set_mark(if through { Mark::Harmed } else { Mark::Failed });
                }
            }
            Event::Blocked {
                tank, by, amount, ..
            } => {
                if let Some(strike) = self.fresh(you, tank, by) {
                    strike.blocked += amount;
                }
            }
            Event::Damage {
                tank,
                by,
                amount,
                reason,
            } => {
                let how = match reason {
                    Reason::Fire => How::Burnt,
                    Reason::Ram => How::Rammed,
                    _ => {
                        if let Some(strike) = self.fresh(you, tank, by) {
                            strike.damage += amount;
                            if by == you {
                                self.set_mark(Mark::Harmed);
                            }
                        }
                        return;
                    }
                };
                let Some((list, other)) = self.side(you, tank, by) else {
                    return;
                };
                let same = |s: &&mut Strike| (s.other, s.how) == (other, how);
                // A fire goes on and on.
                match list.iter_mut().rev().find(same) {
                    Some(fire) if how == How::Burnt => {
                        (fire.damage, fire.age) = (fire.damage + amount, 0.0);
                    }
                    _ => {
                        let mut strike = Strike::new(other, how, None);
                        strike.damage = amount;
                        list.push(strike);
                    }
                }
            }
            Event::Module {
                tank,
                by,
                kind,
                shape,
            } if shape != Shape::Whole => {
                if let Some(strike) = self.fresh(you, tank, by) {
                    strike.modules.retain(|m| m.0 != kind);
                    strike.modules.push((kind, shape));
                }
            }
            Event::Fire { tank, by } => {
                if let Some(strike) = self.fresh(you, tank, by) {
                    strike.fire = true;
                }
            }
            Event::Killed { tank, by, reason } => {
                let burnt = reason == Reason::Fire;
                let Some((list, other)) = self.side(you, tank, by) else {
                    return;
                };
                let its = |s: &&mut Strike| s.other == other && (s.how == How::Burnt) == burnt;
                if let Some(strike) = list.iter_mut().rev().find(its) {
                    strike.killed = true;
                }
                if by == you {
                    self.set_mark(Mark::Killed);
                }
            }
            _ => {}
        }
    }
}

/// How far each team has got with the other's base, and what it has just lost of it.
#[derive(Resource, Default)]
pub struct Bases {
    last: [f32; 2],
    /// By team: how much, and how long ago.
    pub lost: [Option<(f32, f32)>; 2],
}

impl Bases {
    pub fn watch(&mut self, now: [f32; 2], dt: f32) {
        for team in 0..2 {
            let lost = &mut self.lost[team];
            if let Some((_, age)) = lost {
                *age += dt;
            }
            *lost = lost.filter(|(_, age)| *age < KEEP);
            let fell = self.last[team] - now[team];
            if fell >= 1.0 {
                *lost = Some((fell + lost.map_or(0.0, |l| l.0), 0.0));
            }
        }
        self.last = now;
    }
}

#[cfg(test)]
mod tests {
    use tanks_core::GunKind;

    use super::*;

    const YOU: u8 = 0;

    fn fired(tank: u8, shell: u32, caliber: f32) -> Event {
        Event::Fired {
            tank,
            gun: 0,
            gun_kind: GunKind::Cannon,
            shell,
            kind: ShellKind::Ap,
            caliber,
            pos: Vec3::X * tank as f32,
            vel: Vec3::Z,
        }
    }

    fn impact(shell: u32, hit: Hit, tank: u8) -> Event {
        Event::Impact {
            shell,
            pos: Vec3::ZERO,
            normal: Vec3::Y,
            hit,
            tank: Some(tank),
        }
    }

    fn damage(tank: u8, by: u8, amount: f32, reason: Reason) -> Event {
        Event::Damage {
            tank,
            by,
            amount,
            reason,
        }
    }

    fn after(events: &[Event]) -> Strikes {
        let mut strikes = Strikes::default();
        events.iter().for_each(|e| strikes.take(e, YOU));
        strikes
    }

    #[test]
    fn all_that_a_shell_does_is_one_blow() {
        let s = after(&[
            fired(YOU, 1, 76.0),
            fired(3, 2, 76.0),
            impact(1, Hit::Pierced, 5),
            Event::Module {
                tank: 5,
                by: YOU,
                kind: ModuleKind::Fuel,
                shape: Shape::Broken,
            },
            Event::Fire { tank: 5, by: YOU },
            damage(5, YOU, 200.0, Reason::Shell),
            Event::Killed {
                tank: 5,
                by: YOU,
                reason: Reason::Shell,
            },
            // Between two others.
            impact(2, Hit::Pierced, 5),
            damage(5, 3, 90.0, Reason::Shell),
        ]);
        assert!(s.got.is_empty());
        let [blow] = &s.dealt[..] else {
            panic!("{:?}", s.dealt)
        };
        assert_eq!(
            (blow.other, blow.how, blow.damage),
            (5, How::Pierced, 200.0)
        );
        assert!(blow.fire && blow.killed && blow.modules.len() == 1);
        assert_eq!(s.mark, Some((Mark::Killed, 0.0)));
    }

    #[test]
    fn a_stopped_shell_tells_who_fired_it_from_where_and_what_it_would_have_done() {
        let s = after(&[
            fired(4, 9, 76.0),
            impact(9, Hit::Bounced, YOU),
            Event::Blocked {
                tank: YOU,
                by: 4,
                shell: 9,
                amount: 240.0,
            },
        ]);
        let [blow] = &s.got[..] else {
            panic!("{:?}", s.got)
        };
        assert_eq!(
            (blow.other, blow.how, blow.blocked),
            (4, How::Bounced, 240.0)
        );
        assert_eq!(blow.from, Some(Vec3::X * 4.0));
        assert!(!blow.harmed() && s.dealt.is_empty() && s.mark.is_none());
    }

    #[test]
    fn bursts_and_fires_add_up_but_shells_do_not() {
        let mut s = Strikes::default();
        for shell in 0..4 {
            s.tick(0.1);
            s.take(&fired(YOU, shell, 7.9), YOU);
            s.take(&impact(shell, Hit::Pierced, 5), YOU);
            s.take(&damage(5, YOU, 3.0, Reason::Shell), YOU);
            s.take(&damage(6, YOU, 10.0, Reason::Fire), YOU);
        }
        let sums: Vec<_> = s.dealt.iter().map(|d| (d.how, d.damage)).collect();
        assert_eq!(sums, [(How::Pierced, 12.0), (How::Burnt, 40.0)]);
        for shell in 10..12 {
            s.tick(0.1);
            s.take(&fired(YOU, shell, 76.0), YOU);
            s.take(&impact(shell, Hit::Bounced, 5), YOU);
        }
        assert_eq!(s.dealt.len(), 4);
        s.trim();
        assert_eq!(s.dealt.len(), MOST);
        s.tick(KEEP);
        assert!(s.dealt.is_empty());
    }

    #[test]
    fn shells_that_strike_at_once_are_not_mixed_up() {
        let blocked = |shell, amount| Event::Blocked {
            tank: YOU,
            by: 4,
            shell,
            amount,
        };
        let mut s = after(&[
            fired(4, 1, 7.9),
            impact(1, Hit::Stopped, YOU),
            blocked(1, 2.0),
        ]);
        s.tick(0.1);
        for e in [
            fired(4, 2, 76.0),
            fired(4, 3, 7.9),
            impact(2, Hit::Pierced, YOU),
            damage(YOU, 4, 160.0, Reason::Shell),
            impact(3, Hit::Stopped, YOU),
            blocked(3, 2.0),
        ] {
            s.take(&e, YOU);
        }
        let sums: Vec<_> = s.got.iter().map(|g| (g.damage, g.blocked)).collect();
        assert_eq!(sums, [(0.0, 4.0), (160.0, 0.0)]);
    }

    #[test]
    fn a_shot_keeps_its_story_under_the_servers_number() {
        let mut s = after(&[fired(YOU, 1 << 31, 76.0)]);
        s.confirm(1 << 31, 12);
        s.take(&impact(12, Hit::Stopped, 5), YOU);
        assert_eq!(s.dealt[0].how, How::Stopped);
        assert_eq!(s.mark, Some((Mark::Failed, 0.0)));
    }

    #[test]
    fn high_explosive_beside_the_tank_counts_without_an_impact_on_it() {
        let ground = Event::Impact {
            shell: 3,
            pos: Vec3::ZERO,
            normal: Vec3::Y,
            hit: Hit::Ground,
            tank: None,
        };
        let s = after(&[
            fired(2, 3, 105.0),
            ground,
            damage(YOU, 2, 30.0, Reason::Shell),
        ]);
        assert_eq!((s.got[0].how, s.got[0].damage), (How::Near, 30.0));
        assert!(s.got[0].from.is_some());
    }

    #[test]
    fn a_base_that_slips_away_is_told_for_a_while() {
        let mut b = Bases::default();
        b.watch([30.0, 0.0], 0.1);
        b.watch([30.5, 0.0], 0.1);
        assert_eq!(b.lost, [None, None]);
        b.watch([0.5, 0.0], 0.1);
        assert_eq!(b.lost, [Some((30.0, 0.0)), None]);
        b.watch([0.0, 0.0], KEEP);
        assert_eq!(b.lost, [None, None]);
    }
}
