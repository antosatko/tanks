//! Places to fight from: behind a crest with only the turret over it, or at a
//! corner with the hull behind the house. Neither is looked for by name. A
//! place is as good as the area of the tank that the enemy's shells would go
//! through from there is small, and that comes out for both.

use glam::{Vec2, Vec3};
use tanks_core::{Class, tank::ShellStats};

use super::{Goal, Mind, Skill, craft, guess::Guess, moves};
use crate::{
    armor::{self, Places, Verdict},
    battle::Battle,
    drive::{self, Body},
    geom::{Dice, wrap, yaw_of},
    nav::{Nav, above},
    vehicle::Vehicle,
};

/// Metres between the rays that measure a tank.
const FINE: f32 = 0.45;
/// Metres to each side of its place from which the gun must see as well.
const SPARE: f32 = 0.6;
/// Square metres that a second enemy with a view of the place counts for.
const OTHERS: f32 = 0.9;
/// Square metres that a metre of way counts for.
const WAY: f32 = 0.035;
/// Metres behind a bush at which it still hides a tank that fires.
const BEHIND: f32 = 21.5;
/// The share of its open area that counts at a place it can fire from unseen.
const UNSEEN: f32 = 0.3;
/// The same where only its shot gives it away.
const LURKS: f32 = 0.7;
/// Square metres that being seen counts for: others come, too.
const SHOWN: f32 = 1.0;
/// Square metres that losing sight of the enemy counts for, if no friend sees it.
const BLIND: f32 = 2.5;
/// How much better another place must be to go there.
const GAIN: f32 = 0.5;
/// An enemy farther off is not worth looking for a place against.
const FAR: f32 = 330.0;
/// Metres between two places from which a tank on the march looks out.
const BOUND: f32 = 130.0;

/// A place to fight from.
#[derive(Clone, Copy, Debug)]
pub struct Post {
    pub at: Vec2,
    /// Where the enemy then is from the bow, in radians; positive is left.
    pub bearing: f32,
    /// Square metres of the tank the enemy can pierce there.
    pub open: f32,
    /// The same with the way there and other enemies counted in.
    pub cost: f32,
    /// Whether leaves hide it from the enemy there even when it fires.
    pub unseen: bool,
    /// Which way the enemy was.
    enemy: Vec2,
}

/// A gun to hide from.
#[derive(Clone, Copy)]
pub struct Threat<'a> {
    pub from: Vec3,
    pub shell: &'a ShellStats,
    pub caliber: f32,
}

impl<'a> Threat<'a> {
    pub fn of(v: &'a Vehicle) -> Self {
        Self {
            from: v.places.guns[0].translation.into(),
            shell: v.shell(0),
            caliber: v.tank.shape.guns[0].caliber,
        }
    }
}

/// Square metres of a tank that a gun can hit and pierce if it stands at `at`
/// with the gun at `bearing` from its bow. None if it could not shoot back, or
/// if it is more than `most`.
pub fn open_area(
    battle: &Battle,
    me: &Vehicle,
    at: Vec2,
    bearing: f32,
    threat: Threat,
    most: f32,
) -> Option<f32> {
    let ground = &battle.ground;
    let shape = &me.tank.shape;
    let to = Vec2::new(threat.from.x, threat.from.z) - at;
    let body = Body::new(ground, &me.tank, at, wrap(yaw_of(to) - bearing));
    let frame = body.frame();
    if let Some([low, high]) = me.arc(0)
        && !(low..=high).contains(&bearing)
    {
        return None;
    }
    let turrets: Vec<f32> = shape
        .turrets
        .iter()
        .map(|t| {
            if t.parent < 0 {
                bearing.clamp(t.yaw[0].to_radians(), t.yaw[1].to_radians())
            } else {
                0.0
            }
        })
        .collect();
    let places = drive::places(
        &me.tank,
        frame,
        &turrets,
        &vec![(0.0, 0.0); shape.guns.len()],
    );
    let gun = &shape.guns[0];
    let mount = if gun.turret < 0 {
        places.hull
    } else {
        places.turrets[gun.turret as usize]
    };
    let target = mount.inverse().transform_point3(threat.from) - gun.pos;
    let pitch = target
        .y
        .atan2(Vec2::new(target.x, target.z).length())
        .to_degrees();
    if pitch < gun.pitch[0] + 0.5 || pitch > gun.pitch[1] - 0.5 {
        return None;
    }
    // It never stops on the very spot: half a metre aside it must see as well.
    let from = mount.transform_point3(gun.pos);
    let aside = Vec3::new(to.y, 0.0, -to.x).normalize_or_zero() * SPARE;
    if [from + aside, from - aside]
        .iter()
        .any(|p| !ground.clear(*p, threat.from))
    {
        return None;
    }
    let open = pierceable(battle, me, &places, threat, most);
    (open <= most).then_some(open)
}

/// Square metres of a tank that a gun can hit and pierce with its parts at
/// `places`. Stops counting beyond `most`.
pub fn pierceable(
    battle: &Battle,
    me: &Vehicle,
    places: &Places,
    threat: Threat,
    most: f32,
) -> f32 {
    let ground = &battle.ground;
    let base = Vec3::from(places.hull.translation);
    let ahead = places.hull.transform_vector3(Vec3::NEG_Z);
    let to = (threat.from - base).normalize_or_zero();
    let (along, across) = (ahead.dot(to).abs(), ahead.cross(to).length());
    let b = &me.tank.shape.bounds;
    let middle = base + Vec3::Y * b.max.y * 0.5;
    let distance = threat.from.distance(middle);
    let pen = armor::pen_at(threat.shell, distance);
    let dir = (middle - threat.from) / distance.max(0.1);
    let side = dir.cross(Vec3::Y).normalize_or(Vec3::X);
    let wide = along * b.max.x + across * b.max.z.max(-b.min.z);
    let (across, tall) = (
        (wide * 2.0 / FINE).ceil() as i32,
        (b.max.y / FINE).ceil() as i32,
    );
    let mut open = 0.0;
    for i in 0..across {
        for j in 0..tall {
            let p = base
                + side * ((i as f32 + 0.5) * FINE - wide)
                + Vec3::Y * ((j as f32 + 0.5) * FINE);
            let dir = (p - threat.from).normalize();
            if !ground.clear(threat.from, p - dir * 2.0) {
                continue;
            }
            let met = me.armor.trace(places, p - dir * 8.0, dir, 16.0);
            let hit = armor::resolve(&met, dir, threat.shell.kind, threat.caliber, pen).verdict;
            if hit == Verdict::Pierced {
                open += FINE * FINE;
                if open > most {
                    return open;
                }
            }
        }
    }
    open
}

/// Looks quickly at places within `reach` for some from which the gun sees
/// `eyes`, which see `view` metres, while the hull or, thanks to foliage, all
/// of the tank is hidden from them, even if it means to `fire`. Bushes count as
/// far as `far`. The best come first.
#[allow(clippy::too_many_arguments)]
fn scan(
    battle: &Battle,
    me: &Vehicle,
    nav: &Nav,
    dice: &mut Dice,
    tries: usize,
    reach: f32,
    far: f32,
    eyes: &[Vec3],
    view: f32,
    fire: bool,
) -> Vec<(f32, Vec2)> {
    let ground = &battle.ground;
    let here = me.body.flat();
    let wide = moves::half_width(me);
    let gun: Vec3 = me.places.guns[0].translation.into();
    let gun = me.places.hull.inverse().transform_point3(gun).y;
    let mut found = Vec::new();
    let mut spots: Vec<Vec2> = (0..tries)
        .map(|_| {
            let away = reach * dice.unit().sqrt();
            here + Vec2::from_angle(dice.range(0.0, std::f32::consts::TAU)) * away
        })
        .collect();
    // Behind each bush around, as seen from the enemy.
    let mut last = u32::MAX;
    ground.near_bushes(here, far + BEHIND, |leaf| {
        let at = Vec2::new(leaf.center.x, leaf.center.z);
        if leaf.object != last && spots.len() < tries * 2 {
            last = leaf.object;
            let eye = eyes[last as usize % eyes.len()];
            let back = (at - Vec2::new(eye.x, eye.z)).normalize_or_zero();
            let spot = at
                + back
                    * if fire {
                        BEHIND
                    } else {
                        me.tank.shape.bounds.max.z + 2.5
                    };
            if spot.distance(here) < far {
                spots.push(spot);
            }
        }
    });
    for spot in spots {
        let away = spot.distance(here);
        if nav.room(spot) <= wide + 0.4 {
            continue;
        }
        let from = above(ground, spot, gun);
        let (mut seen, mut bare, mut unseen) = (0.0, 0.0, 0.0);
        for eye in eyes {
            if !ground.clear(from, *eye) {
                continue;
            }
            seen += 1.0;
            if !battle.exposed(me, spot, *eye, view, fire) {
                unseen += 1.0;
                continue;
            }
            let to = (Vec2::new(eye.x, eye.z) - spot).normalize_or(Vec2::X);
            let side = Vec2::new(-to.y, to.x) * wide * 1.3;
            for at in [spot, spot + side, spot - side] {
                bare += f32::from(ground.clear(*eye, above(ground, at, gun * 0.5))) / 3.0;
            }
        }
        if seen > 0.0 {
            let share = seen / eyes.len() as f32;
            found.push((bare / seen * 3.0 - share - unseen / seen + away * WAY, spot));
        }
    }
    found.sort_by(|a, b| a.0.total_cmp(&b.0));
    // Joined to where it stands, and not all in one heap.
    let mut out: Vec<(f32, Vec2)> = Vec::new();
    for f in found {
        if out.len() < 4 && out.iter().all(|o| o.1.distance(f.1) > 3.0) && nav.joined(here, f.1) {
            out.push(f);
        }
    }
    out
}

/// The best place around to fight the tank `j` from.
fn seek(
    mind: &mut Mind,
    battle: &Battle,
    i: usize,
    j: usize,
    skill: Skill,
    nav: &Nav,
) -> Option<Post> {
    let (me, them) = (&battle.vehicles[i], &battle.vehicles[j]);
    let threat = Threat::of(them);
    let here = me.body.flat();
    let enemy = them.body.flat();
    let bearings: Vec<f32> = match me.arc(0) {
        Some([low, high]) => vec![(low + high) / 2.0],
        None => vec![
            mind.stances[0].bearing,
            mind.stances[1].bearing,
            0.0,
            0.45,
            -0.45,
        ],
    };
    let others: Vec<(Vec3, f32)> = battle
        .vehicles
        .iter()
        .enumerate()
        .filter(|(k, v)| *k != j && v.team != me.team && v.alive() && battle.known(*k, me.team))
        .map(|(_, v)| (v.eye(), v.view_range()))
        .collect();
    let class = me.tank.stats.class;
    let distant = mind.craft && craft::distant(class);
    // Who seeks a distance of its own has to look farther for it.
    let reach = if distant {
        80.0
    } else if mind.craft && class != Class::Heavy {
        55.0
    } else if me.tank.stats.speed > 40.0 {
        36.0
    } else {
        26.0
    };
    let mut spots = scan(
        battle,
        me,
        nav,
        &mut mind.dice,
        skill.marks * 8,
        reach,
        reach,
        &[them.eye()],
        them.view_range(),
        true,
    );
    spots.push((0.0, here));
    // In its nest it knows the best one.
    spots.extend(
        mind.nest
            .as_ref()
            .and_then(|n| n.back(here))
            .map(|at| (0.0, at)),
    );
    let friends: Vec<Vec2> = battle
        .vehicles
        .iter()
        .enumerate()
        .filter(|(k, v)| *k != i && v.body.speed.abs() < 1.0)
        .map(|(_, v)| v.body.flat())
        .collect();
    let shared = battle
        .vehicles
        .iter()
        .enumerate()
        .any(|(k, v)| k != i && v.team == me.team && v.alive() && battle.sees(v, them));
    let mut best: Option<Post> = None;
    for (_, at) in spots {
        if at != here && friends.iter().any(|f| f.distance(at) < 7.0) {
            continue;
        }
        let top = above(&battle.ground, at, me.tank.shape.bounds.max.y);
        let seen = others
            .iter()
            .filter(|(e, view)| battle.exposed(me, at, *e, *view, true))
            .count();
        // Who does not see it hardly hits it, but may guess.
        let exposed = |fired| battle.exposed(me, at, them.eye(), them.view_range(), fired);
        let share = match () {
            _ if !exposed(true) => UNSEEN,
            _ if me.seen <= 0.0 && !exposed(false) => LURKS,
            _ => 1.0,
        };
        // Leaves far before it hide the enemy from it as well.
        let blind = !shared && {
            let need = at.distance(enemy) / (me.view_range() * (1.0 - them.camouflage()));
            !battle.finds([top], [them.eye(), them.center()], need, them.fired())
        };
        let unseen = share == UNSEEN;
        let lost = if blind { BLIND } else { 0.0 } + if unseen { 0.0 } else { SHOWN };
        // Farther is better for those who hit from afar, and each class has its distance.
        let away = at.distance(enemy);
        let far = if distant {
            (1.0 - away / 300.0).max(0.0) * 2.0
        } else {
            0.0
        };
        let ring = if mind.craft {
            craft::ring(class, away)
        } else {
            0.0
        };
        let extra = lost
            + (far + ring)
            + seen as f32 * OTHERS
            + if at == here {
                0.0
            } else {
                GAIN + at.distance(here) * WAY
            };
        let mut tried: Vec<f32> = Vec::new();
        for bearing in &bearings {
            if tried.iter().any(|t| (t - bearing).abs() < 0.1) {
                continue;
            }
            tried.push(*bearing);
            // Turned away, it shows its side to whoever else comes.
            let extra = extra + bearing.abs() * 0.3;
            let most = best.map_or(f32::MAX, |b| (b.cost - extra) / share);
            let Some(open) = open_area(battle, me, at, *bearing, threat, most) else {
                continue;
            };
            let cost = open * share + extra;
            if best.is_none_or(|b| cost < b.cost) {
                best = Some(Post {
                    at,
                    bearing: *bearing,
                    open,
                    cost,
                    unseen,
                    enemy,
                });
            }
        }
    }
    // Where it stands counts only if it can shoot from there.
    best.filter(|b| b.at != here || mind.mark.is_some())
}

/// What to do about the target `j`: go to a good place, shoot, hide while
/// loading. None leaves it to the plain rules.
pub(super) fn fight(
    mind: &mut Mind,
    battle: &Battle,
    i: usize,
    j: usize,
    skill: Skill,
    nav: &Nav,
    looks: &mut i32,
) -> Option<Goal> {
    let (me, them) = (&battle.vehicles[i], &battle.vehicles[j]);
    let here = me.body.flat();
    let enemy = them.body.flat();
    let loading = me.guns[0].reload;
    if here.distance(enemy) > FAR || mind.blind > 7.0 {
        mind.post = None;
        return None;
    }
    // Good only as long as the enemy is about where it was.
    let holds = |p: &Post| {
        let turned = wrap(yaw_of(enemy - p.at) - yaw_of(p.enemy - p.at)).abs();
        turned < 0.3 && p.enemy.distance(enemy) < 45.0
    };
    mind.post = mind.post.filter(holds);
    if let Goal::Cover(_) = mind.goal {
        let back = mind.post.map_or(0.0, |p| p.at.distance(here) / 4.0);
        if loading > 1.2 + back {
            return Some(mind.goal);
        }
    }
    if mind.scout <= 0.0 && *looks > 0 {
        *looks -= 1;
        mind.scout = mind.dice.range(2.5, 4.5);
        let found = seek(mind, battle, i, j, skill, nav);
        let going = mind.post.filter(|p| p.at.distance(here) > 3.0);
        // On the way to a good place, only a much better one turns it round.
        if let Some(new) = found
            && going.is_none_or(|old| new.cost + 0.7 < old.cost)
        {
            mind.post = Some(new);
            mind.trek = 5.0 + new.at.distance(here) / 2.0;
        }
    }
    let post = mind.post?;
    // A metre short of a corner there may be nothing to see, or a bush may hide
    // only half of it.
    let near = if mind.mark.is_some() && !post.unseen {
        2.0
    } else {
        1.0
    };
    if post.at.distance(here) > near {
        if mind.trek <= 0.0 {
            mind.post = None;
            return None;
        }
        return Some(Goal::Post(post.at));
    }
    // Whom nobody sees has no need to hide.
    if skill.cover
        && me.seen > 0.0
        && !post.unseen
        && loading > if mind.craft { 2.5 } else { 3.5 }
        && post.open > if mind.craft { 0.3 } else { 0.7 }
        && me.tank.stats.class != Class::Light
    {
        if let Some(spot) = moves::cover(mind, battle, i, nav) {
            mind.trek = loading + 8.0;
            return Some(Goal::Cover(spot));
        }
    }
    mind.hold = mind.dice.range(2.0, 4.0);
    Some(Goal::Wait)
}

/// On the march with no enemy in sight: from time to time a place that looks
/// far along the way ahead, and a while there for whoever comes. Who means to
/// stay `back` looks for a better one until nobody would see it there.
#[allow(clippy::too_many_arguments)]
pub(super) fn watch(
    mind: &mut Mind,
    battle: &Battle,
    i: usize,
    back: bool,
    skill: Skill,
    nav: &Nav,
    guess: &Guess,
    looks: &mut i32,
) -> Option<Goal> {
    let me = &battle.vehicles[i];
    let here = me.body.flat();
    // Out of sight to load, it goes back for the enemy it had.
    if let Some(post) = mind.post {
        if matches!(mind.goal, Goal::Cover(_))
            && me.guns[0].reload > 1.2 + post.at.distance(here) / 4.0
        {
            return Some(mind.goal);
        }
        if post.at.distance(here) > 1.0 && mind.trek > 0.0 {
            return Some(Goal::Post(post.at));
        }
        mind.post = None;
        mind.hold = 1.5;
        return Some(Goal::Wait);
    }
    if let Some(at) = mind.lookout {
        if here.distance(at) > 2.0 && mind.trek > 0.0 {
            return Some(Goal::Post(at));
        }
        mind.lookout = None;
        if here.distance(at) <= 2.0 {
            // The eyes of the team stay longer where they are not seen.
            let hidden = mind
                .last_seen
                .is_some_and(|e| !battle.exposed(me, here, e, me.view_range(), false));
            mind.hold = mind.hunch.map_or(1.0, |h| h.stay)
                * mind.dice.range(0.35, 0.65)
                * match me.tank.stats.class {
                    Class::Light if hidden => 14.0,
                    Class::Light => 3.0,
                    Class::Medium => 4.0,
                    Class::Heavy => 3.5,
                    Class::Td if hidden => 30.0,
                    Class::Td => 16.0,
                    Class::Spg => 25.0,
                };
            return Some(Goal::Wait);
        }
    }
    let begun = battle.ground.map.teams[me.team as usize]
        .base
        .pos
        .distance(here)
        > 110.0;
    let settled = mind
        .last_seen
        .is_some_and(|e| !battle.exposed(me, here, e, me.view_range(), false));
    let bound = match me.tank.stats.class {
        Class::Medium | Class::Heavy => BOUND * 2.0,
        _ => BOUND,
    };
    let again = back && !settled && mind.scout <= 0.0;
    if !begun || (mind.bound.distance(here) < bound && !again) || *looks <= 0 {
        return None;
    }
    let ahead = mind.route.iter().skip(mind.leg);
    let mut eyes: Vec<Vec3> = ahead
        .filter(|p| (70.0..260.0).contains(&p.distance(here)))
        .step_by(2)
        .take(5)
        .map(|p| above(&battle.ground, *p, 2.0))
        .collect();
    // Rather towards where somebody is likely than along the way.
    if mind.hunch.is_some_and(|h| h.look) {
        let spots = guess.spots(battle, me.team, here, [70.0, 260.0], 3);
        let likely = spots
            .iter()
            .filter(|s| s.0 > 0.15)
            .map(|s| above(&battle.ground, s.1, 2.0));
        eyes = likely.chain(eyes).take(5).collect();
    }
    if eyes.len() < 2 {
        return None;
    }
    *looks -= 1;
    mind.bound = here;
    mind.scout = 6.0;
    // Those who live by not being seen go farther for a bush.
    let far = match me.tank.stats.class {
        Class::Light | Class::Td | Class::Spg => 55.0,
        _ => 26.0,
    };
    let spots = scan(
        battle,
        me,
        nav,
        &mut mind.dice,
        skill.marks * 6,
        26.0,
        far,
        &eyes,
        me.view_range(),
        false,
    );
    let (_, at) = spots.into_iter().find(|s| s.0 < 1.9)?;
    // Turned to where they would come from.
    let from = above(&battle.ground, at, me.tank.shape.bounds.max.y);
    let seen = eyes.iter().find(|e| battle.ground.clear(from, **e));
    mind.last_seen = Some(*seen.unwrap_or(&eyes[0]));
    mind.lookout = Some(at);
    mind.trek = 5.0 + at.distance(here) / 2.0;
    Some(Goal::Post(at))
}

/// Whether the enemies known around are clearly more than the friends there.
pub(super) fn outnumbered(mind: &Mind, battle: &Battle, i: usize, guess: &Guess) -> bool {
    let (friends, enemies) = strength(battle, i);
    enemies > 0.0 && enemies + feared(mind, battle, i, guess) > 1.6 * friends
}

/// What the unseen enemies likely to be around count for besides those known.
pub(super) fn feared(mind: &Mind, battle: &Battle, i: usize, guess: &Guess) -> f32 {
    let me = &battle.vehicles[i];
    mind.hunch.map_or(0.0, |h| {
        h.fear * guess.around(battle, me.team, me.body.flat(), 230.0).1
    })
}

/// Metres within which friends count as being there.
pub(super) const BY: f32 = 110.0;

/// The health of the friends near a tank, with its own, and of the enemies known around.
pub(super) fn strength(battle: &Battle, i: usize) -> (f32, f32) {
    let me = &battle.vehicles[i];
    let sum = |mine: bool, reach: f32| -> f32 {
        let all = battle.vehicles.iter().enumerate();
        all.filter(|(k, v)| {
            v.alive()
                && (v.team == me.team) == mine
                && battle.known(*k, me.team)
                && v.body.pos.distance(me.body.pos) < reach
        })
        .map(|(_, v)| v.hp)
        .sum()
    };
    (sum(true, BY), sum(false, 230.0))
}
