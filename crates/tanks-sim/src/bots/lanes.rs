//! Which of the map's routes each bot takes, by what its tank is good at.

use glam::Vec2;
use tanks_core::Class;

use crate::{geom::Dice, ground::Ground, nav::above, vehicle::Vehicle};

/// How much a friend on the same route speaks against it.
pub(super) const CROWD: f32 = 0.55;

/// How each route is, from -1 to 1 among those of its map.
struct Lane {
    /// How far one sees from it: streets are low, fields high.
    open: f32,
    long: f32,
    draw: f32,
}

fn lanes(ground: &Ground) -> Vec<Lane> {
    let raw: Vec<(f32, f32)> = ground
        .map
        .routes
        .iter()
        .map(|r| {
            let n = r.points.len();
            let (mut sum, mut rays) = (0.0, 0.0f32);
            // The bases are the same for all of them.
            for p in r.points[n / 6..(n - n / 6).max(n / 6)].iter().step_by(3) {
                let eye = above(ground, *p, 2.2);
                for k in 0..12 {
                    let d = Vec2::from_angle(k as f32 * std::f32::consts::TAU / 12.0);
                    let met = ground.ray(eye, glam::Vec3::new(d.x, 0.0, d.y), 200.0);
                    sum += met.map_or(200.0, |m| m.distance);
                    rays += 1.0;
                }
            }
            let long = r.points.windows(2).map(|w| w[0].distance(w[1])).sum();
            (sum / rays.max(1.0), long)
        })
        .collect();
    let scaled = |f: fn(&(f32, f32)) -> f32| -> Vec<f32> {
        let low = raw.iter().map(f).fold(f32::MAX, f32::min);
        let high = raw.iter().map(f).fold(f32::MIN, f32::max);
        raw.iter()
            .map(|r| (f(r) - low) / (high - low).max(0.01) * 2.0 - 1.0)
            .collect()
    };
    let (open, long) = (scaled(|r| r.0), scaled(|r| r.1));
    let both = open.into_iter().zip(long).zip(&ground.map.routes);
    both.map(|((open, long), route)| Lane {
        open,
        long,
        draw: route.draw,
    })
    .collect()
}

/// How well a route suits a class.
fn suits(class: Class, lane: &Lane) -> f32 {
    lane.draw
        + match class {
            // Room to go round, and there first.
            Class::Light => 0.4 * lane.open + 0.4 * lane.long,
            Class::Medium => 0.2 * lane.long,
            // Short sight lines and walls to lean on.
            Class::Heavy => -0.8 * lane.open - 0.2 * lane.long,
            Class::Td => 0.7 * lane.open - 0.2 * lane.long,
            Class::Spg => 0.6 * lane.open - 0.4 * lane.long,
        }
}

/// How well each route suits a class.
pub(super) fn liked(ground: &Ground, class: Class) -> Vec<f32> {
    lanes(ground).iter().map(|l| suits(class, l)).collect()
}

/// The route of every vehicle.
pub(super) fn assign(
    ground: &Ground,
    vehicles: &[Vehicle],
    crowd: [(f32, bool); 2],
    dice: &mut Dice,
) -> Vec<usize> {
    let lanes = lanes(ground);
    let mut taken = vec![[0u32; 2]; lanes.len()];
    let mut order: Vec<usize> = (0..vehicles.len()).collect();
    // Those with the strongest wishes choose first.
    order.sort_by_key(|i| match vehicles[*i].tank.stats.class {
        Class::Heavy => 0,
        Class::Td | Class::Spg => 1,
        Class::Light => 2,
        Class::Medium => 3,
    });
    let mut out = vec![0; vehicles.len()];
    for i in order {
        let v = &vehicles[i];
        let team = v.team as usize;
        let scout = crowd[team].1 && v.tank.stats.class == Class::Light;
        let each = if scout { CROWD } else { crowd[team].0 };
        let mut best = (f32::MIN, 0);
        for (k, lane) in lanes.iter().enumerate() {
            let score = suits(v.tank.stats.class, lane) - each * taken[k][team] as f32
                + dice.range(0.0, 0.6);
            if score > best.0 {
                best = (score, k);
            }
        }
        out[i] = best.1;
        if let Some(t) = taken.get_mut(best.1) {
            t[team] += 1;
        }
    }
    out
}

/// Splits a team's bots into small groups over the routes, as evenly as it goes: the route of
/// each of them. Players go where they like and are left out.
pub(super) fn groups(
    ground: &Ground,
    vehicles: &[Vehicle],
    team: u8,
    dice: &mut Dice,
) -> Vec<(usize, usize)> {
    let lanes = lanes(ground);
    let bots: Vec<usize> = (0..vehicles.len())
        .filter(|i| vehicles[*i].team == team && vehicles[*i].bot)
        .collect();
    if bots.is_empty() || lanes.is_empty() {
        return Vec::new();
    }
    // Pairs at least; where there are more routes than pairs, some stay empty this time.
    let count = bots.len().div_ceil(2).min(lanes.len());
    let mut order: Vec<(f32, usize)> = (0..lanes.len())
        .map(|k| (lanes[k].draw * 0.5 + dice.range(0.0, 1.0), k))
        .collect();
    order.sort_by(|a, b| b.0.total_cmp(&a.0));
    order.truncate(count);
    // Which of the groups are the bigger ones is left to chance, too.
    for k in (1..order.len()).rev() {
        order.swap(k, dice.below(k + 1));
    }
    let wish: Vec<Vec<f32>> = bots
        .iter()
        .map(|i| {
            let class = vehicles[*i].tank.stats.class;
            let one = |o: &(f32, usize)| suits(class, &lanes[o.1]) + dice.range(0.0, 0.5);
            order.iter().map(one).collect()
        })
        .collect();
    let mut at: Vec<usize> = (0..bots.len()).map(|n| n % count).collect();
    let all: f32 = bots.iter().map(|i| vehicles[*i].hp).sum();
    let value = |at: &[usize]| -> f32 {
        let mut sum: f32 = at.iter().enumerate().map(|(n, k)| wish[n][*k]).sum();
        for k in 0..count {
            let (mut size, mut front, mut spgs, mut hp) = (0, 0, 0, 0.0);
            for (n, _) in at.iter().enumerate().filter(|(_, g)| **g == k) {
                let v = &vehicles[bots[n]];
                size += 1;
                hp += v.hp;
                match v.tank.stats.class {
                    Class::Spg => spgs += 1,
                    Class::Td => {}
                    _ => front += 1,
                }
            }
            // Somebody has to go first, and guns that need cover should not be among themselves.
            sum -= if front == 0 { 1.5 } else { 0.0 };
            sum -= if size > 1 && spgs > 1 { 1.5 } else { 0.0 };
            sum -= (hp * count as f32 / all.max(1.0) - 1.0).abs();
        }
        sum
    };
    // Two change places as long as that makes it better.
    let mut best = value(&at);
    for _ in 0..12 {
        let before = best;
        for a in 0..at.len() {
            for b in a + 1..at.len() {
                if at[a] == at[b] {
                    continue;
                }
                at.swap(a, b);
                let now = value(&at);
                if now > best {
                    best = now;
                } else {
                    at.swap(a, b);
                }
            }
        }
        if best <= before {
            break;
        }
    }
    bots.iter().zip(at).map(|(i, k)| (*i, order[k].1)).collect()
}
