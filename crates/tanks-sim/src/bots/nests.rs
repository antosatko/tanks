//! The map's places for playing around vision (`MapDef::hides`): at the start,
//! tank destroyers go to those for guns and light tanks to those for scouts, look
//! out from behind the bushes there, and move on when nobody comes any more.

use glam::Vec2;
use tanks_core::{Class, map::NestKind};

use super::{Goal, Mind, groups, guess::Guess};
use crate::{battle::Battle, ground::Ground, nav::above, vehicle::Vehicle};

/// Metres off its route to which a tank goes for one.
const OFF: f32 = 200.0;
/// Metres from the place for guns towards the bushes, where a tank sees past them.
const PEEK: f32 = 15.0;
/// The time in the battle by which it has to be there, in seconds.
const BY: f32 = 100.0;
/// Seconds the way there may take, at the share of its top speed that a tank keeps up.
const WAY: (f32, f32) = (65.0, 0.55);
/// Metres from an enemy at which it stops for him on the way.
const MEET: f32 = 140.0;
/// Seconds it stays after it came or last hurt somebody, and all in all.
const STAY: [f32; 2] = [50.0, 150.0];
/// The time in the battle, in seconds, from which it leaves if hardly anybody is to be
/// expected in its view. Before, they may still be on their way.
const EMPTY: f32 = 95.0;
/// An enemy nearer than that ends the hiding.
const NEAR: f32 = 60.0;
/// The number of the group of one who comes back, which then finds another.
const ALONE: usize = 1000;

#[derive(Clone, Copy, Debug)]
pub(super) struct Nest {
    kind: NestKind,
    spot: Vec2,
    /// Where it looks from.
    look: Vec2,
    target: Vec2,
    came: Option<f32>,
    /// When it came or last hurt somebody, and the damage it had done then.
    fresh: (f32, f32),
}

impl Nest {
    /// Where a shot does not give it away, for one who is there.
    pub fn back(&self, here: Vec2) -> Option<Vec2> {
        (self.kind == NestKind::Gun && self.came.is_some() && self.spot.distance(here) < 30.0)
            .then_some(self.spot)
    }
}

/// Gives a team's places to those whose route comes by, to so many with guns and so many scouts.
pub(super) fn assign(
    minds: &mut [Mind],
    ground: &Ground,
    vehicles: &[Vehicle],
    team: u8,
    mut left: [usize; 2],
) {
    let mut pairs: Vec<(f32, usize, usize)> = Vec::new();
    let hides = &ground.map.hides;
    for (h, hide) in hides.iter().enumerate().filter(|h| h.1.team == team) {
        for (i, v) in vehicles.iter().enumerate() {
            let class = match hide.kind {
                NestKind::Gun => Class::Td,
                NestKind::Scout => Class::Light,
            };
            if v.team == team && v.bot && v.tank.stats.class == class && minds[i].tactics {
                let way = v.body.flat().distance(hide.spot) * 1.25;
                if way < WAY.0 * WAY.1 * v.tank.stats.speed / 3.6 {
                    pairs.push((groups::off(&minds[i].route, hide.spot), i, h));
                }
            }
        }
    }
    pairs.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut taken = vec![false; hides.len()];
    for (off, i, h) in pairs {
        let hide = &hides[h];
        let left = &mut left[(hide.kind == NestKind::Scout) as usize];
        if off > OFF || taken[h] || minds[i].nest.is_some() || *left == 0 {
            continue;
        }
        (*left, taken[h]) = (*left - 1, true);
        let way = (hide.target - hide.spot).normalize_or_zero();
        minds[i].nest = Some(Nest {
            kind: hide.kind,
            spot: hide.spot,
            look: hide.spot
                + way
                    * if hide.kind == NestKind::Gun {
                        PEEK
                    } else {
                        0.0
                    },
            target: hide.target,
            came: None,
            fresh: (0.0, 0.0),
        });
        // Nobody waits for it.
        minds[i].group = None;
    }
}

/// On the way to its nest, and while it looks out there. None once an enemy is
/// to be fought, or if there is none.
pub(super) fn keep(mind: &mut Mind, battle: &Battle, i: usize, guess: &Guess) -> Option<Goal> {
    let mut nest = mind.nest?;
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    let now = battle.time;
    let near = battle.vehicles.iter().enumerate().any(|(k, v)| {
        v.team != me.team
            && v.alive()
            && battle.known(k, me.team)
            && v.body.flat().distance(here) < NEAR
    });
    if me.damage_done > nest.fresh.1 {
        nest.fresh = (now, me.damage_done);
    }
    let over = match nest.came {
        None => now > BY,
        Some(came) => {
            let empty = guess.any() && guess.around(battle, me.team, nest.target, 160.0).0 < 0.3;
            now > nest.fresh.0 + STAY[0]
                || now > came + STAY[1]
                || mind.target.is_none() && empty && now > EMPTY
        }
    };
    if over || near || mind.sniped > 0.0 {
        mind.nest = None;
        (mind.group, mind.loner) = (Some(ALONE + i), false);
        let legs = mind.route.iter().enumerate();
        let legs = legs.map(|(n, p)| (p.distance(here), n));
        mind.leg = legs
            .min_by(|a, b| a.0.total_cmp(&b.0))
            .map_or(mind.leg, |n| n.1);
        return None;
    }
    let there = here.distance(nest.look) < 2.0;
    if there && nest.came.is_none() {
        (nest.came, nest.fresh.0) = (Some(now), now);
    }
    mind.nest = Some(nest);
    // Whoever is on the way shoots as it drives, and who scouts unseen stays so; the others
    // fight from the best place around.
    if let Some(j) = mind.target {
        let far = battle.vehicles[j].body.flat().distance(here) > MEET;
        let on = nest.came.is_none() && far && me.seen <= 0.0;
        if !on && !(there && nest.kind == NestKind::Scout && me.seen <= 0.0) {
            return None;
        }
    }
    mind.post = None;
    if !there {
        return Some(Goal::Post(nest.look));
    }
    if mind.target.is_none() {
        mind.last_seen = Some(above(&battle.ground, nest.target, 1.5));
    }
    mind.hold = 1.0;
    Some(Goal::Wait)
}
