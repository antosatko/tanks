//! Where the enemies that nobody sees may be. For each tank the other team keeps
//! a handful of guesses. They drive along the map's routes as a tank of that class
//! would, stop at places worth holding, and go to where their friends are found.
//! A sighting gathers them at one place; a look at an empty place removes those there.

use glam::{Vec2, Vec3};
use tanks_core::Class;

use super::lanes;
use crate::{battle::Battle, geom::Dice, ground::Ground, nav::above, vehicle::Vehicle};

/// Guesses for each tank.
const COUNT: usize = 40;
/// Seconds between two thoughts about the same tank.
const PACE: f32 = 0.5;
/// Metres apart at which guesses belong to the same spot.
const SPOT: f32 = 60.0;

/// How bots use the guesses. Found by `--example tune`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hunch {
    /// Metres around in which enemies matter to a medium tank on its way.
    pub reach: f32,
    /// As long as fewer enemies than this are expected there, it does not stop.
    pub calm: f32,
    /// How much the health of unseen enemies counts against that of seen ones.
    pub fear: f32,
    /// Enemies expected at one spot for which it leaves its route; above 2 never.
    pub hunt: f32,
    /// How long it stays at a lookout, against the usual time.
    pub stay: f32,
    /// Whether tank destroyers and artillery keep back early on even with nobody near.
    pub heed: bool,
    /// Whether the gun points to the likeliest spot on the way.
    pub point: bool,
    /// Whether lookouts are chosen by the likeliest spots.
    pub look: bool,
    /// How much a friend on the same route speaks against it, or, below 0, for it.
    pub crowd: f32,
    /// Whether light tanks spread over the other routes all the same, as scouts.
    pub scouts: bool,
    /// Whether the team goes in small groups over all routes instead, which `crowd` and `scouts`
    /// then have no say in.
    pub groups: bool,
    /// How many tank destroyers and how many light tanks start at the map's places for playing
    /// around vision. Scouts there cost battles: they watch while their friends fight.
    pub nests: [usize; 2],
}

impl Default for Hunch {
    fn default() -> Self {
        Self {
            reach: 475.0,
            calm: 0.72,
            fear: 0.02,
            hunt: 0.46,
            stay: 0.97,
            heed: true,
            point: true,
            look: false,
            crowd: -0.4,
            scouts: true,
            groups: true,
            nests: [2, 0],
        }
    }
}

#[derive(Clone, Copy)]
struct Mote {
    at: Vec2,
    lane: usize,
    leg: usize,
    /// Seconds it still stands.
    pause: f32,
    /// Where it goes before its route.
    pull: Option<Vec2>,
    /// Its share of the tank's top speed.
    haste: f32,
}

#[derive(Default)]
struct Suspect {
    motes: Vec<Mote>,
    due: f32,
    seen: bool,
    /// Its health when it was last seen.
    hp: f32,
}

pub(super) struct Guess {
    /// Teams that go by the health last seen.
    pub fair: [bool; 2],
    /// By vehicle: what the other team thinks of it.
    suspects: Vec<Suspect>,
    /// The routes as each team drives them, and how much each point invites to stay.
    ways: [Vec<Vec<(Vec2, f32)>>; 2],
    dice: Dice,
}

/// How much each point of the routes is worth holding: crossings and long views.
fn strategic(ground: &Ground) -> Vec<Vec<(Vec2, f32)>> {
    let routes = &ground.map.routes;
    let rate = |k: usize, p: Vec2| {
        let crossing = routes
            .iter()
            .enumerate()
            .any(|(l, r)| l != k && r.points.iter().any(|q| q.distance(p) < 22.0));
        let eye = above(ground, p, 2.2);
        let rays = (0..8).map(|n| {
            let d = Vec2::from_angle(n as f32 * std::f32::consts::TAU / 8.0);
            ground
                .ray(eye, Vec3::new(d.x, 0.0, d.y), 200.0)
                .map_or(200.0, |m| m.distance)
        });
        let open = rays.sum::<f32>() / 1600.0;
        0.06 + if crossing { 0.12 } else { 0.0 } + 0.3 * (open - 0.3).max(0.0)
    };
    routes
        .iter()
        .enumerate()
        .map(|(k, r)| r.points.iter().map(|p| (*p, rate(k, *p))).collect())
        .collect()
}

impl Guess {
    pub(super) fn new(ground: &Ground, vehicles: &[Vehicle], seed: u64) -> Self {
        let mut dice = Dice::new(seed ^ 0x6E55);
        let first = strategic(ground);
        let mut second = first.clone();
        second.iter_mut().for_each(|w| w.reverse());
        let ways = [first, second];
        let suspects = vehicles
            .iter()
            .enumerate()
            .map(|(i, v)| {
                let team = &ground.map.teams[v.team as usize];
                let liked = lanes::liked(ground, v.tank.stats.class);
                let mut motes = Vec::new();
                for _ in 0..if ways[0].is_empty() { 0 } else { COUNT } {
                    // It is known where they start and what suits such a tank, not what it chose.
                    let lane = (0..3)
                        .map(|_| dice.below(liked.len()))
                        .max_by(|a, b| liked[*a].total_cmp(&liked[*b]));
                    let lane = if dice.unit() < 0.5 {
                        lane.unwrap_or(0)
                    } else {
                        dice.below(liked.len())
                    };
                    let at = team.spawns[dice.below(team.spawns.len())].pos;
                    let haste = dice.range(0.35, 0.8);
                    motes.push(Mote {
                        at,
                        lane,
                        leg: 0,
                        pause: 0.0,
                        pull: None,
                        haste,
                    });
                }
                Suspect {
                    motes,
                    due: i as f32 * PACE / vehicles.len() as f32,
                    seen: false,
                    hp: v.hp,
                }
            })
            .collect();
        Self {
            fair: [false; 2],
            suspects,
            ways,
            dice,
        }
    }

    /// Whether there are guesses at all: a map without routes gives none.
    pub(super) fn any(&self) -> bool {
        !self.ways[0].is_empty()
    }

    pub(super) fn step(&mut self, battle: &Battle, dt: f32) {
        for i in 0..self.suspects.len() {
            self.suspects[i].due -= dt;
            if self.suspects[i].due <= 0.0 {
                self.suspects[i].due += PACE;
                self.think(battle, i);
            }
        }
    }

    fn think(&mut self, battle: &Battle, i: usize) {
        let v = &battle.vehicles[i];
        let dice = &mut self.dice;
        let suspect = &mut self.suspects[i];
        let ways = &self.ways[v.team as usize];
        if !v.alive() {
            suspect.motes.clear();
            return;
        }
        if suspect.motes.is_empty() {
            return;
        }
        if battle.known(i, 1 - v.team) {
            suspect.seen = true;
            suspect.hp = v.hp;
            suspect.motes.iter_mut().for_each(|m| m.at = v.body.flat());
            return;
        }
        let class = v.tank.stats.class;
        let stay = match class {
            Class::Light => 5.0,
            Class::Medium | Class::Heavy => 7.0,
            Class::Td => 25.0,
            Class::Spg => 45.0,
        };
        if std::mem::take(&mut suspect.seen) {
            // Just lost: it stays, goes on, or falls back.
            for m in &mut suspect.motes {
                let near = |w: &[(Vec2, f32)]| {
                    let all = w.iter().enumerate().map(|(n, p)| (p.0.distance(m.at), n));
                    all.min_by(|a, b| a.0.total_cmp(&b.0))
                        .unwrap_or((f32::MAX, 0))
                };
                let tried = (0..2)
                    .map(|_| dice.below(ways.len()))
                    .map(|l| (near(&ways[l]), l));
                let Some(((_, leg), lane)) = tried.min_by(|a, b| a.0.0.total_cmp(&b.0.0)) else {
                    continue;
                };
                (m.lane, m.leg, m.pause, m.pull) = (lane, leg, 0.0, None);
                match dice.unit() {
                    d if d < 0.45 => m.pause = stay * dice.range(0.3, 2.0),
                    d if d < 0.65 => m.pull = Some(ways[lane][leg.saturating_sub(4)].0),
                    _ => {}
                }
            }
        }
        // Where the battle is, as the guessing team knows it: enemies come to help.
        let found: Vec<Vec2> = battle
            .vehicles
            .iter()
            .enumerate()
            .filter(|(k, o)| {
                *k != i
                    && o.alive()
                    && if o.team == v.team {
                        battle.known(*k, 1 - v.team)
                    } else {
                        o.seen > 0.0
                    }
            })
            .map(|(_, o)| o.body.flat())
            .collect();
        let speed = v.tank.stats.speed / 3.6;
        for m in &mut suspect.motes {
            if !found.is_empty() && m.pull.is_none() && dice.unit() < 0.02 {
                let to = found[dice.below(found.len())];
                if to.distance(m.at) < 300.0 {
                    (m.pull, m.pause) = (Some(to), 0.0);
                }
            }
            if m.pause > 0.0 {
                m.pause -= PACE;
                continue;
            }
            let way = &ways[m.lane];
            let (to, hold) = match m.pull {
                Some(to) => (to, 0.5),
                None => way.get(m.leg).copied().unwrap_or((m.at, 1.0)),
            };
            let step = speed * m.haste * PACE;
            let left = to - m.at;
            // Nobody drives in a single file.
            let slip = Vec2::new(dice.range(-1.0, 1.0), dice.range(-1.0, 1.0));
            m.at += left.clamp_length_max(step) + slip;
            if left.length() < step + 6.0 {
                if dice.unit() < hold * if stay > 20.0 { 1.6 } else { 1.0 } {
                    m.pause = stay * dice.range(0.4, 1.6);
                }
                if m.pull.take().is_none() {
                    m.leg = (m.leg + 1).min(way.len());
                }
            }
        }
        // Where friends look and see nobody, there is hardly anybody.
        let hides = 1.0 - v.tank.stats.concealment.still;
        let lookers: Vec<_> = battle
            .vehicles
            .iter()
            .filter(|o| o.alive() && o.team != v.team)
            .collect();
        let empty = |at: Vec2| {
            let top = above(&battle.ground, at, v.tank.shape.bounds.max.y * 0.8);
            lookers.iter().any(|o| {
                let need = o.body.pos.distance(top) / (o.view_range() * hides);
                need < 1.0 && battle.finds([o.eye()], [top], need, false)
            })
        };
        let (gone, left): (Vec<Mote>, Vec<Mote>) = std::mem::take(&mut suspect.motes)
            .into_iter()
            .partition(|m| empty(m.at) && dice.unit() < 0.7);
        suspect.motes = left;
        let kept = suspect.motes.len();
        for mut m in gone {
            if kept > 0 {
                m = suspect.motes[dice.below(kept)];
                m.at += Vec2::new(dice.range(-8.0, 8.0), dice.range(-8.0, 8.0));
            } else {
                // Wrong altogether: anywhere it could have driven to by now.
                let lane = dice.below(ways.len());
                let far = (battle.time * speed * 0.6 / 10.0) as usize;
                let leg = dice.below(ways[lane].len().min(far + 2));
                m = Mote {
                    at: ways[lane][leg].0,
                    lane,
                    leg,
                    pause: 0.0,
                    pull: None,
                    haste: m.haste,
                };
            }
            suspect.motes.push(m);
        }
    }

    /// The unseen enemies of a team, each with its guesses.
    fn unseen<'a>(
        &'a self,
        battle: &'a Battle,
        team: u8,
    ) -> impl Iterator<Item = (&'a Vehicle, &'a [Mote], f32)> {
        let all = battle.vehicles.iter().zip(&self.suspects).enumerate();
        all.filter(move |(i, (v, s))| {
            v.team != team && v.alive() && !battle.known(*i, team) && !s.motes.is_empty()
        })
        .map(move |(_, (v, s))| {
            let hp = if self.fair[team as usize] { s.hp } else { v.hp };
            (v, s.motes.as_slice(), hp)
        })
    }

    /// How many unseen enemies, and how much of their health, to expect around a place.
    pub(super) fn around(&self, battle: &Battle, team: u8, at: Vec2, reach: f32) -> (f32, f32) {
        self.unseen(battle, team)
            .fold((0.0, 0.0), |sum, (_, motes, hp)| {
                let share = motes.iter().filter(|m| m.at.distance(at) < reach).count() as f32
                    / motes.len() as f32;
                (sum.0 + share, sum.1 + share * hp)
            })
    }

    /// The spots between two distances from a place where enemies are likeliest,
    /// with how many to expect there. Near ones count for more.
    pub(super) fn spots(
        &self,
        battle: &Battle,
        team: u8,
        at: Vec2,
        [low, high]: [f32; 2],
        most: usize,
    ) -> Vec<(f32, Vec2)> {
        // By squares, then with the middle of what lies in each.
        let mut squares: std::collections::BTreeMap<(i32, i32), (f32, Vec2)> = Default::default();
        for (_, motes, _) in self.unseen(battle, team) {
            for m in motes
                .iter()
                .filter(|m| (low..high).contains(&m.at.distance(at)))
            {
                let square = (m.at / SPOT).round().as_ivec2();
                let sum = squares.entry((square.x, square.y)).or_default();
                let share = 1.0 / motes.len() as f32;
                (sum.0, sum.1) = (sum.0 + share, sum.1 + m.at * share);
            }
        }
        let mut out: Vec<_> = squares.into_values().map(|(n, sum)| (n, sum / n)).collect();
        out.sort_by(|a, b| {
            let worth = |s: &(f32, Vec2)| s.0 * (-s.1.distance(at) / 250.0).exp();
            worth(b).total_cmp(&worth(a))
        });
        out.truncate(most);
        out
    }

    /// How good the guesses are: the share of them within `reach` of the unseen tank.
    pub(super) fn right(&self, battle: &Battle, team: u8, reach: f32) -> Option<f32> {
        let shares: Vec<f32> = self
            .unseen(battle, team)
            .map(|(v, motes, _)| {
                motes
                    .iter()
                    .filter(|m| m.at.distance(v.body.flat()) < reach)
                    .count() as f32
                    / motes.len() as f32
            })
            .collect();
        (!shares.is_empty()).then(|| shares.iter().sum::<f32>() / shares.len() as f32)
    }
}
