//! Where the player points, where the gun points, and whether a shot there
//! would go through.

use bevy::prelude::*;
use tanks_core::ShellKind;
use tanks_sim::{
    armor::{self, Thing, Verdict},
    gunnery,
};

use crate::{
    Screen, Step,
    camera::{Eye, Rig},
    session::Battlefield,
    tanks::Tanks,
};

const FAR: f32 = 900.0;

pub fn plugin(app: &mut App) {
    app.init_resource::<Aim>()
        .add_systems(Update, take.in_set(Step::Look).after(crate::camera::follow))
        .add_systems(
            Update,
            draw.in_set(Step::Show).run_if(in_state(Screen::Battle)),
        )
        .add_systems(OnExit(Screen::Battle), |mut aim: ResMut<Aim>| {
            *aim = default()
        });
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Chance {
    /// Nothing to pierce there.
    #[default]
    None,
    Good,
    Even,
    Poor,
}

#[derive(Resource, Default)]
pub struct Aim {
    /// What the middle of the screen shows.
    pub point: Vec3,
    /// Which enemy that is.
    pub enemy: Option<usize>,
    /// Where the gun would hit now, and how wide its shots scatter there.
    pub gun: Vec3,
    pub radius: f32,
    /// The way there, from the muzzle.
    pub path: Vec<Vec3>,
    /// Whether something nearer than the aimed place stops the shell.
    pub blocked: bool,
    pub chance: Chance,
    pub distance: f32,
}

/// How far along `way` a shell of the player's meets something.
pub fn meets(field: &Battlefield, tanks: &Tanks, from: Vec3, way: Vec3) -> Option<f32> {
    let long = way.length();
    let dir = way / long.max(1e-3);
    let mut nearest = field.ground.ray(from, dir, long).map(|m| m.distance);
    for (i, t) in tanks.list.iter().enumerate() {
        let to = t.pose.body.pos - from;
        let reach = nearest.unwrap_or(long);
        if t.known
            && Some(i) != field.you
            && (to - dir * to.dot(dir).clamp(0.0, reach)).length() < 9.0
            && let Some(m) = field.tanks[i].1.trace(&t.places, from, dir, reach).first()
        {
            nearest = Some(m.distance);
        }
    }
    nearest
}

/// Draws the way the shell would take.
fn draw(
    aim: Res<Aim>,
    rig: Res<Rig>,
    tanks: Res<Tanks>,
    field: Res<Battlefield>,
    mut lines: Gizmos,
) {
    if field.over.is_some() || !field.you.is_some_and(|i| tanks.list[i].hp > 0) {
        return;
    }
    let color = |chance| match chance {
        Chance::None => LinearRgba::new(1.0, 1.0, 1.0, 0.55),
        Chance::Good => LinearRgba::new(0.2, 1.0, 0.25, 0.65),
        Chance::Even => LinearRgba::new(1.0, 0.7, 0.1, 0.65),
        Chance::Poor => LinearRgba::new(1.0, 0.15, 0.1, 0.65),
    };
    // Through the sight, the first metres would lie across the picture.
    let from = if rig.sight.is_some() { 12.0 } else { 0.0 };
    let Some(muzzle) = aim.path.first() else {
        return;
    };
    let color = color(aim.chance);
    let far = aim.path.iter().filter(|p| p.distance(*muzzle) >= from);
    lines.linestrip(far.copied(), color);
}

fn take(
    field: Option<Res<Battlefield>>,
    tanks: Res<Tanks>,
    eye: Query<&Transform, With<Eye>>,
    mut aim: ResMut<Aim>,
) {
    let (Some(field), Ok(eye)) = (field, eye.single()) else {
        return;
    };
    let (from, dir) = (eye.translation, *eye.forward());
    let own = field
        .you
        .and_then(|i| tanks.list.get(i))
        .filter(|t| t.hp > 0);

    // Nothing nearer than the own tank may catch the aim from behind it.
    let skip = own.map_or(0.0, |t| (t.pose.body.pos - from).dot(dir).max(0.0));
    let start = from + dir * skip;
    let wall = field.ground.ray(start, dir, FAR).map(|m| m.distance);
    let mut reach = wall.unwrap_or(FAR);
    aim.enemy = None;
    for (i, tank) in tanks.list.iter().enumerate() {
        if Some(i) == field.you || !tank.known {
            continue;
        }
        let to = tank.pose.body.pos - start;
        let along = to.dot(dir);
        if along < 0.0 || along > reach + 8.0 || (to - dir * along).length() > 9.0 {
            continue;
        }
        let met = field.tanks[i].1.trace(&tank.places, start, dir, reach);
        if let Some(m) = met.iter().find(|m| matches!(m.what, Thing::Plate { .. })) {
            reach = m.distance;
            aim.enemy = (tank.hp > 0 && field.seat(i).team != field.team).then_some(i);
        }
    }
    aim.point = start + dir * reach;
    aim.distance = skip + reach;

    aim.blocked = false;
    let (Some(own), Some(you)) = (own, field.you) else {
        aim.path.clear();
        aim.chance = Chance::None;
        return;
    };
    let def = &field.tanks[you].0;
    let gun = &def.shape.guns[0];
    let shells = &def.stats.guns[0].shells;
    let shell = &shells[(own.shell as usize).min(shells.len() - 1)];

    // Follows a shell from the muzzle to where it lands.
    // Of several main guns, the middle between them.
    let main = |i: usize| def.is_main(i);
    let places = &own.places.guns;
    let mut pos = def.middle(main, |i| {
        places[i].transform_point3(def.shape.guns[i].muzzle)
    });
    let ahead = def.middle(main, |i| places[i].transform_vector3(Vec3::NEG_Z));
    let mut vel = ahead.normalize() * shell.velocity;
    let muzzle = pos;
    aim.path.clear();
    aim.path.push(pos);
    let gap = muzzle.distance(aim.point);
    for _ in 0..120 {
        let before = pos;
        let way = gunnery::fly(&mut pos, &mut vel, 0.03);
        let long = way.length();
        if let Some(distance) = meets(&field, &tanks, before, way) {
            pos = before + way / long * distance;
            break;
        }
        // Over an enemy the ring lies on the enemy, not on what is behind.
        let flown = muzzle.distance(pos);
        if shell.kind == ShellKind::Flame && flown > gunnery::FLAME {
            break;
        }
        if aim.enemy.is_some() && flown > gap {
            pos -= way * ((flown - gap) / long).clamp(0.0, 1.0);
            break;
        }
        aim.path.push(pos);
    }
    aim.path.push(pos);
    aim.gun = pos;
    // Only once the gun has turned there does it say anything.
    let (there, here) = (aim.point - muzzle, pos - muzzle);
    let level = |v: Vec3| Vec2::new(v.x, v.z).normalize_or_zero();
    aim.blocked =
        level(there).dot(level(here)) > 0.9998 && here.length() < there.length() * 0.95 - 3.0;
    aim.radius = own.spread / 100.0 * muzzle.distance(pos);

    aim.chance = Chance::None;
    if let Some(i) = aim.enemy {
        let pivot: Vec3 = own.places.guns[0].translation.into();
        let dir = (aim.point - pivot).normalize();
        let distance = pivot.distance(aim.point);
        let met = field.tanks[i]
            .1
            .trace(&tanks.list[i].places, pivot, dir, distance + 12.0);
        let pen = armor::pen_at(shell, distance);
        let out = armor::resolve(&met, dir, shell.kind, gun.caliber, pen);
        let share = pen / out.armor.max(1.0);
        aim.chance = match out.verdict {
            Verdict::Missed => Chance::None,
            Verdict::Bounced => Chance::Poor,
            _ if shell.kind == ShellKind::Flame && distance > gunnery::FLAME => Chance::Poor,
            _ if share > 1.12 => Chance::Good,
            _ if share > 0.88 => Chance::Even,
            _ => Chance::Poor,
        };
    }
}
