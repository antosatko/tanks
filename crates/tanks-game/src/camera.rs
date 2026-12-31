//! The camera: behind the tank, or through the gun's sight.

use bevy::prelude::*;

use crate::{Screen, Step, aim::Aim, controls::Wishes, session::Battlefield, tanks::Tanks, world};

/// Fields of view in radians: outside, and the sight's steps.
const WIDE: f32 = 1.05;
const SIGHTS: [f32; 5] = [0.45, 0.24, 0.12, 0.06, 0.03];
const NEAREST: f32 = 6.0;
const FARTHEST: f32 = 24.0;

pub fn plugin(app: &mut App) {
    app.init_resource::<Rig>()
        .add_systems(OnEnter(Screen::Battle), enter)
        .add_systems(
            Update,
            follow.in_set(Step::Look).run_if(in_state(Screen::Battle)),
        );
}

#[derive(Component)]
pub struct Eye;

#[derive(Resource)]
pub struct Rig {
    pub yaw: f32,
    pub pitch: f32,
    away: f32,
    /// Which of [`SIGHTS`] it looks through.
    pub sight: Option<usize>,
    /// Which tank a spectator follows.
    pub watched: usize,
}

impl Default for Rig {
    fn default() -> Self {
        Self {
            yaw: 0.0,
            pitch: -0.18,
            away: 13.0,
            sight: None,
            watched: 0,
        }
    }
}

fn enter(
    field: Res<Battlefield>,
    mut rig: ResMut<Rig>,
    mut images: ResMut<Assets<Image>>,
    mut commands: Commands,
) {
    let team = field.team as usize;
    let spawn = field.ground.map.teams[team].spawns[0];
    *rig = Rig {
        yaw: spawn.yaw.to_radians(),
        watched: field.you.unwrap_or(0),
        ..default()
    };
    commands.spawn((
        Eye,
        world::camera(&field.ground.map.look),
        world::skylight(&field.ground.map.look, &mut images),
        Transform::default(),
        SpatialListener::new(0.4),
        DespawnOnExit(Screen::Battle),
    ));
}

#[allow(clippy::too_many_arguments)]
pub fn follow(
    wishes: Res<Wishes>,
    buttons: Res<ButtonInput<MouseButton>>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    aim: Res<Aim>,
    mut toggled: Local<bool>,
    mut rig: ResMut<Rig>,
    camera: Single<(&mut Transform, &mut Projection), With<Eye>>,
    args: Res<crate::args::Args>,
) {
    if let Some([x, z, up, yaw, pitch]) = args.views.get(args.taken) {
        let y = field.ground.height(Vec2::new(*x, *z)) + up;
        let turn = Quat::from_euler(EulerRot::YXZ, yaw.to_radians(), pitch.to_radians(), 0.0);
        *camera.into_inner().0 = Transform::from_xyz(*x, y, *z).with_rotation(turn);
        return;
    }
    let alive = |i: usize| tanks.list.get(i).is_some_and(|t| t.known && t.hp > 0);
    let own = field.you.filter(|i| alive(*i));
    let before = rig.sight.is_some();
    if own.is_none() {
        // Spectators go through their team with the mouse button.
        let n = tanks.list.len().max(1);
        let friend = |i: usize| alive(i) && field.seat(i).team == field.team;
        if buttons.just_pressed(MouseButton::Left) || !alive(rig.watched) {
            let next = (1..=n).map(|k| (rig.watched + k) % n).find(|i| friend(*i));
            rig.watched = next.unwrap_or(rig.watched);
        }
        rig.sight = None;
    } else {
        rig.watched = own.unwrap_or(0);
        if wishes.sniper != *toggled {
            rig.sight = if rig.sight.is_some() { None } else { Some(0) };
        }
        if wishes.wheel > 0.0 {
            rig.sight = match rig.sight {
                None if rig.away <= NEAREST => Some(0),
                Some(i) => Some((i + 1).min(SIGHTS.len() - 1)),
                None => None,
            };
        } else if wishes.wheel < 0.0 {
            rig.sight = match rig.sight {
                Some(0) | None => None,
                Some(i) => Some(i - 1),
            };
        }
    }
    *toggled = wishes.sniper;
    if rig.sight.is_none() {
        rig.away = (rig.away * (1.0 - wishes.wheel * 0.12)).clamp(NEAREST, FARTHEST);
    }

    let Some(tank) = tanks.list.get(rig.watched) else {
        return;
    };
    let (def, _) = &field.tanks[rig.watched];
    // The point the view turns about: every line of sight goes through it.
    let pivot = if rig.sight.is_some() {
        def.middle(
            |i| def.is_main(i),
            |i| tank.places.guns[i].translation.into(),
        )
    } else {
        tank.pose.body.pos + Vec3::Y * (def.shape.bounds.max.y + 1.9)
    };
    if rig.sight.is_some() != before && own.is_some() {
        // The other view starts from elsewhere, but looks at the same place.
        let to = aim.point - pivot;
        if to.length() > 4.0 {
            rig.yaw = (-to.x).atan2(-to.z);
            rig.pitch = to.y.atan2(Vec2::new(to.x, to.z).length());
        }
    }

    let fov = rig.sight.map_or(WIDE, |i| SIGHTS[i]);
    // The same motion of the hand moves the picture alike at any zoom.
    let speed = 0.0022 * fov / WIDE;
    rig.yaw = tanks_sim::geom::wrap(rig.yaw - wishes.look.x * speed);
    rig.pitch = (rig.pitch - wishes.look.y * speed).clamp(-1.1, 0.6);

    let (mut place, mut lens) = camera.into_inner();
    if let Projection::Perspective(p) = &mut *lens
        && p.fov != fov
    {
        p.fov = fov;
    }
    let turn = Quat::from_euler(EulerRot::YXZ, rig.yaw, rig.pitch, 0.0);
    if rig.sight.is_some() {
        // From where the shell will leave the gun once it points there: what is seen can be
        // hit, and the view does not swing along while the turret still turns.
        let out = turn * def.middle(|i| def.is_main(i), |i| def.shape.guns[i].muzzle);
        let long = out.length().max(0.01);
        // A barrel in a wall does not look through it.
        let free = field.ground.ray(pivot, out / long, long + 0.2);
        let out = free.map_or(out, |m| out / long * (m.distance - 0.2).max(0.0));
        *place = Transform::from_translation(pivot + out).with_rotation(turn);
        return;
    }
    let back = turn * Vec3::Z;
    let free = field.ground.ray(pivot, back, rig.away + 0.5);
    let away = free.map_or(rig.away, |m| (m.distance - 0.5).max(1.0));
    *place = Transform::from_translation(pivot + back * away).with_rotation(turn);
}
