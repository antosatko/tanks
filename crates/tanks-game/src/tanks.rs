//! The tanks on screen: the player's own, driven ahead of the server, and all
//! others a little behind it, gliding between snapshots.

use std::collections::VecDeque;

use bevy::{
    gltf::GltfAssetLabel,
    math::Affine3A,
    prelude::*,
    world_serialization::{WorldAssetRoot, WorldInstanceReady},
};
use tanks_core::ModuleKind;
use tanks_net::{Own, Pose};
use tanks_sim::{
    RATE,
    armor::Places,
    drive::{self, Body},
    geom::wrap,
    vehicle::Shape,
};

use crate::{
    Screen, Step,
    controls::Wishes,
    mine::Mine,
    session::{Arrived, Battlefield, Session},
};

/// Steps the others are shown behind the newest snapshot: over a network, and
/// when the server runs on this computer.
const BEHIND: [f32; 2] = [2.5, 1.4];

pub fn plugin(app: &mut App) {
    app.init_resource::<Tanks>()
        .init_resource::<Mine>()
        .add_systems(OnEnter(Screen::Battle), spawn)
        .add_systems(
            Update,
            (take, glide, place)
                .chain()
                .in_set(Step::Place)
                .run_if(in_state(Screen::Battle)),
        );
}

/// What is known of a tank.
#[derive(Clone)]
pub struct Seen {
    /// Whether it may be shown: friends, wrecks and spotted enemies.
    pub known: bool,
    pub hp: u16,
    pub burning: bool,
    /// Whether the enemy sees it.
    pub spotted: bool,
    pub pose: Pose,
    pub places: Places,
    /// Of the main gun; only told for the own tank.
    pub shell: u8,
    pub spread: f32,
    past: VecDeque<(u32, Pose)>,
}

#[derive(Resource, Default)]
pub struct Tanks {
    pub list: Vec<Seen>,
    /// The own tank's guns and modules.
    pub own: Option<Own>,
    newest: u32,
    /// The moment being shown, in the server's steps.
    shown: f32,
}

fn between(a: &Body, b: &Body, t: f32) -> Body {
    Body {
        pos: a.pos.lerp(b.pos, t),
        yaw: a.yaw + wrap(b.yaw - a.yaw) * t,
        speed: a.speed.lerp(b.speed, t),
        spin: a.spin.lerp(b.spin, t),
        up: a.up.lerp(b.up, t).normalize(),
        rise: b.rise,
    }
}

/// The root of a tank's model, by its seat.
#[derive(Component)]
pub struct Model(pub usize);

#[derive(Component)]
struct Part {
    seat: usize,
    kind: PartKind,
    rest: Transform,
}

enum PartKind {
    Turret(usize),
    Gun(usize),
    /// Side, -1 left, and radius.
    Wheel(f32, f32),
    /// The same of a wheel on a tyre, and how far ahead of the middle it stands.
    Tyre(f32, f32, f32),
}

/// Metres behind the middle about which a car with wheels turns.
const STEERS: f32 = 1.5;

/// A belt whose texture runs along with it.
#[derive(Component)]
struct Belt {
    seat: usize,
    side: f32,
    material: Handle<StandardMaterial>,
}

/// How far each track has run, in metres: left, right.
#[derive(Component, Default)]
struct Run([f32; 2]);

#[derive(Component)]
struct Burnt;

fn spawn(
    field: Res<Battlefield>,
    server: Res<AssetServer>,
    mut tanks: ResMut<Tanks>,
    mut mine: ResMut<Mine>,
    mut commands: Commands,
) {
    *mine = default();
    *tanks = default();
    for (i, (tank, _)) in field.tanks.iter().enumerate() {
        let far = Vec2::splat(-9999.0);
        let body = Body::new(&field.ground, tank, far, 0.0);
        let pose = Pose {
            body,
            turrets: tank.shape.turrets.iter().map(|t| t.rest()).collect(),
            guns: vec![(0.0, 0.0); tank.shape.guns.len()],
        };
        tanks.list.push(Seen {
            known: false,
            hp: tank.stats.hp as u16,
            burning: false,
            spotted: false,
            places: drive::places(tank, body.frame(), &pose.turrets, &pose.guns),
            pose,
            shell: 0,
            spread: 0.0,
            past: VecDeque::new(),
        });
        let path = format!("tanks/{}.glb", tank.shape.id);
        commands
            .spawn((
                Model(i),
                Run::default(),
                WorldAssetRoot(server.load(GltfAssetLabel::Scene(0).from_asset(path))),
                Transform::default(),
                Visibility::Hidden,
                DespawnOnExit(Screen::Battle),
            ))
            .observe(fit);
    }
}

/// Finds a model's moving parts by name once it has loaded.
fn fit(
    ready: On<WorldInstanceReady>,
    field: Res<Battlefield>,
    models: Query<&Model>,
    children: Query<&Children>,
    names: Query<(&Name, &Transform)>,
    mut painted: Query<&mut MeshMaterial3d<StandardMaterial>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut commands: Commands,
) {
    let Ok(Model(seat)) = models.get(ready.entity) else {
        return;
    };
    let wheeled = field.tanks[*seat].0.shape.tracks.wheeled();
    for part in children.iter_descendants(ready.entity) {
        let Ok((name, rest)) = names.get(part) else {
            continue;
        };
        let words: Vec<&str> = name.split('-').collect();
        let side = |s: &str| if s == "l" { -1.0 } else { 1.0 };
        let kind = match words[..] {
            ["turret", n] => n.parse().ok().map(PartKind::Turret),
            ["gun", n] => n.parse().ok().map(PartKind::Gun),
            // Wheels stand on the ground or on the belt: any radius near the
            // real one looks right, and the height of the axle bounds it.
            ["wheel", s, _] => {
                let radius = rest.translation.y;
                Some(if wheeled {
                    PartKind::Tyre(side(s), radius.max(0.2), -rest.translation.z)
                } else {
                    PartKind::Wheel(side(s), radius.clamp(0.15, 0.45))
                })
            }
            ["track", s] => {
                for mesh in children.iter_descendants(part).chain([part]) {
                    if let Ok(mut worn) = painted.get_mut(mesh)
                        && let Some(own) = materials.get(&worn.0).cloned()
                    {
                        // Its own copy, as every belt runs at its own speed.
                        let material = materials.add(own);
                        worn.0 = material.clone();
                        commands.entity(mesh).insert(Belt {
                            seat: *seat,
                            side: side(s),
                            material,
                        });
                    }
                }
                None
            }
            _ => None,
        };
        if let Some(kind) = kind {
            commands.entity(part).insert(Part {
                seat: *seat,
                kind,
                rest: *rest,
            });
        }
    }
}

/// Files the snapshots that have arrived.
fn take(
    mut arrived: MessageReader<Arrived>,
    field: Res<Battlefield>,
    mut tanks: ResMut<Tanks>,
    mut mine: ResMut<Mine>,
) {
    for Arrived(snapshot) in arrived.read() {
        if snapshot.tick <= tanks.newest {
            continue;
        }
        tanks.newest = snapshot.tick;
        for t in &mut tanks.list {
            t.known = false;
        }
        for state in &snapshot.tanks {
            let Some(t) = tanks.list.get_mut(state.tank as usize) else {
                continue;
            };
            // Anything older belongs to where it was last seen.
            if t.past.back().is_some_and(|p| p.0 + RATE < snapshot.tick) {
                t.past.clear();
            }
            (t.known, t.hp, t.burning, t.spotted) = (true, state.hp, state.burning, state.seen);
            t.past.push_back((snapshot.tick, state.pose()));
            if t.past.len() > 30 {
                t.past.pop_front();
            }
        }
        if let Some(own) = &snapshot.you {
            let hp = tanks.list.get(own.tank as usize).map_or(0, |t| t.hp);
            mine.correct(own, hp, snapshot.number, &field);
        }
        tanks.own = snapshot.you.clone();
    }
}

/// The own tank's modules, matched to the shapes the server sent.
pub fn modules(field: &Battlefield, own: &Own) -> Vec<(ModuleKind, Shape)> {
    let stats = &field.tanks[own.tank as usize].0.stats;
    let has = ModuleKind::ALL
        .into_iter()
        .filter(|k| stats.modules.contains_key(k));
    has.zip(own.modules.iter().copied()).collect()
}

/// Works out where every tank is at the moment shown.
fn glide(
    time: Res<Time>,
    fixed: Res<Time<Fixed>>,
    field: Res<Battlefield>,
    wishes: Res<Wishes>,
    session: Res<Session>,
    mut tanks: ResMut<Tanks>,
    mut mine: ResMut<Mine>,
) {
    let dt = time.delta_secs();

    let tanks = &mut *tanks;
    let goal = tanks.newest as f32 - BEHIND[usize::from(session.hosting())];
    tanks.shown += dt * RATE as f32;
    let off = goal - tanks.shown;
    // Follows the server's clock gently, and jumps only when it is far off.
    tanks.shown += if off.abs() > 15.0 {
        off
    } else {
        off * (dt * 3.0).min(1.0)
    };
    let shown = tanks.shown;

    for (i, t) in tanks.list.iter_mut().enumerate() {
        let own = Some(i) == field.you && t.hp > 0;
        while t.past.len() > 2 && (t.past[1].0 as f32) < shown {
            t.past.pop_front();
        }
        let Some((_, first)) = t.past.front() else {
            continue;
        };
        let mut pose = first.clone();
        if let Some((late, next)) = t.past.get(1) {
            let early = t.past[0].0;
            let share = ((shown - early as f32) / (late - early) as f32).clamp(0.0, 1.0);
            pose.body = between(&pose.body, &next.body, share);
            turn(&mut pose, next, share);
        }
        if own && let Some(v) = mine.now(&wishes.input, fixed.overstep().as_secs_f32(), dt, &field)
        {
            pose.body = v.body;
            pose.guns = v.guns.iter().map(|g| (g.yaw, g.pitch)).collect();
            (t.shell, t.spread) = (v.guns[0].shell, v.spread(0));
            tanks.own = Some(Own::new(i, &v));
            pose.turrets = v.turrets;
        }
        t.places = drive::places(
            &field.tanks[i].0,
            pose.body.frame(),
            &pose.turrets,
            &pose.guns,
        );
        t.pose = pose;
    }
}

fn turn(pose: &mut Pose, to: &Pose, share: f32) {
    for (a, b) in pose.turrets.iter_mut().zip(&to.turrets) {
        *a += wrap(b - *a) * share;
    }
    for (a, b) in pose.guns.iter_mut().zip(&to.guns) {
        a.0 += wrap(b.0 - a.0) * share;
        a.1 += (b.1 - a.1) * share;
    }
}

#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn place(
    time: Res<Time>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    rig: Res<crate::camera::Rig>,
    mut models: Query<(
        Entity,
        &Model,
        &mut Transform,
        &mut Visibility,
        &mut Run,
        Has<Burnt>,
    )>,
    mut parts: Query<(&Part, &mut Transform), Without<Model>>,
    belts: Query<&Belt>,
    children: Query<&Children>,
    mut painted: Query<&mut MeshMaterial3d<StandardMaterial>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut commands: Commands,
) {
    let mut runs = vec![[0.0; 2]; tanks.list.len()];
    for (entity, Model(seat), mut at, mut visible, mut run, burnt) in &mut models {
        let t = &tanks.list[*seat];
        // Through the sight, the own tank would only be in the way.
        let inside = rig.sight.is_some() && Some(*seat) == field.you && t.hp > 0;
        let show = if t.known && !inside {
            Visibility::Visible
        } else {
            Visibility::Hidden
        };
        visible.set_if_neq(show);
        *at = transform(&t.places.hull);
        let half = field.tanks[*seat].0.shape.tracks.gauge / 2.0;
        let body = &t.pose.body;
        for (i, side) in [-1.0, 1.0].into_iter().enumerate() {
            run.0[i] += (body.speed + body.spin * half * side) * time.delta_secs();
        }
        runs[*seat] = run.0;
        if t.hp == 0 && t.known && !burnt {
            commands.entity(entity).insert(Burnt);
            char(entity, &children, &mut painted, &mut materials);
        }
    }
    for (part, mut at) in &mut parts {
        let pose = &tanks.list[part.seat].pose;
        let rotation = match part.kind {
            PartKind::Turret(i) => {
                Quat::from_rotation_y(pose.turrets.get(i).copied().unwrap_or(0.0))
            }
            PartKind::Gun(i) => {
                let (yaw, pitch) = pose.guns.get(i).copied().unwrap_or_default();
                Quat::from_euler(EulerRot::YXZ, yaw, pitch, 0.0)
            }
            PartKind::Wheel(side, radius) => {
                Quat::from_rotation_x(-runs[part.seat][usize::from(side > 0.0)] / radius)
            }
            PartKind::Tyre(side, radius, ahead) => {
                let roll =
                    Quat::from_rotation_x(-runs[part.seat][usize::from(side > 0.0)] / radius);
                // The axles in front steer, each as far as its way round asks for.
                let body = &pose.body;
                let bend = if body.speed.abs() > 0.3 {
                    body.spin / body.speed
                } else {
                    0.0
                };
                let steer = if ahead > 0.0 {
                    ((ahead + STEERS) * bend).atan().clamp(-0.6, 0.6)
                } else {
                    0.0
                };
                Quat::from_rotation_y(steer) * roll
            }
        };
        at.rotation = part.rest.rotation * rotation;
    }
    for belt in &belts {
        if !tanks.list[belt.seat].known || tanks.list[belt.seat].pose.body.speed == 0.0 {
            continue;
        }
        if let Some(mut material) = materials.get_mut(&belt.material) {
            let run = runs[belt.seat][usize::from(belt.side > 0.0)];
            material.uv_transform.translation.x = run.rem_euclid(1.0);
        }
    }
}

/// Paints a wreck black.
fn char(
    model: Entity,
    children: &Query<&Children>,
    painted: &mut Query<&mut MeshMaterial3d<StandardMaterial>>,
    materials: &mut Assets<StandardMaterial>,
) {
    for part in children.iter_descendants(model) {
        let Ok(mut worn) = painted.get_mut(part) else {
            continue;
        };
        let Some(mut black) = materials.get(&worn.0).cloned() else {
            continue;
        };
        black.base_color = Color::srgb(0.1, 0.09, 0.085);
        black.perceptual_roughness = 1.0;
        black.metallic = 0.0;
        worn.0 = materials.add(black);
    }
}

pub fn transform(place: &Affine3A) -> Transform {
    let (scale, rotation, translation) = place.to_scale_rotation_translation();
    Transform {
        translation,
        rotation,
        scale,
    }
}
