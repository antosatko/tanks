//! Small groups of bots that share a route: they march, fight and end up together.

use glam::Vec2;
use tanks_core::Class;

use super::{Bots, Goal, Mind};
use crate::battle::Battle;

/// Metres one may be ahead of the last of its group, and light tanks, who scout for it.
const LEASH: [f32; 2] = [20.0, 45.0];
/// Metres beyond that at which it stands still.
const SLACK: f32 = 45.0;
/// Seconds it waits like that, and then goes on without them.
const PATIENCE: [f32; 2] = [12.0, 25.0];
/// Seconds between two looks at the groups.
pub(super) const PACE: f32 = 0.4;
/// Metres behind the first of its group at which a tank destroyer and artillery support it.
const TRAIL: [f32; 2] = [50.0, 110.0];
/// The same for hard bots (`craft.rs`), which cover the others from there.
const FARTHER: [f32; 2] = [120.0, 180.0];
/// Metres within which the last of a group joins another one.
const JOIN: f32 = 400.0;
/// No group grows beyond this by those who join it.
const FULL: usize = 4;
/// Metres off its route at which a group minds its own flank and nothing else.
pub(super) const FLANK: f32 = 110.0;
/// Metres within which the others of a group count as being there.
pub(super) const NEAR: f32 = 220.0;

/// One of a group as the others know it.
#[derive(Clone, Copy)]
pub(super) struct Mate {
    pub id: usize,
    pub target: Option<usize>,
}

/// How far from a route a place is.
pub(super) fn off(route: &[Vec2], at: Vec2) -> f32 {
    route
        .iter()
        .map(|p| p.distance(at))
        .fold(f32::MAX, f32::min)
}

/// Metres it has come along its route.
fn come(mind: &Mind, here: Vec2) -> f32 {
    let done = &mind.route[..(mind.leg + 1).min(mind.route.len())];
    let way: f32 = done.windows(2).map(|w| w[0].distance(w[1])).sum();
    way - done.last().map_or(0.0, |p| p.distance(here))
}

impl Bots {
    /// Brings every bot up to date about its group. Called a few times a second.
    pub(super) fn gather(&mut self, battle: &Battle) {
        let alive = |i: usize| battle.vehicles[i].alive();
        let group = |m: &[Mind], i: usize| -> Vec<usize> {
            let Some(own) = m[i].group else {
                return Vec::new();
            };
            let team = battle.vehicles[i].team;
            (0..m.len())
                .filter(|k| {
                    *k != i
                        && alive(*k)
                        && battle.vehicles[*k].team == team
                        && m[*k].group == Some(own)
                })
                .collect()
        };
        for i in 0..self.minds.len() {
            if self.minds[i].group.is_none() || !alive(i) {
                continue;
            }
            let mut mates = group(&self.minds, i);
            if mates.is_empty() && !self.minds[i].loner {
                if let Some(k) = self.nearest(battle, i, &group) {
                    self.join(battle, i, k);
                    mates = group(&self.minds, i);
                }
            }
            let class = battle.vehicles[i].tank.stats.class;
            let come = |k: usize| come(&self.minds[k], battle.vehicles[k].body.flat());
            let own = come(i);
            let trails = if self.minds[i].craft { FARTHER } else { TRAIL };
            // Artillery and who fights are not waited for, and destroyers may trail a little.
            let last = mates
                .iter()
                .filter(|k| {
                    let mate = &self.minds[**k];
                    let calm = matches!(mate.goal, Goal::Advance | Goal::Wait | Goal::Post(_));
                    let class = battle.vehicles[**k].tank.stats.class;
                    calm && mate.target.is_none() && class != Class::Spg
                })
                .map(|k| match battle.vehicles[*k].tank.stats.class {
                    Class::Td => come(*k) + trails[0],
                    _ => come(*k),
                })
                .fold(f32::MAX, f32::min);
            let front = mates
                .iter()
                .filter(|k| {
                    let class = battle.vehicles[**k].tank.stats.class;
                    !matches!(class, Class::Td | Class::Spg)
                })
                .map(|k| come(*k))
                .fold(f32::MIN, f32::max);
            let trail = match class {
                Class::Td => trails[0],
                Class::Spg => trails[1],
                _ => f32::MAX,
            };
            let leash = LEASH[(class == Class::Light) as usize];
            let ahead = if last < f32::MAX {
                own - last - leash
            } else {
                0.0
            };
            let known: Vec<Mate> = mates
                .iter()
                .map(|k| Mate {
                    id: *k,
                    target: self.minds[*k].target,
                })
                .collect();
            let mind = &mut self.minds[i];
            mind.pace = (1.0 - ahead.max(0.0) / SLACK).clamp(0.0, 1.0);
            // Up to `PATIENCE[0]` it counts the wait, beyond that the time it does not wait again.
            if mind.waited > PATIENCE[0] {
                mind.waited += PACE;
                mind.pace = 1.0;
                if mind.waited > PATIENCE[0] + PATIENCE[1] {
                    mind.waited = 0.0;
                }
            } else if mind.pace < 0.5 {
                mind.waited += PACE;
            }
            mind.mates = known;
            mind.left = front - own > trail;
            mind.trails =
                mind.craft && trail < f32::MAX && front > f32::MIN && front - own < trail * 0.7;
        }
    }

    /// Of the nearest group with room for one more, the nearest tank.
    fn nearest(
        &self,
        battle: &Battle,
        i: usize,
        group: &dyn Fn(&[Mind], usize) -> Vec<usize>,
    ) -> Option<usize> {
        let me = &battle.vehicles[i];
        let mut near: Vec<(f32, usize)> = (0..self.minds.len())
            .filter(|k| {
                let v = &battle.vehicles[*k];
                *k != i && v.alive() && v.team == me.team && self.minds[*k].group.is_some()
            })
            .map(|k| (battle.vehicles[k].body.flat().distance(me.body.flat()), k))
            .filter(|n| n.0 < JOIN)
            .collect();
        near.sort_by(|a, b| a.0.total_cmp(&b.0));
        near.into_iter()
            .map(|n| n.1)
            .find(|k| group(&self.minds, *k).len() + 1 < FULL)
    }

    /// Takes the other's route from where it is nearest.
    fn join(&mut self, battle: &Battle, i: usize, k: usize) {
        let here = battle.vehicles[i].body.flat();
        let route = self.minds[k].route.clone();
        // Not back to what the group has behind it.
        let from = self.minds[k].leg.min(route.len() - 1);
        let near = route[..=from].iter().enumerate();
        let leg = near
            .min_by(|a, b| a.1.distance(here).total_cmp(&b.1.distance(here)))
            .map_or(0, |n| n.0);
        let group = self.minds[k].group;
        self.minds[k].loner = false;
        let mind = &mut self.minds[i];
        (mind.route, mind.leg, mind.group) = (route, leg, group);
        mind.path.clear();
    }
}
