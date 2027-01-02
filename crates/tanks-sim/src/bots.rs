//! The bots: where they go, whom they shoot, and at which plate. How they
//! think is described in `docs/design/bots.md`.

mod aim;
mod craft;
mod groups;
mod guess;
mod lanes;
mod moves;
mod nests;
mod posts;

use std::{collections::HashMap, sync::Arc};

use glam::{Vec2, Vec3};
use guess::Guess;
use tanks_core::{BotSkill, Class, ShellKind};

use crate::{
    battle::Battle,
    cover::{self, Stance},
    geom::Dice,
    ground::Ground,
    nav::{self, Avoid, Nav},
    vehicle::{Input, Vehicle},
};

pub use aim::{Mark, best_mark};
pub use guess::Hunch;
pub use posts::{Post, Threat, pierceable};

/// What a skill level changes.
#[derive(Clone, Copy, Debug)]
pub struct Skill {
    /// Seconds before it reacts to an enemy.
    pub reaction: f32,
    /// How far its aim is off, in metres at 100 m.
    pub error: f32,
    /// How many plates it looks at for a weak spot; 0 aims at the middle.
    pub marks: usize,
    /// How far the aim must have closed before it fires, 1 being fully.
    pub patience: f32,
    /// Whether it hides while loading.
    pub cover: bool,
    /// Whether it turns its hull to where its armour is best.
    pub angles: bool,
    /// Whether it picks its route by its tank and looks for places to fight from.
    pub tactics: bool,
}

impl Skill {
    fn of(skill: BotSkill) -> Self {
        match skill {
            BotSkill::Easy => Self {
                reaction: 1.8,
                error: 0.9,
                marks: 0,
                patience: 2.8,
                cover: false,
                angles: false,
                tactics: false,
            },
            BotSkill::Normal => Self {
                reaction: 0.9,
                error: 0.35,
                marks: 14,
                patience: 1.9,
                cover: true,
                angles: true,
                tactics: true,
            },
            BotSkill::Hard => Self {
                reaction: 0.4,
                error: 0.12,
                marks: 32,
                patience: 1.35,
                cover: true,
                angles: true,
                tactics: true,
            },
        }
    }
}

/// Where a bot is driving to, and why.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Goal {
    Wait,
    /// Along its route towards the enemy's base.
    Advance,
    /// Out of the enemies' sight while the gun loads.
    Cover(Vec2),
    /// To where it can see the target from the side.
    Flank(Vec2),
    /// To a place to fight or look out from.
    Post(Vec2),
    /// Back to its own base, which is being taken.
    Defend,
    Capture,
    /// Right into an enemy.
    Ram(usize),
    /// Straight at an enemy, to fight it from near.
    Push(usize),
    /// To where an unseen enemy is likely to be.
    Hunt(Vec2),
}

/// How many places are tried for an enemy nobody sees.
const EYES: usize = 5;

/// Where an enemy nobody sees shoots from, as far as one can tell.
struct Sniper {
    team: u8,
    by: u8,
    /// Along that line, the farthest first. Anybody near would have been seen.
    eyes: [Vec3; EYES],
    /// Seconds bots still mind it.
    left: f32,
}

struct Mind {
    /// Those who share its route from the start on belong together.
    group: Option<usize>,
    /// The others of its group still alive.
    mates: Vec<groups::Mate>,
    /// Whether it was sent alone, and so does not look for company.
    loner: bool,
    /// Its share of full throttle on the march, so that the group stays together.
    pace: f32,
    /// Whether its group is too far ahead for it to support.
    left: bool,
    /// Whether it is as near behind its group as it should be.
    trails: bool,
    /// Seconds it has waited for its group.
    waited: f32,
    route: Vec<Vec2>,
    /// The next point of the route.
    leg: usize,
    goal: Goal,
    path: Vec<Vec2>,
    next: usize,
    /// Where the path leads.
    towards: Vec2,
    target: Option<usize>,
    /// Seconds it has had this target.
    watched: f32,
    mark: Option<Mark>,
    /// Its misjudgement, in metres at 100 m, drawn anew for every shot.
    error: Vec2,
    last_seen: Option<Vec3>,
    think: f32,
    /// Seconds it has wanted to move and did not.
    stuck: f32,
    backing: f32,
    swerve: f32,
    /// Seconds before the next search for a way.
    replan: f32,
    hold: f32,
    /// Seconds it has faced its target without hurting anyone.
    idle: f32,
    /// The damage it had done when last looked.
    done: f32,
    /// Seconds it keeps going round its target.
    round: f32,
    /// Whether the hull is turning to bring a gun of little traverse to bear.
    turning: bool,
    /// The best ways to stand to an enemy, and the one it took.
    stances: [Stance; 2],
    stance: Option<Stance>,
    tactics: bool,
    /// How it uses the guesses about unseen enemies, if it does.
    hunch: Option<Hunch>,
    /// Whether it plays its class and its tank's figures (`craft.rs`).
    craft: bool,
    /// Seconds it stands to shoot, or below 0, since.
    halt: f32,
    /// Seconds it has had its target in its sights without a break.
    met: f32,
    /// The point of its route it makes for, and until when.
    bound_for: (usize, f32),
    /// Seconds it keeps hunting, or before it thinks of it again.
    hunt: f32,
    /// Whether it feels strong enough to go at the enemy.
    bold: bool,
    /// Seconds it does not go at the enemy, having found no way there.
    barred: f32,
    /// Seconds it has gone at enemies without a shot at one.
    chase: f32,
    /// How long it lets go of the next one that leads nowhere.
    sulk: f32,
    /// Seconds it has fought from cover, less for every hit: at some point it
    /// has had enough.
    itch: f32,
    /// Where it fights its target from.
    post: Option<Post>,
    /// Where it looks out from on its way, and where it last thought of that.
    lookout: Option<Vec2>,
    bound: Vec2,
    /// Seconds before it looks for another place.
    scout: f32,
    /// Seconds it still gives itself to get to one.
    trek: f32,
    /// Seconds it has had a target and no shot at it.
    blind: f32,
    /// The place among bushes it goes to first.
    nest: Option<nests::Nest>,
    /// Seconds before it may again wait for friends.
    wary: f32,
    /// Seconds it keeps out of the line of an enemy nobody sees, who just struck it.
    sniped: f32,
    /// Where such enemies are thought to be, by all on its team.
    snipers: Vec<[Vec3; EYES]>,
    dice: Dice,
}

pub struct Bots {
    pub nav: Arc<Nav>,
    skill: Skill,
    minds: Vec<Mind>,
    guess: Guess,
    snipers: Vec<Sniper>,
    /// Seconds before the groups are looked at again.
    gather: f32,
    /// How open the land is, for those who mind it.
    open: Option<craft::Open>,
}

/// Tanks alike on one side stand alike.
fn key(v: &Vehicle) -> (u8, String) {
    (v.team, v.tank.shape.id.clone())
}

/// How every bot's tank best stands to the usual gun of the other side.
fn stances(vehicles: &[Vehicle]) -> HashMap<(u8, String), [Stance; 2]> {
    let usual = [0, 1].map(|team| {
        let guns = vehicles
            .iter()
            .filter(|v| v.team != team && !v.tank.shape.guns.is_empty());
        let mut guns: Vec<(f32, f32)> = guns
            .filter(|v| {
                let kind = v.tank.stats.guns[0].shells[0].kind;
                !matches!(kind, ShellKind::He | ShellKind::Flame)
            })
            .map(|v| {
                (
                    v.tank.stats.guns[0].shells[0].pen[0],
                    v.tank.shape.guns[0].caliber,
                )
            })
            .collect();
        guns.sort_by(|a, b| a.0.total_cmp(&b.0));
        guns.get(guns.len() / 2).copied()
    });
    let kinds: HashMap<_, _> = vehicles
        .iter()
        .filter(|v| v.bot)
        .map(|v| (key(v), v))
        .collect();
    // A few milliseconds each, so side by side.
    std::thread::scope(|scope| {
        let work = kinds.into_iter().filter_map(|(key, v)| {
            let gun = usual[key.0 as usize]?;
            Some((
                key,
                scope.spawn(move || cover::stances(&v.tank, &v.armor, gun)),
            ))
        });
        let work: Vec<_> = work.collect();
        work.into_iter()
            .filter_map(|(key, w)| Some((key, w.join().ok()?)))
            .collect()
    })
}

impl Bots {
    pub fn new(
        ground: &Ground,
        vehicles: &[Vehicle],
        skill: BotSkill,
        seed: u64,
        plain: Option<u8>,
        hunches: [Option<Hunch>; 2],
        crafts: [bool; 2],
    ) -> Self {
        let nav = Arc::new(Nav::new(ground));
        let skill = Skill::of(skill);
        let stances = if skill.angles {
            stances(vehicles)
        } else {
            HashMap::new()
        };
        let mut dice = Dice::new(seed ^ 0xB075);
        let mut turn = [dice.below(8), dice.below(8)];
        let lanes = if skill.tactics {
            {
                let crowd =
                    hunches.map(|h| h.map_or((lanes::CROWD, false), |h| (h.crowd, h.scouts)));
                lanes::assign(ground, vehicles, crowd, &mut dice)
            }
        } else {
            Vec::new()
        };
        // Small groups over all routes, if the team goes that way.
        let mut group = vec![None; vehicles.len()];
        for team in 0..2u8 {
            if plain != Some(team) && hunches[team as usize].is_some_and(|h| h.groups) {
                for (i, lane) in lanes::groups(ground, vehicles, team, &mut dice) {
                    group[i] = Some(lane);
                }
            }
        }
        let mut minds = Vec::new();
        for (i, v) in vehicles.iter().enumerate() {
            // Both teams spread over all lanes, one after another.
            let routes = &ground.map.routes;
            let mut route = Vec::new();
            let tactics = skill.tactics && plain != Some(v.team);
            if let Some(lane) = group[i] {
                route = routes[lane].points.clone();
            } else if tactics && !routes.is_empty() {
                route = routes[lanes[i]].points.clone();
            } else if !routes.is_empty() {
                route = routes[turn[v.team as usize] % routes.len()].points.clone();
                turn[v.team as usize] += 1;
            }
            if v.team == 1 {
                route.reverse();
            }
            route.push(ground.map.teams[1 - v.team as usize].base.pos);
            let stay = match v.tank.stats.class {
                Class::Light => 0.0,
                Class::Medium | Class::Heavy => 2.0,
                Class::Td => 5.0,
                Class::Spg => 9.0,
            };
            let alike = |k: &usize| vehicles[*k].team == v.team && group[*k] == group[i];
            minds.push(Mind {
                group: group[i],
                mates: Vec::new(),
                loner: (0..vehicles.len()).filter(alike).count() == 1,
                pace: 1.0,
                left: false,
                trails: false,
                waited: 0.0,
                route,
                leg: 0,
                goal: Goal::Wait,
                path: Vec::new(),
                next: 0,
                towards: Vec2::INFINITY,
                target: None,
                watched: 0.0,
                mark: None,
                error: Vec2::ZERO,
                last_seen: None,
                think: i as f32 * 0.021,
                stuck: 0.0,
                backing: 0.0,
                swerve: 0.0,
                replan: 0.0,
                hold: stay * dice.range(0.5, 1.5),
                idle: 0.0,
                done: 0.0,
                round: 0.0,
                turning: false,
                stances: stances.get(&key(v)).copied().unwrap_or_default(),
                stance: None,
                tactics,
                hunch: hunches[v.team as usize].filter(|_| tactics),
                craft: crafts[v.team as usize] && tactics,
                halt: 0.0,
                met: 0.0,
                bound_for: (0, 0.0),
                hunt: 0.0,
                bold: false,
                barred: 0.0,
                chase: 0.0,
                sulk: 15.0,
                itch: 0.0,
                post: None,
                lookout: None,
                bound: v.body.flat(),
                scout: 0.0,
                trek: 0.0,
                blind: 0.0,
                nest: None,
                wary: 0.0,
                sniped: 0.0,
                snipers: Vec::new(),
                dice: Dice::new(seed.wrapping_add(i as u64 * 7919 + 1)),
            });
        }
        for team in 0..2u8 {
            if let Some(h) = hunches[team as usize] {
                nests::assign(&mut minds, ground, vehicles, team, h.nests);
            }
        }
        let mut guess = Guess::new(ground, vehicles, seed);
        guess.fair = crafts;
        Self {
            nav,
            skill,
            minds,
            guess,
            snipers: Vec::new(),
            gather: 0.0,
            open: crafts.contains(&true).then(|| craft::Open::new(ground)),
        }
    }

    pub(crate) fn state(&self, i: usize) -> String {
        let m = &self.minds[i];
        format!(
            "group {:?}, pace {:.1}, {:?}, leg {} of {}, {} corners, target {:?} worth {:.2}, stuck {:.1}, hold {:.0}",
            m.group,
            m.pace,
            m.goal,
            m.leg,
            m.route.len(),
            m.path.len(),
            m.target,
            m.mark.map_or(-1.0, |k| k.worth),
            m.stuck,
            m.hold
        )
    }

    pub(crate) fn guessed(&self, battle: &Battle, team: u8, reach: f32) -> Option<f32> {
        self.guess.right(battle, team, reach)
    }

    /// Whoever is struck by an enemy that nobody sees learns only the direction, and tells its team.
    fn find_snipers(&mut self, battle: &Battle, dt: f32) {
        for s in &mut self.snipers {
            s.left -= dt;
        }
        self.snipers
            .retain(|s| s.left > 0.0 && !battle.known(s.by as usize, s.team));
        for (i, v) in battle.vehicles.iter().enumerate() {
            let Some((by, way, _)) = v.shot.filter(|s| v.alive() && battle.time - s.2 < dt * 1.5)
            else {
                continue;
            };
            if battle.known(by as usize, v.team) {
                continue;
            }
            // As far along that way as one can see.
            let steps = (4..44).map(|k| {
                nav::above(
                    &battle.ground,
                    v.body.flat() + Vec2::new(way.x, way.z).normalize_or_zero() * k as f32 * 10.0,
                    2.2,
                )
            });
            let open: Vec<Vec3> = steps.filter(|p| battle.ground.clear(v.eye(), *p)).collect();
            let Some(eye) = open.last().copied() else {
                continue;
            };
            let eyes =
                std::array::from_fn(|k| open[(open.len() - 1) * (2 * EYES - k) / (2 * EYES)]);
            self.snipers.retain(|s| (s.team, s.by) != (v.team, by));
            self.snipers.push(Sniper {
                team: v.team,
                by,
                eyes,
                left: 30.0,
            });
            let mind = &mut self.minds[i];
            (mind.sniped, mind.hold, mind.think) = (mind.dice.range(6.0, 10.0), 0.0, 0.0);
            // If it was in cover already, that was none.
            mind.goal = Goal::Wait;
            (mind.post, mind.lookout, mind.last_seen) = (None, None, Some(eye));
        }
    }

    pub(crate) fn step(&mut self, battle: &mut Battle, dt: f32) {
        // Wrecks and standing friends are in the way.
        let blocks: Vec<(usize, Avoid)> = battle
            .vehicles
            .iter()
            .enumerate()
            .filter(|(_, v)| !v.alive() || v.body.speed.abs() < 0.3)
            .map(|(i, v)| (i, (v.body.flat(), v.tank.shape.tracks.length * 0.5 + 2.0)))
            .collect();
        if self.minds.iter().any(|m| m.hunch.is_some()) {
            self.guess.step(battle, dt);
        }
        self.find_snipers(battle, dt);
        self.gather -= dt;
        if self.gather <= 0.0 {
            self.gather = groups::PACE;
            self.gather(battle);
        }
        // One search for a way per step keeps every step short.
        let mut searches = 1;
        let mut looks = 1;
        for i in 0..self.minds.len() {
            let v = &battle.vehicles[i];
            if !v.bot || !v.alive() {
                continue;
            }
            let mind = &mut self.minds[i];
            mind.think -= dt;
            mind.replan -= dt;
            mind.hold -= dt;
            mind.watched += dt;
            mind.round -= dt;
            mind.scout -= dt;
            mind.trek -= dt;
            mind.wary -= dt;
            mind.sniped -= dt;
            mind.barred -= dt;
            mind.hunt -= dt;
            mind.halt -= dt;
            mind.met = if mind.mark.is_some() {
                mind.met + dt
            } else if mind.blind > 1.0 || mind.target.is_none() {
                0.0
            } else {
                mind.met
            };
            mind.blind = if mind.mark.is_some() || mind.target.is_none() {
                0.0
            } else {
                mind.blind + dt
            };
            if v.damage_done > mind.done {
                mind.itch = (mind.itch - 12.0).max(0.0);
            }
            if v.damage_done > mind.done || mind.target.is_none() {
                (mind.idle, mind.done) = (0.0, v.damage_done);
            } else if !matches!(mind.goal, Goal::Cover(_) | Goal::Post(_)) {
                mind.idle += dt;
            }
            if mind.target.is_none() {
                mind.itch = (mind.itch - dt).max(0.0);
            } else if !mind.bold {
                mind.itch += dt;
            }
            if mind.mark.is_some() {
                (mind.chase, mind.sulk) = (0.0, 15.0);
            } else if matches!(mind.goal, Goal::Push(_)) {
                mind.chase += dt;
            }
            // Two could go round a house after each other for ever.
            if mind.chase > 20.0 {
                (mind.chase, mind.barred) = (0.0, mind.sulk * mind.dice.range(0.7, 1.3));
                mind.sulk = (mind.sulk * 2.0).min(240.0);
            }
            if mind.think <= 0.0 {
                mind.think = mind.dice.range(0.35, 0.55);
                mind.snipers.clear();
                mind.snipers.extend(
                    self.snipers
                        .iter()
                        .filter(|s| s.team == v.team)
                        .map(|s| s.eyes),
                );
                aim::choose(mind, battle, i, self.skill);
                if mind.craft {
                    moves::halt(mind, battle, i);
                }
                moves::decide(
                    mind,
                    battle,
                    i,
                    self.skill,
                    &self.nav,
                    &self.guess,
                    &mut looks,
                );
            }
            let mut input = Input {
                aim: v.input.aim,
                ..Input::default()
            };
            // Not both kinds of search in one step.
            searches = searches.min(looks);
            moves::drive(
                mind,
                battle,
                i,
                &self.nav,
                self.open.as_ref(),
                &blocks,
                &mut searches,
                &mut input,
                dt,
            );
            aim::shoot(mind, battle, i, self.skill, &mut input);
            let me = &battle.vehicles[i];
            if me.tank.shape.tracks.wheeled() && me.body.speed < 0.0 {
                // All of the above means the way the hull shall turn, not the wheels.
                input.turn = -input.turn;
            }
            battle.vehicles[i].input = input;
        }
    }
}
