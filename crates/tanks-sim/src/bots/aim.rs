//! Whom a bot shoots, and the plate it aims at.

use glam::{Vec2, Vec3};

use super::{Mind, Skill, groups};
use crate::{
    armor::{self, Node, Verdict},
    battle::Battle,
    combat::SEEP,
    geom::Dice,
    gunnery,
    vehicle::{Input, Vehicle},
};
use tanks_core::{GunKind, ShellKind};

/// A place on an enemy to aim at.
#[derive(Clone, Copy, Debug)]
pub struct Mark {
    pub node: Node,
    /// In the node's frame.
    pub at: Vec3,
    /// The share of the shell's damage expected.
    pub worth: f32,
    /// The kind of shell this holds for.
    pub shell: u8,
}

/// The share of a shell's damage expected at `at`: the middle of the aim and
/// four places round it, as wide as shots scatter. High explosive counts when
/// it is stopped too, since it still does half its damage less the plate.
fn worth(me: &Vehicle, target: &Vehicle, from: Vec3, at: Vec3, shell: u8) -> f32 {
    let shells = &me.tank.stats.guns[0].shells;
    let stats = &shells[(shell as usize).min(shells.len() - 1)];
    let caliber = me.tank.shape.guns[0].caliber;
    let distance = from.distance(at);
    let pen = armor::pen_at(stats, distance);
    let straight = (at - from) / distance.max(0.1);
    // Shells arrive falling: a slow one meets a roof the flat ray would not.
    let fall = gunnery::GRAVITY * distance / (stats.velocity * stats.velocity);
    let dir = (straight - Vec3::Y * fall).normalize();
    let side = dir.cross(Vec3::Y).normalize_or(Vec3::X);
    let up = side.cross(dir);
    // Most shots land within half the radius of the aim.
    let wide = me.tank.stats.guns[0].dispersion * distance / 100.0 * 0.5;
    let around = [Vec2::ZERO, Vec2::X, -Vec2::X, Vec2::Y, -Vec2::Y];
    let mut sum = 0.0;
    for (i, o) in around.iter().enumerate() {
        let through = at + (side * o.x + up * o.y) * wide;
        let start = through - dir * 12.0;
        let met = target.armor.trace(&target.places, start, dir, 24.0);
        let out = armor::resolve(&met, dir, stats.kind, caliber, pen);
        // The nearer the armour is to the limit, the more rolls fail.
        let near = (pen / out.armor.max(1.0) - 0.85) / 0.3;
        let share = match out.verdict {
            Verdict::Pierced if stats.kind == ShellKind::Flame => 1.0,
            Verdict::Pierced => near.clamp(0.3, 1.0),
            Verdict::Stopped => {
                let pierce = near.clamp(0.0, 0.3);
                if stats.kind == ShellKind::He {
                    // A stopped HE shell still does half its damage less 1.1
                    // per mm of the plate that stopped it (combat.rs).
                    let blast = (0.5 - 1.1 * out.thick / stats.damage.max(1.0)).max(0.0);
                    pierce + (1.0 - pierce) * blast
                } else if stats.kind == ShellKind::Flame {
                    SEEP
                } else {
                    pierce
                }
            }
            _ => 0.0,
        };
        sum += share * if i == 0 { 2.0 } else { 1.0 };
    }
    sum / 6.0
}

/// Whether the main gun can be raised or lowered enough to point at a place.
fn reaches(me: &Vehicle, at: Vec3) -> bool {
    let gun = &me.tank.shape.guns[0];
    let mount = match gun.turret {
        ..0 => &me.places.hull,
        i => &me.places.turrets[i as usize],
    };
    let to = mount.inverse().transform_point3(at) - gun.pos;
    let pitch = to.y.atan2(Vec2::new(to.x, to.z).length()).to_degrees();
    // On uneven ground a little moving about helps.
    pitch > gun.pitch[0] - 1.0 && pitch < gun.pitch[1] + 1.0
}

/// Whether a wreck lies in a shell's way.
fn wreck_between(battle: &Battle, from: Vec3, at: Vec3) -> bool {
    let to = at - from;
    let long = to.length();
    let dir = to / long.max(0.1);
    battle.vehicles.iter().any(|v| {
        let along = (v.center() - from).dot(dir);
        !v.alive()
            && along > 0.0
            && along < long
            && (v.center() - from - dir * along).length() < 5.0
            && !v.armor.trace(&v.places, from, dir, long).is_empty()
    })
}

/// What a mark is worth once the loading it costs is counted: another kind of
/// shell throws away what is loaded, or the loading done so far.
fn value(me: &Vehicle, mark: &Mark) -> f32 {
    let gun = &me.guns[0];
    if mark.shell == gun.shell {
        return mark.worth;
    }
    let lost = (me.tank.stats.guns[0].reload - gun.reload).max(0.0);
    mark.worth * 0.8 / (1.0 + lost / 20.0)
}

/// The best place on `target` to aim at from `from`, looking at `tries` plates.
pub fn best_mark(
    me: &Vehicle,
    target: &Vehicle,
    from: Vec3,
    tries: usize,
    dice: &mut Dice,
    clear: impl Fn(Vec3) -> bool,
) -> Option<Mark> {
    let hull = Node::Hull;
    let middle = target
        .places
        .hull
        .inverse()
        .transform_point3(target.center());
    let shells = me.tank.stats.guns[0].shells.len() as u8;
    let mut best: Option<Mark> = None;
    let mut consider = |node: Node, at: Vec3, shell: u8| {
        let world = target.places.of(node).transform_point3(at);
        if !clear(world) {
            return;
        }
        let mark = Mark {
            node,
            at,
            worth: worth(me, target, from, world, shell),
            shell,
        };
        if best.is_none_or(|b| value(me, &mark) > value(me, &b) + 0.02) {
            best = Some(mark);
        }
    };
    for shell in 0..shells {
        consider(hull, middle, shell);
    }
    let marks = &target.armor.marks;
    let mut looked = 0;
    for _ in 0..tries * 6 {
        if looked >= tries || marks.is_empty() {
            break;
        }
        let (node, at, normal) = marks[dice.below(marks.len())];
        let place = target.places.of(node);
        let world = place.transform_point3(at);
        let facing = place
            .transform_vector3(normal)
            .dot((from - world).normalize());
        if facing < 0.15 {
            continue;
        }
        looked += 1;
        consider(node, at, me.guns[0].shell);
    }
    best
}

pub(super) fn choose(mind: &mut Mind, battle: &Battle, i: usize, skill: Skill) {
    let me = &battle.vehicles[i];
    let from: Vec3 = me.places.guns[0].translation.into();
    let mut best: Option<(f32, usize)> = None;
    for (j, v) in battle.vehicles.iter().enumerate() {
        if v.team == me.team || !v.alive() || !battle.known(j, me.team) {
            continue;
        }
        let distance = me.body.pos.distance(v.body.pos);
        let sight = battle.ground.clear(from, v.center()) || battle.ground.clear(from, v.eye());
        // Far off and out of sight it is for those whose flank it is on.
        if mind.group.is_some() && !sight && distance > groups::NEAR {
            continue;
        }
        let mut score = 300.0 / (distance + 60.0) + 1.0 - v.hp / v.tank.stats.hp;
        score += if sight { 4.0 } else { 0.0 };
        // Swinging the gun about costs time: stay on a target.
        score += if mind.target == Some(j) { 0.7 } else { 0.0 };
        // What others of its group shoot at is gone sooner.
        if skill.tactics && mind.mates.iter().any(|m| m.target == Some(j)) {
            score += 0.6;
        }
        // Swinging the whole tank about costs more.
        if let Some([low, high]) = me.arc(0) {
            let bearing = me.bearing(0, v.center());
            score -= (low - bearing).max(bearing - high).max(0.0) * 0.6;
        }
        if best.is_none_or(|b| score > b.0) {
            best = Some((score, j));
        }
    }
    let target = best.map(|b| b.1);
    if target != mind.target {
        mind.target = target;
        mind.watched = 0.0;
        mind.mark = None;
    }
    let Some(j) = target else { return };
    let them = &battle.vehicles[j];
    mind.last_seen = Some(them.center());
    let clear = |at: Vec3| {
        // Up to just before the tank itself, which is no part of the ground.
        battle
            .ground
            .clear(from, at + (from - at).normalize_or_zero() * 0.5)
            && reaches(me, at)
            && !wreck_between(battle, from, at)
    };
    // What was good a moment ago is kept unless something is clearly better,
    // so the gun can settle.
    let kept = mind.mark.and_then(|m| {
        let world = them.places.of(m.node).transform_point3(m.at);
        clear(world).then(|| Mark {
            worth: worth(me, them, from, world, m.shell),
            ..m
        })
    });
    let found = best_mark(me, them, from, skill.marks, &mut mind.dice, clear);
    mind.mark = match (kept, found) {
        (Some(k), Some(f)) if value(me, &f) < value(me, &k) + 0.15 => Some(k),
        (k, f) => f.or(k),
    };
}

pub(super) fn shoot(mind: &mut Mind, battle: &Battle, i: usize, skill: Skill, input: &mut Input) {
    let me = &battle.vehicles[i];
    let from: Vec3 = me.places.guns[0].translation.into();
    let Some((j, mark)) = mind.target.zip(mind.mark) else {
        // Looks where the enemy was last, or ahead.
        let ahead = from + me.ahead() * 150.0;
        input.aim = mind.last_seen.unwrap_or(ahead);
        return;
    };
    let them = &battle.vehicles[j];
    if !them.alive() {
        mind.target = None;
        return;
    }
    input.shell = mark.shell;
    let stats = me.shell(0);
    let at = them.places.of(mark.node).transform_point3(mark.at);
    let distance = from.distance(at);
    let side = (at - from).cross(Vec3::Y).normalize_or(Vec3::X);
    let off = (side * mind.error.x + Vec3::Y * mind.error.y) * distance / 100.0;
    input.aim = gunnery::lead(from, at, them.body.velocity(), stats.velocity) + off;

    let (dir, _) = gunnery::lay(from, input.aim, stats.velocity);
    let bore = me.bore(0);
    let miss = (bore - dir).length() * distance;
    // High explosive still does blast damage on a near miss, so it needs a
    // wider error allowance than a pinpoint shot: half the blast radius.
    let shells = &me.tank.stats.guns[0].shells;
    let shell = &shells[(mark.shell as usize).min(shells.len() - 1)];
    let tolerance = (0.35 + distance * 0.0015).max(shell.radius * 0.5);
    let ready = mind.watched > skill.reaction && miss < tolerance;
    // Up close there is no time to wait for the aim to close.
    let near = (150.0 / distance.max(20.0)).clamp(1.0, 3.0);
    let steady = me.guns[0].bloom < skill.patience * near;
    // A shot that can neither pierce nor blast is only worth it to break a track.
    let useful = mark.worth > 0.12 || mind.watched > 4.0;
    // Rays from inside a wall say so at once.
    let free = |from: Vec3| {
        battle
            .ground
            .clear(from, at + (from - at).normalize_or_zero() * 0.5)
            && !wreck_between(battle, from, at)
    };
    let friend = |from: Vec3, bore: Vec3| {
        battle.vehicles.iter().enumerate().any(|(k, v)| {
            k != i && v.team == me.team && {
                let to = v.center() - from;
                let along = to.dot(bore);
                along > 0.0 && along < distance && (to - bore * along).length() < 2.6
            }
        })
    };
    let reaches = stats.kind != ShellKind::Flame || distance < gunnery::FLAME * 0.95;
    // The other guns have a trigger, and often a turret, of their own.
    // Out of the bushes only the big gun is worth the noise.
    let lurks = mind
        .post
        .is_some_and(|p| p.unseen && p.at.distance(me.body.flat()) < 4.0);
    input.fire_second = !lurks
        && mind.watched > skill.reaction
        && distance < 350.0
        && (0..me.guns.len()).any(|g| {
            let from = Vec3::from(me.places.guns[g].translation);
            let (dir, _) = gunnery::lay(from, input.aim, me.shell(g).velocity);
            let cannon = me.tank.shape.guns[g].kind == GunKind::Cannon;
            !me.is_main(g)
                && (me.bore(g) - dir).length() * distance < tolerance
                && (!cannon || me.guns[g].bloom < skill.patience * near)
                && free(from)
                && !friend(from, me.bore(g))
        });
    if ready && reaches && free(from) && !friend(from, bore) {
        input.fire = steady && useful;
        if input.fire && me.guns[0].reload <= 0.0 {
            let e = skill.error;
            mind.error = Vec2::new(mind.dice.bell(), mind.dice.bell() * 0.6) * e;
        }
    }
}
