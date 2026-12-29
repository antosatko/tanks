//! The map: light, houses and trees. `land.rs` draws the land itself.

use std::collections::HashMap;

use bevy::{
    gltf::{GltfAssetLabel, GltfMaterialName},
    light::CascadeShadowConfigBuilder,
    prelude::*,
    world_serialization::WorldAssetRoot,
};
use tanks_core::{GroundKind, ObjectKind};
use tanks_sim::{
    Event,
    battle::BESIDE,
    felled::{Fall, Felled},
    geom::{Block, unturn},
    ground::{Foliage, Ground},
    gunnery::GRAVITY,
};

use crate::{
    Screen, Step,
    camera::Eye,
    land,
    mood::{Mood, ground_color},
    session::{Battlefield, Happened},
    tanks::Tanks,
};

pub const SKY: Color = Color::srgb(0.62, 0.73, 0.84);

pub fn plugin(app: &mut App) {
    app.insert_resource(ambient(&Mood::of("")))
        .add_systems(OnEnter(Screen::Battle), build)
        .add_systems(OnExit(Screen::Battle), clear)
        .init_resource::<Glass>()
        .add_systems(
            Update,
            (crush, topple)
                .in_set(Step::Place)
                .run_if(in_state(Screen::Battle)),
        )
        .add_systems(
            Update,
            (thin, outline)
                .in_set(Step::Show)
                .run_if(in_state(Screen::Battle)),
        );
}

/// For tests: the boxes that stop shells in red, those that hide tanks in yellow.
fn outline(args: Res<crate::args::Args>, field: Res<Battlefield>, mut gizmos: Gizmos) {
    if !args.boxes {
        return;
    }
    let mut draw = |b: &Block, color: Color| {
        let turn = Quat::from_rotation_y(b.turn.y.atan2(b.turn.x));
        gizmos.cube(
            Transform::from_translation(b.center)
                .with_rotation(turn)
                .with_scale(b.half * 2.0),
            color,
        );
    };
    let ground = &field.ground;
    ground
        .blocks
        .iter()
        .for_each(|b| draw(b, Color::srgb(1.0, 0.1, 0.1)));
    let down = |l: &&Foliage| {
        let object = l.whole.object;
        !field.start.crushed.iter().any(|f| f.object == object)
    };
    let mut paint = |l: &Foliage| {
        let paint = |b| draw(b, Color::srgb(1.0, 0.9, 0.1));
        l.parts.iter().for_each(paint);
    };
    ground.leaves.iter().filter(down).for_each(&mut paint);
    let lying = field.start.crushed.iter().filter_map(|f| f.crown(ground));
    lying.for_each(|l| paint(&l));
}

/// How the light of the sky compares to a mood's `brightness`; what is left of
/// that comes from everywhere alike.
const SKYLIGHT: f32 = 0.95;
const EVEN: f32 = 0.2;

fn ambient(mood: &Mood) -> GlobalAmbientLight {
    GlobalAmbientLight {
        color: mood.ambient,
        brightness: mood.brightness,
        ..default()
    }
}

/// What every camera in a battle on a map of this look has.
pub fn camera(look: &str) -> impl Bundle {
    let mood = Mood::of(look);
    (
        Camera3d::default(),
        Projection::Perspective(PerspectiveProjection {
            near: 0.2,
            far: 2500.0,
            ..default()
        }),
        Msaa::Sample4,
        DistanceFog {
            color: (mood.sky.to_linear() * mood.air()).with_alpha(1.0).into(),
            directional_light_color: mood.flare,
            directional_light_exponent: 24.0,
            falloff: FogFalloff::from_visibility_colors(mood.haze, mood.dims, mood.glows),
        },
    )
}

/// The light that comes from all of the sky, and back from the ground.
pub fn skylight(look: &str, images: &mut Assets<Image>) -> EnvironmentMapLight {
    let mood = Mood::of(look);
    let ground = ground_color(look, GroundKind::Grass);
    let bounce = Color::linear_rgb(ground.x, ground.y, ground.z);
    let above = mood.zenith.mix(&mood.sky, 0.45);
    EnvironmentMapLight::hemispherical_gradient(images, above, mood.sky, bounce)
        .with_intensity(mood.brightness * SKYLIGHT)
}

/// Leaves the menus as they were before the battle.
fn clear(mut commands: Commands) {
    commands.insert_resource(ClearColor(SKY));
    commands.insert_resource(ambient(&Mood::of("")));
}

/// A map object, by its number.
#[derive(Component)]
struct Thing(u32);

/// Foliage, which one looks through from right beside it.
#[derive(Component)]
struct Leaves {
    /// The box round it.
    whole: Block,
    /// Whether it is a tree's, whose stem stays to be seen.
    crown: bool,
    /// Whether it is thin now.
    thin: bool,
}

/// The foliage of an object as it stands or, once felled, lies.
fn leaves(ground: &Ground, object: u32, felled: Option<Felled>) -> Option<Leaves> {
    let of = |l: &Foliage| Leaves {
        whole: l.whole,
        crown: l.crown,
        thin: false,
    };
    match felled.and_then(|f| f.crown(ground)) {
        Some(lying) => Some(of(&lying)),
        None => (ground.leaves.iter())
            .find(|l| l.whole.object == object)
            .map(of),
    }
}

/// The see-through twin of each material of the foliage.
#[derive(Resource, Default)]
struct Glass(HashMap<AssetId<StandardMaterial>, Handle<StandardMaterial>>);

/// The solid material of a part that is see-through now.
#[derive(Component)]
struct Solid(Handle<StandardMaterial>);

/// A thing that a tank has run over.
#[derive(Component)]
struct Falling {
    fall: Fall,
    /// How far it has tipped, and how fast it does.
    angle: f32,
    spin: f32,
    /// Where it stood.
    pos: Vec3,
    rest: Quat,
}

fn build(
    args: Res<crate::args::Args>,
    mut field: ResMut<Battlefield>,
    server: Res<AssetServer>,
    mut commands: Commands,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    if args.felled {
        let ground = field.ground.clone();
        let things = ground.crush.iter().map(|b| b.object);
        let all = things.map(|o| Felled::pushed(&ground, o, Vec2::from_angle(o as f32)));
        field.start.crushed.extend(all);
    }
    let ground = &*field.ground;
    let map = &ground.map;
    let here = DespawnOnExit(Screen::Battle);
    let mood = Mood::of(&map.look);
    commands.insert_resource(ClearColor(mood.sky));
    commands.insert_resource(GlobalAmbientLight {
        brightness: mood.brightness * EVEN,
        ..ambient(&mood)
    });

    let (yaw, pitch) = (map.sun.yaw.to_radians(), map.sun.pitch.to_radians());
    commands.spawn((
        DirectionalLight {
            illuminance: mood.lux,
            color: mood.sun,
            shadow_maps_enabled: true,
            ..default()
        },
        CascadeShadowConfigBuilder {
            num_cascades: 3,
            first_cascade_far_bound: 18.0,
            maximum_distance: 180.0,
            ..default()
        }
        .build(),
        Transform::from_rotation(Quat::from_euler(EulerRot::YXZ, yaw, -pitch, 0.0)),
        here.clone(),
    ));

    land::spawn(&mut commands, ground, &mood);

    let bulb = mood.lamps.then(|| {
        let glow = Color::srgb(1.0, 0.78, 0.45);
        let light = StandardMaterial {
            base_color: glow,
            emissive: glow.to_linear() * 30.0,
            ..default()
        };
        (meshes.add(Sphere::new(0.2)), materials.add(light))
    });
    for (i, o) in map.objects.iter().enumerate() {
        let mut rotation = Quat::from_rotation_y(o.yaw.to_radians());
        // Who comes later finds what has been run over lying there.
        let mut pos = o.pos;
        let mut crushed = field.start.crushed.iter();
        let down = crushed.find(|f| f.object == i as u32).copied();
        if let Some(felled) = down {
            let fall = felled.fall(ground);
            (pos, rotation) = fall.at(pos, rotation, fall.angle);
        }
        let scene = GltfAssetLabel::Scene(0).from_asset(o.model.clone());
        let mut thing = commands.spawn((
            Thing(i as u32),
            WorldAssetRoot(server.load(scene)),
            Transform::from_translation(pos)
                .with_rotation(rotation)
                .with_scale(Vec3::splat(o.scale)),
            here.clone(),
        ));
        if let Some(leaves) = o.hide.and_then(|_| leaves(ground, i as u32, down)) {
            thing.insert(leaves);
        }
        if let Some((mesh, light)) = bulb
            .as_ref()
            .filter(|_| o.model.ends_with("street-lamp.glb"))
        {
            // A child, so that it falls with its lamp.
            thing.with_child((
                Mesh3d(mesh.clone()),
                MeshMaterial3d(light.clone()),
                PointLight {
                    color: Color::srgb(1.0, 0.76, 0.45),
                    intensity: 5_000_000.0,
                    range: 32.0,
                    ..default()
                },
                Transform::from_xyz(0.0, 4.5, 0.0),
            ));
        }
    }

    // A ring of posts round each base, in its team's colour.
    let post = meshes.add(Cylinder::new(0.09, 1.6));
    for (team, t) in map.teams.iter().enumerate() {
        let color = team_color(team as u8 == field.team);
        let paint = materials.add(StandardMaterial {
            base_color: color,
            emissive: color.to_linear() * 1.5,
            ..default()
        });
        let count = (t.base.radius * 0.8) as usize;
        for i in 0..count {
            let angle = i as f32 / count as f32 * std::f32::consts::TAU;
            let at = t.base.pos + Vec2::from_angle(angle) * t.base.radius;
            commands.spawn((
                Mesh3d(post.clone()),
                MeshMaterial3d(paint.clone()),
                Transform::from_xyz(at.x, ground.height(at) + 0.7, at.y),
                here.clone(),
            ));
        }
    }
}

pub fn team_color(friend: bool) -> Color {
    if friend {
        Color::srgb(0.36, 0.75, 0.36)
    } else {
        Color::srgb(0.86, 0.27, 0.2)
    }
}

fn crush(
    mut events: MessageReader<Happened>,
    mut field: ResMut<Battlefield>,
    things: Query<(Entity, &Thing, &Transform, Option<&Leaves>), Without<Falling>>,
    mut commands: Commands,
) {
    for Happened(event) in events.read() {
        let Event::Crushed(felled) = event else {
            continue;
        };
        let Some((entity, _, place, hiding)) = things.iter().find(|t| t.1.0 == felled.object)
        else {
            continue;
        };
        if field.ground.map.objects[felled.object as usize].kind != ObjectKind::Crush {
            continue;
        }
        let fall = felled.fall(&field.ground);
        commands.entity(entity).insert(Falling {
            fall,
            angle: 0.0,
            // The knock of the tank.
            spin: 0.5 + 1.5 / fall.tall,
            pos: place.translation,
            rest: place.rotation,
        });
        if let (Some(now), Some(down)) =
            (hiding, leaves(&field.ground, felled.object, Some(*felled)))
        {
            let thin = now.thin;
            commands.entity(entity).insert(Leaves { thin, ..down });
        }
        field.start.crushed.push(*felled);
    }
}

/// Bushes beside the own tank do not hinder its view, by the rules: so one can
/// see through them, and through what stands right before the camera.
#[allow(clippy::type_complexity)]
fn thin(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    eye: Single<&Transform, (With<Eye>, Without<Leaves>)>,
    mut leaves: Query<(Entity, &mut Leaves)>,
    children: Query<&Children>,
    parts: Query<(
        &MeshMaterial3d<StandardMaterial>,
        Option<&Solid>,
        Option<&GltfMaterialName>,
    )>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut glass: ResMut<Glass>,
    mut commands: Commands,
) {
    let own = field
        .you
        .and_then(|i| tanks.list.get(i))
        .filter(|t| t.hp > 0);
    let own = own.map(|t| t.pose.body.pos);
    for (entity, mut now) in &mut leaves {
        let (whole, crown) = (now.whole, now.crown);
        // A little late to come back, so that it does not flicker.
        let late = if now.thin { 1.0 } else { 0.0 };
        let near = |p: Vec3, d: f32| {
            let to = unturn((p - whole.center).xz(), whole.turn).abs() - whole.half.xz();
            to.max(Vec2::ZERO).length() < d + late
        };
        let want = own.is_some_and(|p| near(p, BESIDE)) || near(eye.translation, 3.0);
        if want == now.thin {
            continue;
        }
        for part in children.iter_descendants(entity) {
            let Ok((material, solid, name)) = parts.get(part) else {
                continue;
            };
            // Of a tree the stem stays.
            let leafy = |n: &GltfMaterialName| n.0.starts_with("leaves") || n.0 == "thicket";
            if crown && !name.is_some_and(leafy) {
                continue;
            }
            // The scene may still be loading: then it is tried again.
            now.thin = want;
            if !want {
                if let Some(Solid(handle)) = solid {
                    commands
                        .entity(part)
                        .insert(MeshMaterial3d(handle.clone()))
                        .remove::<Solid>();
                }
                continue;
            }
            let id = material.0.id();
            if !glass.0.contains_key(&id) {
                let Some(mut thin) = materials.get(id).cloned() else {
                    continue;
                };
                thin.base_color.set_alpha(0.16);
                thin.alpha_mode = AlphaMode::Blend;
                glass.0.insert(id, materials.add(thin));
            }
            commands.entity(part).insert((
                Solid(material.0.clone()),
                MeshMaterial3d(glass.0[&id].clone()),
            ));
        }
    }
}

fn topple(time: Res<Time>, mut falling: Query<(&mut Falling, &mut Transform)>) {
    for (mut f, mut place) in &mut falling {
        if f.spin == 0.0 {
            continue;
        }
        // As a rod falls that stands on its end.
        let dt = time.delta_secs().min(0.05);
        f.spin += 1.5 * GRAVITY / f.fall.tall * f.angle.sin() * dt;
        f.angle += f.spin * dt;
        if f.angle >= f.fall.angle {
            f.angle = f.fall.angle;
            // It bounces once or twice, less each time.
            let back = -f.spin * 0.2;
            f.spin = if back < -0.12 { back } else { 0.0 };
        }
        let (pos, rotation) = f.fall.at(f.pos, f.rest, f.angle);
        (place.translation, place.rotation) = (pos, rotation);
    }
}
