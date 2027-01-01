//! The tank on show in the garage, and the camera that draws it together with the
//! panels.

use std::sync::Arc;

use bevy::{
    gltf::GltfAssetLabel,
    light::CascadeShadowConfigBuilder,
    math::Affine3A,
    prelude::*,
    render::view::Tonemapping,
    world_serialization::{WorldAssetRoot, WorldInstanceReady},
};
use tanks_core::Tank;
use tanks_sim::{armor::Places, drive};

use super::{
    Garage,
    views::{self, Round, Stage, Struck, View},
};
use crate::{
    Screen, account::Account, paint::Coat, rings::Rings, session::Session, setups::Setups,
    ui::saved::Saved,
};

const BACKDROP: Color = Color::srgb(0.13, 0.137, 0.125);
const FOV: f32 = 0.6;

pub fn plugin(app: &mut App) {
    app.init_resource::<Stand>()
        .init_resource::<Shown>()
        .add_systems(OnEnter(Screen::Menu), build)
        .add_systems(OnEnter(Screen::Lobby), build)
        .add_systems(OnEnter(Screen::Battle), clear)
        .add_systems(
            Update,
            (follow, show, dress, turn, reveal, look)
                .chain()
                .run_if(not(in_state(Screen::Battle))),
        )
        .add_observer(drag)
        .add_observer(zoom)
        .add_plugins(views::plugin);
}

/// The free part of the garage, where the pointer moves the tank.
#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Pad;

/// Everything here that a battle has no use for.
#[derive(Component)]
pub(super) struct Prop;

#[derive(Component)]
pub(super) struct Eye;

/// A model on show, or one that has yet to load.
#[derive(Component)]
struct Exhibit {
    tank: String,
    loaded: bool,
}

/// A part of it that turns, as it stands in the file.
#[derive(Component)]
struct Part {
    of: Entity,
    kind: PartKind,
    rest: Quat,
}

enum PartKind {
    Turret(usize),
    Gun(usize),
}

/// The tank on show, and how it stands. Its model may still be loading.
#[derive(Resource, Default)]
pub(super) struct Shown {
    wanted: Option<Wanted>,
    pub tank: Option<Arc<Tank>>,
    pub struck: Option<Struck>,
    pub turrets: Vec<f32>,
    pub guns: Vec<(f32, f32)>,
    pub places: Places,
    /// Goes up with every change.
    pub count: u32,
}

/// What `Shown` was made from.
#[derive(Clone, PartialEq)]
struct Wanted {
    tank: String,
    upgrades: Vec<String>,
    struck: Option<Struck>,
}

/// How the tank is looked at.
#[derive(Resource)]
pub(super) struct Stand {
    yaw: f32,
    pitch: f32,
    zoom: f32,
    /// Seconds since the player last turned it.
    rest: f32,
}

impl Default for Stand {
    fn default() -> Self {
        Self {
            yaw: 0.65,
            pitch: 0.2,
            zoom: 1.0,
            rest: 9.0,
        }
    }
}

fn build(
    eyes: Query<(), With<Eye>>,
    mut shown: ResMut<Shown>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut commands: Commands,
) {
    if !eyes.is_empty() {
        return;
    }
    shown.wanted = None;
    commands.spawn((
        Eye,
        Prop,
        Camera3d::default(),
        Camera {
            clear_color: ClearColorConfig::Custom(BACKDROP),
            ..default()
        },
        Projection::Perspective(PerspectiveProjection {
            fov: FOV,
            ..default()
        }),
        Msaa::Sample4,
        // The floor has no edge: it fades into what is behind it.
        DistanceFog {
            color: BACKDROP,
            falloff: FogFalloff::Linear {
                start: 18.0,
                end: 60.0,
            },
            ..default()
        },
    ));
    commands.spawn((
        Prop,
        Mesh3d(meshes.add(Circle::new(90.0))),
        MeshMaterial3d(materials.add(StandardMaterial {
            base_color: Color::srgb(0.07, 0.072, 0.066),
            perceptual_roughness: 0.9,
            ..default()
        })),
        Transform::from_rotation(Quat::from_rotation_x(-std::f32::consts::FRAC_PI_2)),
    ));
}

fn clear(props: Query<Entity, With<Prop>>, mut commands: Commands) {
    for prop in &props {
        commands.entity(prop).despawn();
    }
}

/// Goes over to the armour when a strike is to be seen, and back after it.
fn follow(
    mut stage: ResMut<Stage>,
    mut stand: ResMut<Stand>,
    mut before: Local<Option<View>>,
    mut last: Local<Option<Struck>>,
) {
    if *last == stage.struck {
        return;
    }
    last.clone_from(&stage.struck);
    match &*last {
        Some(struck) => {
            if before.is_none() {
                *before = Some(stage.view);
                stage.view = View::Armour;
            }
            *stand = Stand::facing(struck.way);
        }
        None => {
            stage.view = before.take().unwrap_or_default();
            *stand = default();
        }
    }
}

impl Stand {
    /// From where a shell came, but a little aside and above, to see it from the side.
    fn facing(way: Vec3) -> Self {
        let way = way.normalize_or(Vec3::NEG_Z);
        Self {
            yaw: (-way.x).atan2(-way.z) - std::f32::consts::PI + 0.5,
            pitch: ((-way.y).asin() + 0.16).clamp(0.05, 1.1),
            zoom: 0.85,
            ..default()
        }
    }

    fn turn(&self) -> Quat {
        let yaw = self.yaw + std::f32::consts::PI;
        Quat::from_euler(EulerRot::YXZ, yaw, -self.pitch, 0.0)
    }
}

/// Puts the wanted tank on show. The last one stays until the next has loaded.
#[allow(clippy::too_many_arguments)]
fn show(
    garage: Res<Garage>,
    saved: Res<Saved>,
    session: Res<Session>,
    setups: Res<Setups>,
    account: Res<Account>,
    server: Res<AssetServer>,
    lights: Query<(), With<DirectionalLight>>,
    exhibits: Query<&Exhibit>,
    mut stage: ResMut<Stage>,
    mut shown: ResMut<Shown>,
    mut commands: Commands,
) {
    if lights.is_empty() {
        light(&mut commands);
    }
    let Some(files) = &session.files else { return };
    let struck = stage.struck.clone();
    let struck = struck.as_ref().filter(|s| files.tank(&s.tank).is_some());
    let any = files
        .tanks
        .get(files.tanks.len() * 2 / 3)
        .map(|t| &t.shape.id);
    let last = Some(&saved.tank).filter(|id| files.tank(id).is_some());
    let own = garage.viewed.as_ref().or(last).or(any);
    let Some(id) = struck.map(|s| &s.tank).or(own) else {
        return;
    };
    let wanted = Wanted {
        tank: id.clone(),
        upgrades: struck.map_or_else(
            || account.allowed(id, setups.of(id)).upgrades,
            |s| s.upgrades.clone(),
        ),
        struck: struck.cloned(),
    };
    if shown.wanted.as_ref() == Some(&wanted) {
        return;
    }
    let Some(tank) = files.tank(id) else { return };
    let tank = files.equip(tank, &wanted.upgrades);
    // Only another tank or another strike changes the shell one has chosen.
    let same = |w: &Wanted| w.tank == wanted.tank && w.struck == wanted.struck;
    if !shown.wanted.as_ref().is_some_and(same) {
        stage.own = Round::of(&tank);
        let first = stage.own.first().copied().unwrap_or_default();
        stage.shell = struck.map_or(first, |s| Round {
            kind: s.kind,
            pen: s.pen,
            caliber: s.caliber,
        });
    }
    let shape = &tank.shape;
    let (turrets, guns) = match &wanted.struck {
        Some(s) => (s.turrets.clone(), s.guns.clone()),
        None => (
            shape.turrets.iter().map(|t| t.rest()).collect(),
            vec![(0.0, 0.0); shape.guns.len()],
        ),
    };
    *shown = Shown {
        places: drive::places(&tank, Affine3A::IDENTITY, &turrets, &guns),
        count: shown.count.wrapping_add(1),
        struck: wanted.struck.clone(),
        tank: Some(tank),
        wanted: Some(wanted),
        turrets,
        guns,
    };
    let id = &shown.wanted.as_ref().unwrap().tank;
    if exhibits.iter().any(|e| e.tank == *id) {
        return;
    }
    let path = format!("tanks/{id}.glb");
    commands
        .spawn((
            Prop,
            Exhibit {
                tank: id.clone(),
                loaded: false,
            },
            Coat::default(),
            Rings::default(),
            WorldAssetRoot(server.load(GltfAssetLabel::Scene(0).from_asset(path))),
            Visibility::Hidden,
        ))
        .observe(arrive);
}

/// Paints the tank on show as the player designs it, or as it was in the battle.
fn dress(
    setups: Res<Setups>,
    account: Res<Account>,
    shown: Res<Shown>,
    mut exhibits: Query<(Ref<Exhibit>, &mut Coat, &mut Rings)>,
) {
    for (exhibit, mut coat, mut rings) in &mut exhibits {
        let new = exhibit.is_added() || shown.is_changed();
        if !(new || setups.is_changed() || account.is_changed()) {
            continue;
        }
        let struck = (shown.struck.as_ref()).filter(|s| s.tank == exhibit.tank);
        let (look, marks) = match struck {
            Some(s) => (s.look.clone(), 0),
            None => {
                let setup = account.allowed(&exhibit.tank, setups.of(&exhibit.tank));
                (setup.look, setup.marks)
            }
        };
        coat.set_if_neq(Coat(look));
        rings.set_if_neq(Rings(marks));
    }
}

/// Finds the parts that turn once a model has loaded.
fn arrive(
    ready: On<WorldInstanceReady>,
    mut exhibits: Query<&mut Exhibit>,
    children: Query<&Children>,
    names: Query<(&Name, &Transform)>,
    mut commands: Commands,
) {
    let Ok(mut exhibit) = exhibits.get_mut(ready.entity) else {
        return;
    };
    exhibit.loaded = true;
    for part in children.iter_descendants(ready.entity) {
        let Ok((name, rest)) = names.get(part) else {
            continue;
        };
        let number = |kind: &str| name.strip_prefix(kind)?.parse().ok();
        let turret = number("turret-").map(PartKind::Turret);
        if let Some(kind) = turret.or(number("gun-").map(PartKind::Gun)) {
            commands.entity(part).insert(Part {
                of: ready.entity,
                kind,
                rest: rest.rotation,
            });
        }
    }
}

/// Turns turrets and guns as they stand, as in a battle.
fn turn(
    shown: Res<Shown>,
    exhibits: Query<&Exhibit>,
    mut parts: Query<(Ref<Part>, &mut Transform)>,
) {
    let wanted = shown.wanted.as_ref().map(|w| &w.tank);
    for (part, mut place) in &mut parts {
        let there = exhibits.get(part.of).is_ok_and(|e| Some(&e.tank) == wanted);
        if !(there && (shown.is_changed() || part.is_added())) {
            continue;
        }
        let turned = match part.kind {
            PartKind::Turret(i) => {
                Quat::from_rotation_y(shown.turrets.get(i).copied().unwrap_or_default())
            }
            PartKind::Gun(i) => {
                let (yaw, pitch) = shown.guns.get(i).copied().unwrap_or_default();
                Quat::from_euler(EulerRot::YXZ, yaw, pitch, 0.0)
            }
        };
        place.rotation = part.rest * turned;
    }
}

/// Shows the model that is wanted, or the last one until that has loaded; none where
/// the armour stands in its place.
fn reveal(
    stage: Res<Stage>,
    shown: Res<Shown>,
    mut exhibits: Query<(Entity, &Exhibit, &mut Visibility)>,
    mut eye: Query<&mut Tonemapping, With<Eye>>,
    mut commands: Commands,
) {
    let wanted = shown.wanted.as_ref().map(|w| &w.tank);
    let there = (exhibits.iter()).any(|(_, e, _)| e.loaded && Some(&e.tank) == wanted);
    let painted = stage.view == View::Classic;
    for (entity, exhibit, mut visible) in &mut exhibits {
        let own = Some(&exhibit.tank) == wanted;
        // One that loads too late is not wanted any more.
        if !own && (there || !exhibit.loaded) {
            commands.entity(entity).despawn();
            continue;
        }
        visible.set_if_neq(if painted && exhibit.loaded {
            Visibility::Visible
        } else {
            Visibility::Hidden
        });
    }
    // The colours of the armour are to be those of their legend.
    for mut tones in &mut eye {
        tones.set_if_neq(if painted {
            Tonemapping::default()
        } else {
            Tonemapping::None
        });
    }
}

fn light(commands: &mut Commands) {
    let from =
        |x: f32, y: f32, z: f32| Transform::from_xyz(x, y, z).looking_at(Vec3::ZERO, Vec3::Y);
    commands.spawn((
        Prop,
        DirectionalLight {
            illuminance: 9_000.0,
            color: Color::srgb(1.0, 0.95, 0.87),
            shadow_maps_enabled: true,
            ..default()
        },
        CascadeShadowConfigBuilder {
            num_cascades: 1,
            maximum_distance: 45.0,
            ..default()
        }
        .build(),
        from(-6.0, 9.0, -7.0),
    ));
    // From behind, to lift the edges off the background.
    commands.spawn((
        Prop,
        DirectionalLight {
            illuminance: 4_500.0,
            color: Color::srgb(0.75, 0.85, 1.0),
            ..default()
        },
        from(7.0, 4.0, 8.0),
    ));
}

fn drag(mut drag: On<PointerDrag>, pads: Query<(), With<Pad>>, mut stand: ResMut<Stand>) {
    if pads.contains(drag.entity) {
        drag.propagate(false);
        stand.yaw -= drag.delta.x * 0.008;
        stand.pitch = (stand.pitch + drag.delta.y * 0.006).clamp(-0.02, 1.2);
        stand.rest = 0.0;
    }
}

fn zoom(mut scroll: On<PointerScroll>, pads: Query<(), With<Pad>>, mut stand: ResMut<Stand>) {
    if pads.contains(scroll.entity) {
        scroll.propagate(false);
        stand.zoom = (stand.zoom * (1.0 - scroll.y.clamp(-2.0, 2.0) * 0.1)).clamp(0.45, 1.6);
        stand.rest = 0.0;
    }
}

pub(super) fn look(
    time: Res<Time>,
    stage: Res<Stage>,
    shown: Res<Shown>,
    mut stand: ResMut<Stand>,
    mut eye: Query<(&Camera, &mut Transform), With<Eye>>,
) {
    let Ok((camera, mut place)) = eye.single_mut() else {
        return;
    };
    let (Some(tank), Some(size)) = (&shown.tank, camera.logical_viewport_size()) else {
        return;
    };
    let dt = time.delta_secs();
    stand.rest += dt;
    // Armour is looked at from where one has gone to.
    if stand.rest > 3.0 && stage.view == View::Classic && shown.struck.is_none() {
        stand.yaw += dt * 0.16;
    }
    let bounds = &tank.shape.bounds;
    let reach = (bounds.max - bounds.min).xz().length() / 2.0;
    let high = (FOV / 2.0).tan();
    let wide = high * size.x / size.y;
    // The legend of a view stands above the buttons and takes of the height.
    let legend = match stage.view {
        View::Classic => 0.0,
        View::Armour | View::Modules => 45.0 / 720.0,
        View::Effective => 85.0 / 720.0,
    };
    let centre = stage.middle + Vec2::Y * legend;
    // Near the camera a tank looks larger, hence the margins.
    let across = reach * 1.12 / (wide * stage.free.max(0.1));
    let tall = bounds.max.y * stand.pitch.cos() + 2.0 * reach * stand.pitch.sin().abs();
    let up = tall * 1.12 / (2.0 * high * (stage.tall - legend).max(0.1));
    let away = across.max(up).max(6.0) * stand.zoom;
    let turn = stand.turn();
    let aside = turn * (centre * Vec2::new(wide, high) * -away).extend(0.0);
    let middle = Vec3::Y * (bounds.max.y * 0.45);
    let target = match &shown.struck {
        Some(struck) => middle.lerp(struck.at, 0.6),
        None => middle,
    };
    *place =
        Transform::from_translation(target + aside + turn * Vec3::Z * away).with_rotation(turn);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn one_looks_from_where_the_shell_came() {
        for way in [Vec3::Z, Vec3::NEG_Z, Vec3::X, Vec3::new(-0.6, -0.5, 0.6)] {
            let from = Stand::facing(way).turn() * Vec3::Z;
            assert!(from.dot(-way.normalize()) > 0.8, "{way}: {from}");
            assert!(from.y > 0.0);
        }
    }
}
