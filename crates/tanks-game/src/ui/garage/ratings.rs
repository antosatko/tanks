//! What a tank can do in six numbers, and how that compares within its tier.

use std::{
    collections::HashMap,
    sync::{Arc, OnceLock},
};

use bevy::{math::Affine3A, prelude::*};
use tanks_core::{ShellKind, Tank};
use tanks_sim::{
    armor::{self, Armor, Verdict},
    drive,
};

/// Health, armour, firepower, speed, view and concealment, in this order.
pub type Numbers = [f32; 6];

/// Shooting at every tank from the front takes a moment, so a thread does it.
#[derive(Resource, Clone, Default)]
pub struct Ratings(Arc<OnceLock<HashMap<String, (u8, Numbers)>>>);

impl Ratings {
    pub fn start(tanks: Vec<Arc<Tank>>) -> Self {
        let ratings = Self::default();
        let slot = ratings.0.clone();
        std::thread::spawn(move || {
            let rate = |t: &Arc<Tank>| (t.shape.id.clone(), (t.shape.tier, numbers(t)));
            let _ = slot.set(tanks.iter().map(rate).collect());
        });
        ratings
    }

    pub fn ready(&self) -> bool {
        self.0.get().is_some()
    }

    /// A tank's numbers, and where each lies among its tier: 0 is the least,
    /// 0.5 the average and 1 the most.
    pub fn of(&self, id: &str) -> Option<(Numbers, Numbers)> {
        let all = self.0.get()?;
        let (tier, own) = *all.get(id)?;
        let like: Vec<&Numbers> = all.values().filter(|t| t.0 == tier).map(|t| &t.1).collect();
        Some((
            own,
            std::array::from_fn(|i| share(own[i], like.iter().map(|n| n[i]))),
        ))
    }
}

fn share(own: f32, all: impl Iterator<Item = f32> + Clone) -> f32 {
    let count = all.clone().count().max(1) as f32;
    let mean = all.clone().sum::<f32>() / count;
    // A tier whose tanks are all alike must not look full of differences.
    let widest = all.map(|v| (v - mean).abs()).fold(mean * 0.15, f32::max);
    (0.5 + 0.5 * (own - mean) / widest.max(1e-3)).clamp(0.0, 1.0)
}

/// Damage a minute and damage a shot of the main gun and those firing with it.
pub fn damage(tank: &Tank) -> (f32, f32) {
    let main = tank.shape.guns[0].caliber;
    let guns = tank.shape.guns.iter().zip(&tank.stats.guns);
    let along = guns
        .filter(|(shape, _)| shape.caliber == main)
        .map(|(_, stats)| stats);
    let minute = along
        .map(|g| g.shells[0].damage * g.burst as f32 * 60.0 / g.reload.max(0.1))
        .sum();
    (minute, tank.stats.guns[0].shells[0].damage)
}

fn numbers(tank: &Tank) -> Numbers {
    let (minute, shot) = damage(tank);
    let stats = &tank.stats;
    [
        stats.hp,
        front(tank),
        (minute * shot).sqrt(),
        stats.speed,
        stats.view_range,
        stats.concealment.still * 100.0,
    ]
}

/// Half of the front is thicker than this, as shells from ahead meet it.
fn front(tank: &Tank) -> f32 {
    let armor = Armor::new(&tank.shape);
    let turrets: Vec<f32> = tank.shape.turrets.iter().map(|t| t.rest()).collect();
    let guns = vec![(0.0, 0.0); tank.shape.guns.len()];
    let places = drive::places(tank, Affine3A::IDENTITY, &turrets, &guns);
    let (min, max) = (tank.shape.bounds.min, tank.shape.bounds.max);
    let mut found = Vec::new();
    for y in 0..9 {
        for x in 0..13 {
            let at =
                |low: f32, high: f32, i: i32, n: f32| low + (high - low) * (i as f32 + 0.5) / n;
            let from = Vec3::new(
                at(min.x, max.x, x, 13.0),
                at(min.y, max.y, y, 9.0),
                min.z - 5.0,
            );
            let met = armor.trace(&places, from, Vec3::Z, max.z - min.z + 10.0);
            let out = armor::resolve(&met, Vec3::Z, ShellKind::Ap, 1.0, 1e6);
            match out.verdict {
                Verdict::Pierced => found.push(out.armor),
                // Too slanted for any shell: as good as three times the steel.
                Verdict::Bounced => found.push(out.armor + out.thick * 3.0),
                _ => {}
            }
        }
    }
    found.sort_by(f32::total_cmp);
    found.get(found.len() / 2).copied().unwrap_or(0.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shares_are_measured_from_the_average() {
        let all = [100.0, 200.0, 300.0];
        assert_eq!(all.map(|v| share(v, all.into_iter())), [0.0, 0.5, 1.0]);
        // Hardly any difference shows as hardly any.
        assert!((share(101.0, [99.0, 101.0].into_iter()) - 0.53).abs() < 0.01);
    }
}
