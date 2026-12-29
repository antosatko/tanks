//! The tank on show behind the menu and the lobby, and the camera that draws
//! it together with their panels.

use bevy::{
    gltf::GltfAssetLabel,
    light::CascadeShadowConfigBuilder,
    prelude::*,
    world_serialization::{WorldAssetRoot, WorldInstanceReady},
};

use super::{Garage, mine::Page};
use crate::{Screen, paint::Coat, session::Session, setups::Setups, ui::saved::Saved};

const BACKDROP: Color = Color::srgb(0.13, 0.137, 0.125);
const FOV: f32 = 0.6;

pub fn plugin(app: &mut App) {
    app.init_resource::<Stand>()
        .add_systems(OnEnter(Screen::Menu), build)
        .add_systems(OnEnter(Screen::Lobby), build)
        .add_systems(OnEnter(Screen::Battle), clear)
        .add_systems(
            Update,
            (show, dress, look)
                .chain()
                .run_if(not(in_state(Screen::Battle))),
        )
        .add_observer(drag)
        .add_observer(zoom);
}

/// The free part of the lobby, where the pointer moves the tank.
#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Pad;

/// Everything here that a battle has no use for.
#[derive(Component)]
struct Prop;

#[derive(Component)]
struct Eye;

/// A model on show, with the id of its tank.
#[derive(Component)]
struct Exhibit(String);

/// How the tank is looked at.
#[derive(Resource)]
struct Stand {
    /// The tank asked for last.
    id: String,
    yaw: f32,
    pitch: f32,
    zoom: f32,
    /// Seconds since the player last turned it.
    rest: f32,
}

impl Default for Stand {
    fn default() -> Self {
        Self {
            id: String::new(),
            yaw: 0.65,
            pitch: 0.2,
            zoom: 1.0,
            rest: 9.0,
        }
    }
}

fn build(
    eyes: Query<(), With<Eye>>,
    mut stand: ResMut<Stand>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut commands: Commands,
) {
    if !eyes.is_empty() {
        return;
    }
    stand.id.clear();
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

/// Puts the wanted tank on show. The last one stays until the next has loaded.
fn show(
    garage: Res<Garage>,
    saved: Res<Saved>,
    session: Res<Session>,
    setups: Res<Setups>,
    server: Res<AssetServer>,
    lights: Query<(), With<DirectionalLight>>,
    mut stand: ResMut<Stand>,
    mut commands: Commands,
) {
    if lights.is_empty() {
        light(&mut commands);
    }
    let Some(files) = &session.files else { return };
    let any = files
        .tanks
        .get(files.tanks.len() * 2 / 3)
        .map(|t| &t.shape.id);
    let last = Some(&saved.tank).filter(|id| files.tank(id).is_some());
    let Some(id) = garage.viewed.as_ref().or(last).or(any) else {
        return;
    };
    if stand.id == *id {
        return;
    }
    stand.id.clone_from(id);
    let path = format!("tanks/{id}.glb");
    commands
        .spawn((
            Prop,
            Exhibit(id.clone()),
            Coat(setups.of(id).look),
            WorldAssetRoot(server.load(GltfAssetLabel::Scene(0).from_asset(path))),
            Visibility::Hidden,
        ))
        .observe(arrive);
}

/// Paints the tank on show as the player designs it.
fn dress(setups: Res<Setups>, mut exhibits: Query<(&Exhibit, &mut Coat)>) {
    if setups.is_changed() {
        for (Exhibit(id), mut coat) in &mut exhibits {
            coat.set_if_neq(Coat(setups.of(id).look));
        }
    }
}

fn arrive(
    ready: On<WorldInstanceReady>,
    mut exhibits: Query<(Entity, &mut Visibility), With<Exhibit>>,
    mut commands: Commands,
) {
    for (entity, mut visible) in &mut exhibits {
        if entity == ready.entity {
            *visible = Visibility::Visible;
        } else if *visible == Visibility::Visible {
            commands.entity(entity).despawn();
        }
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

fn look(
    time: Res<Time>,
    screen: Res<State<Screen>>,
    session: Res<Session>,
    garage: Res<Garage>,
    mut stand: ResMut<Stand>,
    mut eye: Query<(&Camera, &mut Transform), With<Eye>>,
) {
    let Ok((camera, mut place)) = eye.single_mut() else {
        return;
    };
    let tank = session.files.as_ref().and_then(|f| f.tank(&stand.id));
    let (Some(tank), Some(size)) = (tank, camera.logical_viewport_size()) else {
        return;
    };
    let dt = time.delta_secs();
    stand.rest += dt;
    if stand.rest > 3.0 {
        stand.yaw += dt * 0.16;
    }
    let bounds = &tank.shape.bounds;
    let reach = (bounds.max - bounds.min).xz().length() / 2.0;
    // Which part of the window's width the panels leave, and its middle.
    let (free, middle) = match (screen.get(), garage.mine) {
        (_, Some(Page::Tank)) => (0.37, 0.035),
        (_, Some(_)) => (0.4, 0.0),
        (Screen::Menu, _) => (0.5, 0.36),
        _ => (0.38, 0.05),
    };
    let wide = (FOV / 2.0).tan() * size.x / size.y;
    let away = (reach * 1.12 / (wide * free)).max(6.0) * stand.zoom;
    let turn = Quat::from_euler(
        EulerRot::YXZ,
        stand.yaw + std::f32::consts::PI,
        -stand.pitch,
        0.0,
    );
    let aside = turn * Vec3::X * (-middle * wide * away);
    let target = Vec3::Y * (bounds.max.y * 0.36) + aside;
    *place = Transform::from_translation(target + turn * Vec3::Z * away).with_rotation(turn);
}
