//! Where a bot drives and how it keeps to its way.

use std::cell::Cell;

use glam::{Vec2, Vec3};
use tanks_core::{Class, GunKind};

use super::{EYES, Goal, Mind, Skill, craft, groups, guess::Guess, nests, posts};
use crate::{
    battle::{BESIDE, Battle, ram_damage},
    cover::Stance,
    geom::{facing, wrap, yaw_of},
    nav::{Avoid, DEEP, Nav, above},
    vehicle::{Input, Vehicle},
};

/// Seconds of getting nowhere with a target before it tries another side.
const BORED: f32 = 10.0;
/// Points of the enemy's capture at which bots go back.
const ALARM: f32 = 12.0;
/// How near a target must be for a tank to stop for it whose gun hardly turns.
const SHOOTS_FROM: f32 = 330.0;
/// Metres from which a bold tank goes after an enemy that only friends see.
const HUNT: f32 = 200.0;
/// Seconds before its gun is ready at which such a tank turns to its target.
const LAYING: f32 = 2.5;

/// Metres from which an enemy nobody sees is thought to see a tank.
const SNIPER: f32 = 450.0;

/// Metres of way that a wall is better to hide behind than leaves.
const LEAVES: f32 = 9.0;

pub(super) fn half_width(v: &Vehicle) -> f32 {
    (v.tank.shape.tracks.gauge + v.tank.shape.tracks.width) / 2.0
}

pub(super) fn decide(
    mind: &mut Mind,
    battle: &Battle,
    i: usize,
    skill: Skill,
    nav: &Nav,
    guess: &Guess,
    looks: &mut i32,
) {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    let team = me.team as usize;
    let teams = &battle.ground.map.teams;
    let own = teams[team].base;
    let class = me.tank.stats.class;

    // Without ammunition, all it can do is take the base.
    if me.guns[0].ammo == 0 {
        let enemy = teams[1 - team].base;
        let there = here.distance(enemy.pos) < enemy.radius * 0.7;
        mind.goal = if there { Goal::Capture } else { Goal::Advance };
        return;
    }
    // A gun that hardly turns needs the hull to stand and point: such a tank
    // stops to shoot and moves while it loads.
    let limited = me.arc(0).is_some();
    let shot = mind.mark.zip(mind.target).is_some_and(|(mark, j)| {
        let distance = here.distance(battle.vehicles[j].body.flat());
        mark.worth > 0.2 && distance < SHOOTS_FROM
    });
    if limited && shot && me.guns[0].reload < LAYING && me.tank.shape.guns[0].kind != GunKind::Flame
    {
        mind.goal = Goal::Wait;
        mind.hold = 1.0;
        return;
    }
    // A wreck or the lie of the land may keep it from ever hitting.
    if let Goal::Flank(spot) = mind.goal
        && mind.round > 0.0
        && here.distance(spot) > 5.0
    {
        return;
    }
    let bored = BORED
        + if limited || mind.tactics {
            me.tank.stats.guns[0].reload
        } else {
            0.0
        };
    if mind.idle > bored
        && let Some(j) = mind.target
        && let Some(spot) = flank(mind, battle, i, j, nav)
    {
        mind.idle = 0.0;
        mind.round = 14.0;
        mind.goal = Goal::Flank(spot);
        return;
    }

    // The three nearest go back when the base is being taken.
    let alarm = if mind.craft { 3.0 } else { ALARM };
    if battle.capture[1 - team] > alarm {
        let mine = here.distance(own.pos);
        let nearer = battle
            .vehicles
            .iter()
            .filter(|v| v.alive() && v.team == me.team && v.body.flat().distance(own.pos) < mine);
        if nearer.count() < 3 {
            mind.goal = Goal::Defend;
            return;
        }
    }

    if mind.tactics
        && let Some(j) = mind.target
        && rams(battle, me, &battle.vehicles[j], nav)
    {
        mind.goal = Goal::Ram(j);
        return;
    }

    // Out of the line of an enemy it cannot shoot at.
    if mind.tactics && mind.sniped > 0.0 && mind.mark.is_none() {
        if matches!(mind.goal, Goal::Cover(_)) {
            return;
        }
        if let Some(spot) = cover(mind, battle, i, nav) {
            mind.goal = Goal::Cover(spot);
            // On from there without the points of its route that the enemy covers.
            while mind.leg + 1 < mind.route.len()
                && mind.snipers.iter().any(|s| {
                    battle
                        .ground
                        .clear(s[0], above(&battle.ground, mind.route[mind.leg], 2.0))
                })
            {
                mind.leg += 1;
            }
            return;
        }
    }

    if mind.craft && craft::distant(class) && me.seen > 0.0 {
        // Away from who came near, while the gun loads anyway.
        let near = battle
            .vehicles
            .iter()
            .enumerate()
            .filter(|(k, v)| v.team != me.team && v.alive() && battle.known(*k, me.team));
        let near = near
            .map(|(_, v)| v.body.flat())
            .min_by(|a, b| a.distance(here).total_cmp(&b.distance(here)));
        if let Some(foe) = near.filter(|n| n.distance(here) < 130.0)
            && me.guns[0].reload > 2.5
        {
            if matches!(mind.goal, Goal::Cover(_)) {
                return;
            }
            if let Some(spot) = retreat(mind, battle, i, nav, foe) {
                (mind.goal, mind.post, mind.lookout) = (Goal::Cover(spot), None, None);
                return;
            }
        }
    }
    if let Some(goal) = nests::keep(mind, battle, i, guess) {
        (mind.goal, mind.lookout) = (goal, None);
        return;
    }
    if mind.nest.is_none() && mind.tactics && me.tank.shape.guns[0].kind != GunKind::Flame {
        mind.bold = mind.barred <= 0.0 && bold(mind, battle, i, guess);
        if mind.bold
            && let Some(goal) = push(mind, battle, i)
        {
            (mind.goal, mind.post, mind.lookout, mind.hold) = (goal, None, None, 0.0);
            return;
        }
    }

    let sight = mind.mark.filter(|_| mind.target.is_some());
    // It has a shot and the enemy none: nothing to go nearer for.
    if mind.craft
        && craft::distant(class)
        && me.seen <= 0.0
        && sight.is_some_and(|m| m.worth > 0.2)
        && !matches!(mind.goal, Goal::Cover(_))
    {
        (mind.goal, mind.hold, mind.lookout) = (Goal::Wait, 2.0, None);
        return;
    }
    // What it cannot pierce from here it goes round, as before.
    let hopeless = sight.is_some_and(|m| m.worth < 0.12);
    let tactics = mind.tactics && me.tank.shape.guns[0].kind != GunKind::Flame;
    if tactics
        && !hopeless
        && let Some(j) = mind.target
        && let Some(goal) = posts::fight(mind, battle, i, j, skill, nav, looks)
    {
        (mind.goal, mind.lookout) = (goal, None);
        return;
    }
    if let Some((j, mark)) = mind.target.zip(sight) {
        let them = &battle.vehicles[j];
        let distance = here.distance(them.body.flat());
        let loading = me.guns[0].reload;
        if let Goal::Cover(_) = mind.goal {
            // Out again just before the gun is ready.
            if loading > 1.5 {
                return;
            }
        } else if skill.cover
            && (me.seen > 0.0 || !mind.tactics)
            && loading > 3.5
            && class != Class::Light
        {
            if let Some(spot) = cover(mind, battle, i, nav) {
                mind.goal = Goal::Cover(spot);
                return;
            }
        }
        // Flame does not reach far: go right up to them.
        if me.tank.shape.guns[0].kind == GunKind::Flame {
            let back = (here - them.body.flat()).normalize_or_zero();
            let spot = them.body.flat() + back * 25.0;
            mind.goal = match distance {
                d if d < 45.0 => Goal::Wait,
                d if d < 300.0 && nav.room(spot) > 2.0 => Goal::Flank(spot),
                _ => Goal::Advance,
            };
            return;
        }
        if mark.worth < 0.12 && distance < 260.0 {
            if !matches!(mind.goal, Goal::Flank(_)) || mind.path.is_empty() {
                mind.goal = flank(mind, battle, i, j, nav).map_or(Goal::Advance, Goal::Flank);
            }
            return;
        }
        // Close in if the gun scatters too much from here.
        let likes = match class {
            Class::Light => 140.0,
            Class::Medium => 170.0,
            Class::Heavy => 130.0,
            Class::Td => 260.0,
            Class::Spg => 350.0,
        };
        // Far guns hit from as far as they see.
        let stays = mind.craft && craft::distant(class) && mark.worth > 0.2;
        mind.goal = if distance > likes && !stays {
            Goal::Advance
        } else {
            Goal::Wait
        };
        if mind.goal == Goal::Wait {
            mind.hold = mind.dice.range(2.0, 5.0);
        }
        return;
    }
    if mind.craft
        && (mind.target.is_none() && mind.post.is_none() && mind.hold <= 0.0
            || mind.mark.is_none() && mind.blind > 7.0)
        && craft::late(battle)
    {
        (mind.hold, mind.lookout, mind.post) = (0.0, None, None);
        mind.goal = finish(mind, battle, i, nav, guess);
        return;
    }
    // With hardly an enemy to expect around there is nothing to wait for.
    let calm = mind.target.is_none()
        && mind.hunch.is_some_and(|h| {
            let wide = match class {
                Class::Light => 0.8,
                Class::Medium => 1.0,
                Class::Heavy => 0.9,
                Class::Td => 1.15,
                Class::Spg => 1.3,
            };
            let known = posts::strength(battle, i).1 > 0.0;
            !known && guess.any() && guess.around(battle, me.team, here, h.reach * wide).0 < h.calm
        });
    // Nor does it stay behind while its group goes on.
    let left = mind.left && mind.target.is_none();
    if calm || left {
        (mind.hold, mind.lookout, mind.post) = (0.0, None, None);
    }
    if mind.hold > 0.0 {
        if !matches!(mind.goal, Goal::Cover(_)) {
            mind.goal = Goal::Wait;
        }
        return;
    }
    // Guns that fight from afar stay back until the battle has moved on.
    let progress = mind.leg as f32 / mind.route.len().max(1) as f32;
    let back = match class {
        Class::Td => progress > 0.4 && battle.time < 90.0,
        Class::Spg => progress > 0.2 && battle.time < 180.0,
        _ => false,
    };
    let back = back && !left && (!calm || mind.hunch.is_some_and(|h| h.heed));
    if tactics && mind.target.is_none() && !calm && !left {
        if let Some(goal) = posts::watch(mind, battle, i, back, skill, nav, guess, looks) {
            mind.goal = goal;
            return;
        }
        if mind.wary <= 0.0 && posts::outnumbered(mind, battle, i, guess) {
            (mind.wary, mind.hold, mind.goal) = (40.0, 4.0, Goal::Wait);
            return;
        }
    }
    let enemy = teams[1 - team].base;
    if tactics && !back && mind.target.is_none() && here.distance(enemy.pos) > enemy.radius {
        if let Some(goal) = hunt(mind, battle, i, nav, guess) {
            mind.goal = goal;
            return;
        }
        // The gun already points to where somebody may come from.
        if mind.hunch.is_some_and(|h| h.point) {
            let spot = guess.spots(battle, me.team, here, [20.0, 350.0], 1);
            mind.last_seen = spot.first().map(|s| above(&battle.ground, s.1, 1.5));
        }
    }
    mind.goal = if back || mind.trails && mind.target.is_none() && battle.time < 240.0 {
        Goal::Wait
    } else if here.distance(enemy.pos) < enemy.radius * 0.7 {
        Goal::Capture
    } else {
        Goal::Advance
    };
}

/// With few left: one takes the base, the others go where the last enemies were seen or are likely.
fn finish(mind: &mut Mind, battle: &Battle, i: usize, nav: &Nav, guess: &Guess) -> Goal {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    let base = battle.ground.map.teams[1 - me.team as usize].base.pos;
    let left = |t: u8| {
        battle
            .vehicles
            .iter()
            .filter(|v| v.alive() && v.team == t)
            .count()
    };
    let way = |v: &Vehicle| v.body.flat().distance(base);
    let first = battle
        .vehicles
        .iter()
        .filter(|v| v.alive() && v.team == me.team)
        .all(|v| way(v) >= way(me));
    // Behind in numbers, nobody can be spared for it unless he is there already.
    if first && (left(me.team) > 1 && left(me.team) >= left(1 - me.team) || way(me) < 60.0) {
        return Goal::Capture;
    }
    // To one that friends see now.
    let seen = battle
        .vehicles
        .iter()
        .enumerate()
        .filter(|(k, v)| v.team != me.team && v.alive() && battle.known(*k, me.team));
    let near = seen
        .map(|(k, v)| (v.body.flat().distance(here), k))
        .min_by(|a, b| a.0.total_cmp(&b.0));
    if let Some((_, k)) = near {
        return Goal::Push(k);
    }
    if let Goal::Hunt(at) = mind.goal
        && mind.hunt > 0.0
        && here.distance(at) > 15.0
    {
        return mind.goal;
    }
    let spots = guess.spots(battle, me.team, here, [20.0, 1500.0], 6);
    let fits = |at: &Vec2| nav.room(*at) > half_width(me) + 0.4 && nav.joined(here, *at);
    let spot = spots.into_iter().map(|s| s.1).find(fits);
    match spot {
        Some(at) => {
            mind.hunt = 15.0 + here.distance(at) / (me.tank.stats.speed / 3.6) * 1.5;
            Goal::Hunt(at)
        }
        None => Goal::Capture,
    }
}

/// Off its route to where an unseen enemy is likely, if it and its friends can take it on.
fn hunt(mind: &mut Mind, battle: &Battle, i: usize, nav: &Nav, guess: &Guess) -> Option<Goal> {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    let least = mind.hunch?.hunt;
    if let Goal::Hunt(at) = mind.goal {
        if mind.hunt > 0.0 && here.distance(at) > 15.0 {
            return Some(mind.goal);
        }
        // Back to the route where it is nearest, and on from there.
        let near = mind
            .route
            .iter()
            .enumerate()
            .map(|(n, p)| (p.distance(here), n));
        mind.leg = near
            .min_by(|a, b| a.0.total_cmp(&b.0))
            .map_or(mind.leg, |n| n.1);
        mind.hunt = 12.0;
        return None;
    }
    if mind.hunt > 0.0 || least > 2.0 || matches!(me.tank.stats.class, Class::Td | Class::Spg) {
        return None;
    }
    mind.hunt = 3.0;
    let (count, at) = *guess
        .spots(battle, me.team, here, [30.0, 280.0], 1)
        .first()?;
    // Its own flank only: the others have theirs.
    if mind.group.is_some() && groups::off(&mind.route, at) > groups::FLANK {
        return None;
    }
    if count < least || nav.room(at) < half_width(me) + 0.4 || !nav.joined(here, at) {
        return None;
    }
    let friends: f32 = battle
        .vehicles
        .iter()
        .filter(|v| {
            v.alive()
                && v.team == me.team
                && v.body.flat().distance(here).min(v.body.flat().distance(at)) < 130.0
        })
        .map(|v| v.hp)
        .sum();
    if guess.around(battle, me.team, at, 90.0).1 > friends {
        return None;
    }
    mind.hunt = 25.0;
    Some(Goal::Hunt(at))
}

/// Whether the friends around are strong enough for the enemies around to go at
/// them. Once it is, it takes more to scare it off.
fn bold(mind: &Mind, battle: &Battle, i: usize, guess: &Guess) -> bool {
    let me = &battle.vehicles[i];
    let need = match me.tank.stats.class {
        Class::Light => 1.4,
        Class::Medium => 1.2,
        Class::Heavy => 1.1,
        Class::Td => 1.8,
        Class::Spg => 3.5,
    };
    // An even fight it begins from cover, but not for ever.
    let need = need * (1.0 - (mind.itch - 12.0) / 20.0).clamp(0.45, 1.0);
    // Who shoots without being seen has the better of it.
    let need = if mind.mark.is_some() && me.seen <= 0.0 {
        need * 2.0
    } else {
        need
    };
    // One more hit and it is gone.
    if let Some(j) = mind.target
        && battle.vehicles[j].hp <= me.shell(0).damage as f32 * battle.rules.damage_scale
        && me.tank.stats.class != Class::Spg
    {
        return true;
    }
    if me.hp < me.tank.stats.hp as f32 * 0.2 {
        return false;
    }
    let left = |team: u8| {
        battle
            .vehicles
            .iter()
            .filter(|v| v.alive() && v.team == team)
            .count() as f32
    };
    let ahead = left(me.team) / left(1 - me.team).max(1.0);
    let (mut friends, enemies) = posts::strength(battle, i);
    // The rest of its group comes along.
    for m in &mind.mates {
        let mate = &battle.vehicles[m.id];
        let far = mate.body.pos.distance(me.body.pos);
        if (posts::BY..groups::NEAR).contains(&far) {
            friends += mate.hp;
        }
    }
    // With none in sight there is nothing to be bold about.
    if enemies <= 0.0 {
        return false;
    }
    let enemies = enemies + posts::feared(mind, battle, i, guess);
    friends * ahead.sqrt() > enemies * need * if mind.bold { 0.7 } else { 1.0 }
}

/// Going at the enemy: it stops to shoot and comes nearer while it loads.
fn push(mind: &Mind, battle: &Battle, i: usize) -> Option<Goal> {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    let class = me.tank.stats.class;
    let Some(j) = mind.target else {
        // To where friends have found one.
        let all = battle.vehicles.iter().enumerate();
        let known =
            all.filter(|(k, v)| v.team != me.team && v.alive() && battle.known(*k, me.team));
        let far = known
            .map(|(k, v)| (v.body.flat().distance(here), k))
            .filter(|f| f.0 < HUNT)
            // What comes at another group is that group's.
            .filter(|(_, k)| {
                mind.group.is_none()
                    || mind.mates.iter().any(|m| m.target == Some(*k))
                    || groups::off(&mind.route, battle.vehicles[*k].body.flat()) < groups::FLANK
            });
        let near = far.min_by(|a, b| a.0.total_cmp(&b.0));
        return near
            .filter(|_| class != Class::Spg)
            .map(|(_, k)| Goal::Push(k));
    };
    let distance = here.distance(battle.vehicles[j].body.flat());
    // What it cannot pierce from here it goes round.
    if mind.mark.is_some_and(|m| m.worth < 0.12) && distance < 260.0 {
        return None;
    }
    let (near, likes) = match class {
        Class::Light => (70.0, 140.0),
        Class::Medium => (60.0, 170.0),
        Class::Heavy => (40.0, 130.0),
        Class::Td => (120.0, 260.0),
        Class::Spg => (200.0, 350.0),
    };
    // A quick gun is always ready: it opens up from where it hits.
    let quick = me.tank.stats.guns[0].reload < 1.5;
    let ready = mind.mark.is_some() && me.guns[0].reload < 0.6 && (!quick || distance < likes);
    Some(if ready || mind.mark.is_some() && distance < near {
        Goal::Wait
    } else {
        Goal::Push(j)
    })
}

/// Stands to shoot if that is worth it, but not for long, and not on its way out of a line of fire.
pub(super) fn halt(mind: &mut Mind, battle: &Battle, i: usize) {
    let me = &battle.vehicles[i];
    let moves = !matches!(mind.goal, Goal::Wait | Goal::Cover(_) | Goal::Ram(_));
    let Some((mark, j)) = mind.mark.zip(mind.target).filter(|_| moves) else {
        mind.halt = mind.halt.min(0.0);
        return;
    };
    let them = &battle.vehicles[j];
    let from: Vec3 = me.places.guns[0].translation.into();
    let at = them.places.of(mark.node).transform_point3(mark.at);
    // The time it takes to bring the gun there.
    let off = me
        .bore(0)
        .angle_between((at - from).normalize_or(Vec3::X))
        .to_degrees();
    let turn = if me.arc(0).is_some() {
        me.tank.stats.hull_turn * 0.8
    } else {
        me.tank.stats.turret_turn
    };
    let lay = off / turn.max(1.0);
    if me.guns[0].reload > 0.3 + if me.arc(0).is_some() { lay } else { 0.0 } {
        mind.halt = mind.halt.min(0.0);
        return;
    }
    // Not again at once, and not for a turret that has far to turn.
    if mind.halt < -1.5
        && (me.arc(0).is_some() || lay < 1.2)
        && craft::halts(me, them, &mark, from, at)
    {
        mind.halt = 1.5 + lay + me.tank.stats.guns[0].aim_time;
    }
}

/// Whether running into an enemy pays: it is near, the way is free, and it
/// dies of it or suffers far more.
fn rams(battle: &Battle, me: &Vehicle, them: &Vehicle, nav: &Nav) -> bool {
    let to = them.body.flat() - me.body.flat();
    let distance = to.length();
    let health = me.health();
    if !(9.0..40.0).contains(&distance)
        || !health.tracks
        || health.engine < 1.0
        || battle.rules.ram_scale == 0.0
    {
        return false;
    }
    // Turning first would take too long.
    if wrap(yaw_of(to) - me.body.yaw).abs() > 0.6
        || !nav.straight(me.body.flat(), them.body.flat(), half_width(me))
    {
        return false;
    }
    let way = to / distance;
    let speed = me.body.speed.max(0.0);
    let gain = (speed * speed + 2.0 * 1.2 * (distance - 6.0).max(0.0)).sqrt();
    let speed = gain.min(me.tank.stats.speed / 3.6 * 0.9);
    let closing = speed - Vec2::new(them.body.velocity().x, them.body.velocity().z).dot(way);
    let scale = battle.rules.ram_scale * battle.rules.damage_scale;
    let deals = ram_damage(them, me, way, closing) * scale;
    let takes = ram_damage(me, them, -way, closing) * scale;
    let kills = deals * 0.9 > them.hp && takes < me.hp * 0.8;
    kills || deals > takes * 2.0 && deals > them.tank.stats.hp * 0.12 && takes < me.hp * 0.25
}

/// The nearest place around that no known enemy sees. With tactics, foliage
/// will do if nothing solid is much nearer.
pub(super) fn cover(mind: &mut Mind, battle: &Battle, i: usize, nav: &Nav) -> Option<Vec2> {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    let height = me.tank.shape.bounds.max.y * 0.9;
    let enemies: Vec<(Vec3, f32)> = battle
        .vehicles
        .iter()
        .enumerate()
        .filter(|(j, v)| v.team != me.team && v.alive() && battle.known(*j, me.team))
        .map(|(_, v)| (v.eye(), v.view_range()))
        .collect();
    let mut best: Option<(f32, Vec2)> = None;
    // Under fire from nowhere it goes farther for it, and best the way it rolls.
    let sniped = mind.sniped > 0.0;
    let stop = here + facing(me.body.yaw) * me.body.speed * if sniped { 1.5 } else { 0.0 };
    let hides = mind.craft;
    let reach = if hides {
        (me.guns[0].reload * 3.5).clamp(14.0, 32.0)
    } else {
        22.0
    };
    for _ in 0..if sniped {
        120
    } else if hides {
        90
    } else if mind.tactics {
        30
    } else {
        14
    } {
        let angle = mind.dice.range(0.0, std::f32::consts::TAU);
        let away = mind.dice.range(5.0, if sniped { 50.0 } else { reach });
        let spot = here + Vec2::from_angle(angle) * away;
        // Backwards it is slower, and has to stop first.
        let back = (spot - stop).dot(facing(me.body.yaw)) < 0.0;
        let mut cost = if sniped {
            spot.distance(stop) * if back { 2.0 } else { 1.0 }
        } else {
            away
        };
        if mind.tactics {
            // Straight on or back: turning would show its side.
            let off = wrap(yaw_of(spot - here) - me.body.yaw).abs();
            let off = off.min(std::f32::consts::PI - off);
            if off > if sniped || hides { 1.4 } else { 0.8 } {
                continue;
            }
            cost += off * if sniped { 6.0 } else { 10.0 };
        }
        if best.is_some_and(|b| b.0 < cost) || !nav.straight(here, spot, half_width(me) + 0.2) {
            continue;
        }
        let top = above(&battle.ground, spot, height);
        // Shells go through leaves, so it is worth less.
        let mut leaves = false;
        let hidden = enemies.iter().all(|(e, view)| {
            !battle.ground.clear(*e, top) || {
                leaves = true;
                mind.tactics && !battle.exposed(me, spot, *e, *view, false)
            }
        });
        let cost = cost + if leaves { LEAVES } else { 0.0 };
        // Shells of those nobody sees come through leaves and from any distance: only what is solid
        // helps, and has to be as wide as the tank.
        let solid = |s: &Vec3| {
            let across = (spot - Vec2::new(s.x, s.z)).perp().normalize_or_zero() * 2.5;
            [-across, Vec2::ZERO, across].iter().all(|a| {
                !battle
                    .ground
                    .clear(*s, above(&battle.ground, spot + *a, height))
            })
        };
        let hidden = hidden && mind.snipers.iter().flatten().all(solid);
        if hidden && best.is_none_or(|b| cost < b.0) {
            best = Some((cost, spot));
        }
    }
    best.map(|b| b.1)
}

/// Out of sight and farther from `foe`, as far as the time to load allows.
fn retreat(mind: &mut Mind, battle: &Battle, i: usize, nav: &Nav, foe: Vec2) -> Option<Vec2> {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    let far = (me.guns[0].reload * me.tank.stats.reverse / 3.6 * 0.7).clamp(10.0, 45.0);
    let eyes: Vec<Vec3> = battle
        .vehicles
        .iter()
        .enumerate()
        .filter(|(k, v)| v.team != me.team && v.alive() && battle.known(*k, me.team))
        .map(|(_, v)| v.eye())
        .collect();
    let away = (here - foe).normalize_or(Vec2::X);
    let high = me.tank.shape.bounds.max.y * 0.9;
    let mut best: Option<(f32, Vec2)> = None;
    for _ in 0..30 {
        let way = Vec2::from_angle(mind.dice.range(-1.2, 1.2)).rotate(away);
        let spot = here + way * mind.dice.range(8.0, far.max(9.0));
        let top = above(&battle.ground, spot, high);
        let gain = spot.distance(foe) - here.distance(foe);
        if best.is_some_and(|b| b.0 > gain)
            || !nav.straight(here, spot, half_width(me) + 0.2)
            || eyes.iter().any(|e| battle.ground.clear(*e, top))
        {
            continue;
        }
        best = Some((gain, spot));
    }
    best.map(|b| b.1)
}

/// A place beside the target. With tactics, near and out of the sight of the
/// other enemies.
fn flank(mind: &mut Mind, battle: &Battle, i: usize, j: usize, nav: &Nav) -> Option<Vec2> {
    let (me, them) = (&battle.vehicles[i], &battle.vehicles[j]);
    let all = battle.vehicles.iter().enumerate();
    let others =
        all.filter(|(k, v)| *k != j && v.team != me.team && v.alive() && battle.known(*k, me.team));
    let others: Vec<Vec3> = others.map(|(_, v)| v.eye()).collect();
    let mut best: Option<(f32, Vec2)> = None;
    let ahead = facing(them.body.yaw);
    let side = Vec2::new(-ahead.y, ahead.x);
    for _ in 0..8 {
        let left = if mind.dice.unit() < 0.5 { 1.0 } else { -1.0 };
        let out = side * left * mind.dice.range(40.0, 90.0) - ahead * mind.dice.range(-10.0, 50.0);
        let spot = them.body.flat() + out;
        if nav.room(spot) <= 3.0 {
            continue;
        }
        if !mind.tactics {
            return Some(spot);
        }
        let top = above(&battle.ground, spot, 2.0);
        let seen = others
            .iter()
            .filter(|e| battle.ground.clear(**e, top))
            .count();
        let useful = battle.ground.clear(top, them.center());
        let cost =
            seen as f32 + spot.distance(me.body.flat()) / 80.0 + if useful { 0.0 } else { 1.0 };
        if best.is_none_or(|b| cost < b.0) {
            best = Some((cost, spot));
        }
    }
    best.map(|b| b.1)
}

/// Where the known enemies look, worked out in squares and only where a search
/// for a way comes by.
struct Seen<'a> {
    battle: &'a Battle,
    /// With the metres from which each sees the tank in the open.
    eyes: Vec<(Vec3, f32)>,
    /// Around the tank; less than 0 where nobody has looked yet.
    squares: Vec<Cell<f32>>,
    middle: Vec2,
}

impl<'a> Seen<'a> {
    /// Metres across a square.
    const WIDE: f32 = 10.0;
    /// Squares along one side. What is farther off is not looked at.
    const ACROSS: i32 = 40;

    fn new(battle: &'a Battle, me: &Vehicle, wanted: bool, snipers: &[[Vec3; EYES]]) -> Self {
        let mut eyes: Vec<(Vec3, f32)> = Vec::new();
        if wanted {
            let all = battle.vehicles.iter().enumerate();
            let all =
                all.filter(|(j, v)| v.team != me.team && v.alive() && battle.known(*j, me.team));
            let share = 1.0 - me.tank.stats.concealment.moving;
            eyes = all
                .map(|(_, v)| (v.eye(), v.view_range() * share))
                .collect();
            eyes.extend(snipers.iter().map(|s| (s[0], SNIPER)));
            eyes.sort_by(|a, b| {
                a.0.distance(me.body.pos)
                    .total_cmp(&b.0.distance(me.body.pos))
            });
            eyes.truncate(4);
        }
        let count = if eyes.is_empty() {
            0
        } else {
            Self::ACROSS * Self::ACROSS
        };
        let squares = vec![Cell::new(-1.0); count as usize];
        Self {
            battle,
            eyes,
            squares,
            middle: me.body.flat(),
        }
    }

    /// Tolls would send the search all over the map; a near guess is enough.
    fn greed(&self) -> f32 {
        if self.eyes.is_empty() { 1.0 } else { 1.6 }
    }

    /// What a metre there costs on top.
    fn toll(&self, at: Vec2) -> f32 {
        if self.eyes.is_empty() {
            return 0.0;
        }
        let square = ((at - self.middle) / Self::WIDE).round().as_ivec2();
        let own = square + Self::ACROSS / 2;
        if own.min_element() < 0 || own.max_element() >= Self::ACROSS {
            return 0.0;
        }
        let known = &self.squares[(own.y * Self::ACROSS + own.x) as usize];
        if known.get() < 0.0 {
            let ground = &self.battle.ground;
            let top = above(ground, self.middle + square.as_vec2() * Self::WIDE, 1.8);
            let sees = |(e, reach): &&(Vec3, f32)| {
                let need = e.distance(top) / reach;
                need < 1.0
                    && ground.veil(*e, top, [BESIDE, 0.0], &self.battle.crushed) >= need
                    && ground.clear(*e, top)
            };
            known.set(0.8 * self.eyes.iter().filter(sees).count() as f32);
        }
        known.get()
    }
}

/// m/s² at which a tank surely slows down, a little less than on a level road.
const SLOWS: f32 = 4.0;
/// Metres from deep water at which half the hull may hang over the edge.
const RIM: f32 = 2.8;

/// Seconds until steering so takes the tank into deep water, if it does. It
/// brakes as soon as it can, or first drives on for a moment.
fn sinks(battle: &Battle, me: &Vehicle, turn: f32, on: f32) -> Option<f32> {
    const STEP: f32 = 0.1;
    let body = &me.body;
    let wet = |at: Vec2| battle.ground.depth(at) > DEEP;
    let rate = me.tank.stats.hull_turn.to_radians();
    let turn = if me.tank.shape.tracks.wheeled() && body.speed < 0.0 {
        -turn
    } else {
        turn
    };
    let (mut at, mut yaw) = (body.flat(), body.yaw);
    let (mut speed, mut spin, mut t) = (body.speed, body.spin, 0.0);
    while speed.abs() > 0.3 && t < 5.0 {
        t += STEP;
        spin += (turn * rate * 0.8 - spin).clamp(-rate * 4.0 * STEP, rate * 4.0 * STEP);
        yaw += spin * STEP;
        if t > on {
            speed -= speed.signum() * (SLOWS * STEP).min(speed.abs());
        }
        at += facing(yaw) * speed * STEP;
        // Not its middle alone: the edge gives way under the end that goes ahead.
        if wet(at) || wet(at + facing(yaw) * speed.signum() * 2.2) {
            return Some(t);
        }
    }
    None
}

/// Changes the steering that would end in deep water: brakes, and swings the
/// way that keeps it dry longest.
fn keep_dry(mind: &mut Mind, battle: &Battle, me: &Vehicle, input: &mut Input, dt: f32) {
    if battle.ground.map.water.is_none() {
        return;
    }
    let here = me.body.flat();
    let speed = me.body.speed;
    // On the brink it rolls back before it turns, or an end swings over the edge.
    let brink: Vec2 = (0..12)
        .map(|i| facing(i as f32 * std::f32::consts::TAU / 12.0))
        .filter(|d| battle.ground.depth(here + *d * RIM) > DEEP)
        .sum();
    if brink != Vec2::ZERO && speed.abs() < 2.5 {
        let towards = facing(me.body.yaw).dot(brink.normalize_or_zero());
        if towards.abs() > 0.25 {
            input.throttle = -towards.signum();
            input.turn = 0.0;
        }
        if speed.abs() < 0.3 {
            // Something may stand behind it.
            mind.stuck += dt;
        }
        return;
    }
    // For the next moment it does as it wants, and must still be able to stop.
    if sinks(battle, me, input.turn, 0.25).is_none() {
        return;
    }
    input.throttle = -speed.signum();
    let dry = |turn: &f32| sinks(battle, me, *turn, 0.0).unwrap_or(9.0);
    let ways = [input.turn, 0.0, 1.0, -1.0];
    let best = ways.iter().copied().max_by(|a, b| {
        let near = |t: f32| (t - input.turn).abs() * 0.01;
        (dry(a) - near(*a)).total_cmp(&(dry(b) - near(*b)))
    });
    input.turn = best.unwrap_or(0.0);
}

#[allow(clippy::too_many_arguments)]
pub(super) fn drive(
    mind: &mut Mind,
    battle: &Battle,
    i: usize,
    nav: &Nav,
    open: Option<&craft::Open>,
    blocks: &[(usize, Avoid)],
    searches: &mut i32,
    input: &mut Input,
    dt: f32,
) {
    let me = &battle.vehicles[i];
    if mind.halt > 0.0 && mind.mark.is_some() && battle.ground.depth(me.body.flat()) <= DEEP {
        face(mind, battle, i, input);
        if me.arc(0).is_none() {
            // The turret does the work; turning the hull would spoil the aim.
            input.turn = 0.0;
        }
        keep_dry(mind, battle, me, input, dt);
        return;
    }
    steer(mind, battle, i, nav, open, blocks, searches, input, dt);
    if battle.ground.depth(me.body.flat()) <= DEEP {
        keep_dry(mind, battle, me, input, dt);
    }
}

#[allow(clippy::too_many_arguments)]
fn steer(
    mind: &mut Mind,
    battle: &Battle,
    i: usize,
    nav: &Nav,
    open: Option<&craft::Open>,
    blocks: &[(usize, Avoid)],
    searches: &mut i32,
    input: &mut Input,
    dt: f32,
) {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    // Out of deep water before all else, whichever way round is quicker.
    if battle.ground.depth(here) > DEEP
        && let Some(dry) = nav.way_out(here)
    {
        let off = wrap(yaw_of(dry - here) - me.body.yaw);
        let back = off.abs() > std::f32::consts::FRAC_PI_2;
        let off = if back {
            wrap(off + std::f32::consts::PI)
        } else {
            off
        };
        input.turn = (off * 2.5).clamp(-1.0, 1.0);
        input.throttle = if off.abs() < 1.0 { 1.0 } else { 0.0 } * if back { -1.0 } else { 1.0 };
        mind.path.clear();
        mind.backing = 0.0;
        return;
    }
    let teams = &battle.ground.map.teams;
    let goal = match mind.goal {
        Goal::Wait => None,
        Goal::Cover(at) | Goal::Flank(at) | Goal::Post(at) | Goal::Hunt(at) => Some(at),
        Goal::Ram(j) => {
            // Full speed, and to where it will be.
            let them = &battle.vehicles[j].body;
            let ahead = Vec2::new(them.velocity().x, them.velocity().z);
            let to = them.flat() - here;
            let to = to + ahead * (to.length() / me.body.speed.max(5.0)).min(2.0);
            let off = wrap(yaw_of(to) - me.body.yaw);
            input.turn = (off * 3.0).clamp(-1.0, 1.0);
            input.throttle = if off.abs() < 1.0 { 1.0 } else { 0.2 };
            mind.path.clear();
            return;
        }
        Goal::Push(j) => Some(battle.vehicles[j].body.flat()),
        Goal::Defend => Some(teams[me.team as usize].base.pos),
        Goal::Capture => Some(teams[1 - me.team as usize].base.pos),
        Goal::Advance => {
            while mind.leg + 1 < mind.route.len() && here.distance(mind.route[mind.leg]) < 18.0 {
                mind.leg += 1;
            }
            if mind.craft {
                // The route tells whither, not every metre. It makes for a point some way on and keeps to
                // that until it is there, or it would turn back and forth between two ways.
                let last = mind.route.len() - 1;
                let (to, until) = mind.bound_for;
                if to <= mind.leg && mind.leg < last
                    || to > last
                    || battle.time > until
                    || here.distance(mind.route[to.min(last)]) < 20.0
                {
                    if to <= last && to > mind.leg {
                        mind.leg = to;
                    }
                    let (mut far, mut n) = (0.0, mind.leg);
                    while n < last && far < 90.0 {
                        far += mind.route[n].distance(mind.route[n + 1]);
                        n += 1;
                    }
                    let speed = me.tank.stats.speed / 3.6;
                    mind.bound_for = (
                        n,
                        battle.time + 12.0 + (here.distance(mind.route[n]) * 2.5) / speed,
                    );
                }
                Some(mind.route[mind.bound_for.0])
            } else {
                mind.route.get(mind.leg).copied()
            }
        }
    };
    let near = match mind.goal {
        Goal::Capture | Goal::Defend => 12.0,
        // A metre decides whether a crest covers it.
        Goal::Post(_) => 0.8,
        Goal::Cover(_) if mind.sniped > 0.0 => 1.5,
        _ => 4.0,
    };
    let Some(goal) = goal.filter(|g| g.distance(here) > near) else {
        mind.path.clear();
        mind.stuck = 0.0;
        face(mind, battle, i, input);
        return;
    };

    if mind.backing > 0.0 {
        mind.backing -= dt;
        input.throttle = -1.0;
        input.turn = mind.swerve;
        return;
    }
    let slack = if matches!(mind.goal, Goal::Push(_)) {
        20.0
    } else {
        near.min(6.0)
    };
    let lost = mind.path.is_empty() || mind.towards.distance(goal) > slack;
    if (lost || mind.replan <= -12.0) && mind.replan <= 0.0 && *searches > 0 {
        *searches -= 1;
        mind.replan = 1.0;
        let avoid: Vec<Avoid> = blocks
            .iter()
            .filter(|b| b.0 != i && mind.goal != Goal::Push(b.0))
            .map(|b| b.1)
            .collect();
        let seen = Seen::new(
            battle,
            me,
            mind.tactics && (!mind.bold || mind.craft),
            &mind.snipers,
        );
        let open = open.filter(|_| mind.craft);
        // Light tanks are gone before anybody has aimed.
        let shy = if me.tank.stats.class == Class::Light {
            1.5
        } else {
            2.5
        };
        let way = nav.path_by(here, goal, half_width(me), &avoid, seen.greed(), |at| {
            seen.toll(at) + open.map_or(0.0, |o| (o.at(at) - 0.15).max(0.0) * shy)
        });
        mind.path = way.unwrap_or_default();
        if let (Goal::Post(at), Some(end)) = (mind.goal, mind.path.last_mut()) {
            // The search ends on its grid.
            *end = at;
        }
        mind.next = 0;
        mind.towards = goal;
        if mind.path.is_empty() && matches!(mind.goal, Goal::Push(_)) {
            mind.barred = 8.0;
        }
        if mind.path.is_empty() && mind.goal == Goal::Advance && mind.leg + 1 < mind.route.len() {
            // No way there: try the next point of the route.
            mind.leg += 1;
        }
    }
    let Some(last) = mind.path.len().checked_sub(1) else {
        return;
    };
    // A corner is passed when it is near, or when the one after is in reach.
    while mind.next < last {
        let near = here.distance(mind.path[mind.next]) < 3.0;
        let past = nav.straight(here, mind.path[mind.next + 1], half_width(me) + 0.4)
            && here.distance(mind.path[mind.next]) < 14.0;
        if !near && !past {
            break;
        }
        mind.next += 1;
    }
    let to = mind.path[mind.next] - here;
    if mind.next == last && to.length() < near.min(3.0) {
        mind.path.clear();
        return;
    }

    let mut off = wrap(yaw_of(to) - me.body.yaw);
    // Into cover and out of trouble backwards, with the front to the enemy.
    let short =
        matches!(mind.goal, Goal::Post(_)) && mind.post.is_some() && here.distance(goal) < 25.0;
    // Who shows its rear to an enemy pays for it: on short ways it backs off instead.
    let rear = mind.craft && here.distance(goal) < 70.0 && {
        let all = battle.vehicles.iter().enumerate();
        let foes = all.filter(|(k, v)| v.team != me.team && v.alive() && battle.known(*k, me.team));
        let near = foes.map(|(_, v)| v).filter(|v| {
            v.body.pos.distance(me.body.pos) < 350.0 && battle.ground.clear(v.eye(), me.center())
        });
        near.min_by(|a, b| {
            a.body
                .pos
                .distance(me.body.pos)
                .total_cmp(&b.body.pos.distance(me.body.pos))
        })
        .is_some_and(|v| wrap(yaw_of(to) - yaw_of(v.body.flat() - here)).abs() > 1.9)
    };
    let reverse = rear && off.abs() > 1.2
        || (short || matches!(mind.goal, Goal::Cover(_)))
            && off.abs() > if short { 1.6 } else { 1.9 };
    if reverse {
        off = wrap(off + std::f32::consts::PI);
    }
    input.turn = (off * 2.5).clamp(-1.0, 1.0);
    let straight = (1.0 - off.abs() / 0.9).clamp(0.0, 1.0);
    // Slower into a sharp corner, so as not to swing wide into a house.
    let corner = if mind.next < last {
        let after = mind.path[mind.next + 1] - mind.path[mind.next];
        let bend = wrap(yaw_of(after) - yaw_of(to)).abs();
        let brake = (to.length() / 14.0).clamp(0.25, 1.0);
        if bend > 0.5 { brake } else { 1.0 }
    } else {
        1.0
    };
    // Gently up to a crest, or it rolls over it.
    let gently = match mind.goal {
        Goal::Post(at) => (here.distance(at) / 7.0).clamp(0.22, 1.0),
        _ => 1.0,
    };
    let pace = if mind.goal == Goal::Advance && mind.target.is_none() {
        mind.pace
    } else {
        1.0
    };
    input.throttle = straight * corner * gently * pace * if reverse { -1.0 } else { 1.0 };
    // On wheels it cannot turn on the spot: to and fro, or in a bow if there is room.
    if me.tank.shape.tracks.wheeled() && off.abs() > 0.45 {
        let bow = here + to.normalize_or_zero() * 2.0 + facing(me.body.yaw) * 9.0;
        let ahead = to.length() > 20.0 && nav.straight(here, bow, half_width(me) + 1.0);
        let fore = ahead || (battle.time / 2.5) as i32 % 2 == 0;
        input.throttle = if fore != reverse { 0.45 } else { -0.45 };
        input.turn = off.signum();
    }

    if me.health().tracks && input.throttle.abs() > 0.2 && me.body.speed.abs() < 0.5 {
        mind.stuck += dt;
    } else {
        mind.stuck = (mind.stuck - dt * 2.0).max(0.0);
    }
    if mind.stuck > 1.6 {
        mind.stuck = 0.0;
        mind.backing = mind.dice.range(0.8, 1.8);
        mind.swerve = mind.dice.range(-1.0, 1.0);
        mind.path.clear();
        mind.replan = 0.0;
    }
}

/// Standing still: turns the hull so that the armour covers the tank best, as
/// far as the gun allows.
fn face(mind: &mut Mind, battle: &Battle, i: usize, input: &mut Input) {
    let me = &battle.vehicles[i];
    // Out of sight it stays as it is, to roll straight back to its place.
    if mind.post.is_some() && matches!(mind.goal, Goal::Cover(_)) {
        return;
    }
    let Some(at) = mind.last_seen else { return };
    let to = Vec2::new(at.x, at.z) - me.body.flat();
    let bearing = wrap(yaw_of(to) - me.body.yaw);
    // Of two sides about as good, the one it already stands to; then it stays.
    let [left, right] = mind.stances;
    let kept = mind.stance.filter(|s| *s == left || *s == right);
    let near = |s: Stance| s.cover - wrap(bearing - s.bearing).abs() * 0.05;
    let best = if near(left) > near(right) {
        left
    } else {
        right
    };
    let stance = kept
        .filter(|k| near(*k) + 0.05 > near(best))
        .unwrap_or(best);
    mind.stance = Some(stance);
    // At a place it chose, the way it chose to stand there.
    let chosen = mind.post.filter(|p| p.at.distance(me.body.flat()) < 4.0);
    let stance = chosen.map_or(stance, |p| Stance {
        bearing: p.bearing,
        cover: p.open,
    });
    if let Some(arc) = me.arc(0) {
        // By what the gun is laid on, which leads a moving target.
        let laid = if mind.mark.is_some() {
            me.input.aim
        } else {
            at
        };
        input.turn = bear(mind, me, arc, laid, stance.bearing);
        return;
    }
    let off = wrap(bearing - stance.bearing);
    if off.abs() > 0.08 {
        input.turn = (off * 3.0).clamp(-1.0, 1.0);
    }
}

/// Steering that brings the main gun to bear on a place, though it turns no
/// further than `arc`. The hull rests while the gun can do the work, for a
/// turning hull spoils the aim.
fn bear(mind: &mut Mind, me: &Vehicle, [low, high]: [f32; 2], at: Vec3, stance: f32) -> f32 {
    let wide = high - low;
    let spare = (wide * 0.15).min(0.05);
    let bearing = me.bearing(0, at);
    let inside = bearing > low + spare && bearing < high - spare;
    let off = wrap(bearing - stance.clamp(low + 2.0 * spare, high - 2.0 * spare));
    if mind.turning {
        mind.turning = off.abs() > (wide * 0.08).min(0.04);
    } else {
        mind.turning = !inside || off.abs() > 0.15 && me.guns[0].reload > 2.0;
    }
    if mind.turning {
        (off * 6.0).clamp(-1.0, 1.0)
    } else {
        0.0
    }
}
