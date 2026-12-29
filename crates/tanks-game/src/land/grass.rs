//! Grass, stubble, flowers and pebbles near the camera. They are too low to hide
//! anything.

use std::collections::HashMap;

use bevy::{
    asset::embedded_asset,
    light::NotShadowCaster,
    pbr::{ExtendedMaterial, MaterialExtension},
    prelude::*,
    render::render_resource::AsBindGroup,
    shader::ShaderRef,
};
use tanks_core::GroundKind;
use tanks_sim::{
    Ground,
    geom::{Dice, unturn},
};

use super::{ground, noise, smooth};
use crate::{Screen, Step, camera::Eye, mood::ground_color, session::Battlefield};

/// Metres along the side of a patch.
const PATCH: f32 = 12.0;
/// How far from the camera there is grass; `grass.wesl` lets it sink into the
/// ground before that.
const REACH: f32 = 62.0;
/// Patches made in one frame.
const AT_ONCE: usize = 3;
/// As in `ground.wesl`.
const ROW: f32 = 0.8;

type GrassMaterial = ExtendedMaterial<StandardMaterial, Wind>;

#[derive(Asset, AsBindGroup, TypePath, Clone)]
struct Wind {
    /// Where it begins to sink, and where it is gone.
    #[uniform(100)]
    reach: Vec4,
}

impl MaterialExtension for Wind {
    fn vertex_shader() -> ShaderRef {
        "embedded://tanks_game/land/grass.wesl".into()
    }

    fn enable_prepass() -> bool {
        false
    }

    fn enable_shadows() -> bool {
        false
    }
}

/// The patches there are. One without anything on it has no entity.
#[derive(Resource, Default)]
struct Patches {
    made: HashMap<IVec2, Option<Entity>>,
    material: Handle<GrassMaterial>,
}

pub fn plugin(app: &mut App) {
    embedded_asset!(app, "grass.wesl");
    app.add_plugins(MaterialPlugin::<GrassMaterial>::default())
        .init_resource::<Patches>()
        .add_systems(OnEnter(Screen::Battle), begin)
        .add_systems(
            Update,
            grow.in_set(Step::Show).run_if(in_state(Screen::Battle)),
        );
}

fn begin(mut patches: ResMut<Patches>, mut materials: ResMut<Assets<GrassMaterial>>) {
    patches.made.clear();
    patches.material = materials.add(GrassMaterial {
        base: StandardMaterial {
            perceptual_roughness: 0.95,
            reflectance: 0.15,
            cull_mode: None,
            ..default()
        },
        extension: Wind {
            reach: Vec4::new(REACH - 28.0, REACH - 8.0, 0.0, 0.0),
        },
    });
}

fn grow(
    field: Res<Battlefield>,
    eye: Single<&Transform, With<Eye>>,
    mut patches: ResMut<Patches>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut commands: Commands,
) {
    let eye = eye.translation.xz();
    let away = |key: IVec2| ((key.as_vec2() + 0.5) * PATCH).distance(eye);
    patches.made.retain(|key, entity| {
        let keep = away(*key) < REACH + PATCH * 2.0;
        if !keep && let Some(entity) = entity {
            commands.entity(*entity).despawn();
        }
        keep
    });
    let middle = (eye / PATCH).floor().as_ivec2();
    let most = (REACH / PATCH).ceil() as i32;
    let mut missing: Vec<IVec2> = (-most..=most)
        .flat_map(|z| (-most..=most).map(move |x| middle + IVec2::new(x, z)))
        .filter(|key| away(*key) < REACH + PATCH * 0.5 && !patches.made.contains_key(key))
        .collect();
    missing.sort_by(|a, b| away(*a).total_cmp(&away(*b)));
    for key in missing.into_iter().take(AT_ONCE) {
        let entity = patch(&field.ground, key).map(|mesh| {
            commands
                .spawn((
                    Mesh3d(meshes.add(mesh)),
                    MeshMaterial3d(patches.material.clone()),
                    NotShadowCaster,
                    DespawnOnExit(Screen::Battle),
                ))
                .id()
        });
        patches.made.insert(key, entity);
    }
}

/// What grows on a kind of ground: tufts, flowers and pebbles to a square metre,
/// how high the tufts are, and their colour.
struct Growth {
    tufts: f32,
    flowers: f32,
    pebbles: f32,
    high: f32,
    color: Vec3,
}

fn growth(look: &str, kind: GroundKind) -> Growth {
    use GroundKind::*;
    let own = ground_color(look, kind);
    let (tufts, flowers, pebbles, high, color) = match (look, kind) {
        ("winter", Grass | Field) => (0.35, 0.0, 0.03, 0.26, Vec3::new(0.24, 0.19, 0.11)),
        ("winter", _) => (0.0, 0.0, 0.12, 0.0, own),
        ("desert", Grass | Field) => (0.16, 0.0, 0.16, 0.3, Vec3::new(0.36, 0.29, 0.13)),
        ("desert", _) => (0.05, 0.0, 0.5, 0.25, Vec3::new(0.36, 0.29, 0.13)),
        ("mine", Grass) => (4.0, 0.03, 0.1, 0.24, own * 1.25),
        ("mine", Road | Cobble) => (0.0, 0.0, 0.2, 0.0, own),
        ("mine", _) => (0.12, 0.0, 0.8, 0.2, Vec3::new(0.16, 0.14, 0.06)),
        (_, Grass) => (9.0, 0.22, 0.03, 0.27, own * 1.25),
        (_, Field) => (5.0, 0.0, 0.03, 0.2, own * 1.25),
        (_, Dirt) => (0.5, 0.0, 0.4, 0.16, ground_color(look, Grass) * 1.2),
        (_, Rock) => (0.4, 0.0, 0.7, 0.2, ground_color(look, Grass) * 1.2),
        (_, Road) => (0.0, 0.0, 0.15, 0.0, own),
        (_, Cobble) => (0.0, 0.0, 0.0, 0.0, own),
    };
    Growth {
        tufts,
        flowers,
        pebbles,
        high,
        color,
    }
}

#[derive(Default)]
struct Heap {
    points: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    /// Metres above the ground, and how much the wind moves it.
    uvs: Vec<[f32; 2]>,
    colors: Vec<[f32; 4]>,
    indices: Vec<u32>,
}

impl Heap {
    fn corner(&mut self, at: Vec3, above: f32, sway: f32, normal: Vec3, color: Vec3) {
        self.indices.push(self.points.len() as u32);
        self.points.push(at.to_array());
        self.normals.push(normal.to_array());
        self.uvs.push([above, sway]);
        self.colors.push(color.extend(1.0).to_array());
    }

    fn blade(&mut self, foot: Vec3, lean: Vec3, wide: Vec3, normal: Vec3, color: Vec3) {
        self.corner(foot - wide, 0.0, 0.0, normal, color * 0.55);
        self.corner(foot + wide, 0.0, 0.0, normal, color * 0.55);
        self.corner(foot + lean, lean.y, 1.0, normal, color * 1.25);
    }
}

fn patch(ground: &Ground, key: IVec2) -> Option<Mesh> {
    let corner = key.as_vec2() * PATCH;
    let half = ground.map.half();
    let mut dice = Dice::new((key.x as u32 as u64) << 32 | key.y as u32 as u64 ^ 0x5bd1);
    let mut blocks = Vec::new();
    ground.near(corner + PATCH / 2.0, PATCH, |b| blocks.push(*b));
    let kinds: Vec<Growth> = [
        GroundKind::Grass,
        GroundKind::Dirt,
        GroundKind::Road,
        GroundKind::Cobble,
        GroundKind::Field,
        GroundKind::Rock,
    ]
    .map(|kind| growth(&ground.map.look, kind))
    .into();
    let furrows = !["winter", "desert", "mine"].contains(&ground.map.look.as_str());

    let mut heap = Heap::default();
    // As many tries as the richest ground may need; the rest is left to luck.
    const TRIES: f32 = 15.0;
    for _ in 0..(PATCH * PATCH * TRIES) as usize {
        let mut at = corner + Vec2::new(dice.unit(), dice.unit()) * PATCH;
        let luck = dice.unit() * TRIES;
        if at.abs().max_element() > half {
            continue;
        }
        let kind = ground.kind(at);
        let g = &kinds[kind as usize];
        let patchy = noise(at / 3.1) * 0.6 + noise(at / 11.0) * 0.4;
        let tufts = g.tufts * (0.45 + 1.1 * patchy);
        if luck > tufts + g.flowers + g.pebbles {
            continue;
        }
        if kind == GroundKind::Field && furrows {
            // On the ridges.
            let across = Vec2::new(0.94, 0.34);
            let s = at.dot(across) + 0.12 * noise(at / 5.0);
            at += across * ((s / ROW).round() * ROW - s) * dice.range(0.75, 1.0);
        }
        let y = ground.height(at);
        let normal = ground.normal(at);
        if normal.y < 0.8 || ground.map.water.is_some_and(|w| y < w + 0.15) {
            continue;
        }
        let covered = blocks.iter().any(|b| {
            let q = unturn(at - b.center.xz(), b.turn).abs();
            q.x < b.half.x && q.y < b.half.z && b.center.y - b.half.y < y + 0.5
        });
        if covered {
            continue;
        }
        let foot = Vec3::new(at.x, y - 0.02, at.y);
        if luck < tufts {
            let dry = smooth(0.4, 0.8, noise(at / 19.0 + 7.0));
            let color = g.color * Vec3::new(1.0 + 0.35 * dry, 1.0 + 0.08 * dry, 1.0);
            let color = color * dice.range(0.8, 1.2);
            for _ in 0..4 {
                let a = dice.range(0.0, std::f32::consts::TAU);
                let out = Vec3::new(a.cos(), 0.0, a.sin());
                let high = g.high * dice.range(0.55, 1.35);
                let lean = out * high * dice.range(0.1, 0.55) + Vec3::Y * high;
                let wide = Vec3::new(-out.z, 0.0, out.x) * dice.range(0.012, 0.022);
                heap.blade(
                    foot + out * dice.range(0.0, 0.07),
                    lean,
                    wide,
                    normal,
                    color,
                );
            }
        } else if luck < tufts + g.flowers {
            // Flowers of a kind stand together.
            let color = match (noise(at / 6.0 + 90.0) * 4.0) as i32 {
                0 => Vec3::new(0.5, 0.04, 0.03),
                1 => Vec3::new(0.7, 0.68, 0.6),
                2 => Vec3::new(0.7, 0.5, 0.06),
                _ => Vec3::new(0.3, 0.22, 0.55),
            };
            let high = dice.range(0.2, 0.36);
            let stem = Vec3::new(dice.range(-0.05, 0.05), high, dice.range(-0.05, 0.05));
            heap.blade(foot, stem, Vec3::X * 0.008, normal, g.color);
            let (top, r) = (foot + stem, dice.range(0.025, 0.045));
            let ring = [Vec3::X, Vec3::Z, Vec3::NEG_X, Vec3::NEG_Z];
            for i in 0..4 {
                for p in [Vec3::Y * -0.3, ring[i], ring[(i + 1) % 4]] {
                    heap.corner(top + p * r, high, 1.0, normal, color);
                }
            }
        } else {
            let size = 0.03 + 0.09 * dice.unit().powi(3);
            let color = ground_color(&ground.map.look, GroundKind::Rock) * dice.range(0.5, 1.1);
            let turn = dice.range(0.0, 1.6);
            let ring: Vec<Vec3> = (0..4)
                .map(|i| {
                    let r = Vec2::from_angle(turn + i as f32 * 1.57) * size * dice.range(0.8, 1.5);
                    Vec3::new(r.x, -0.02, r.y)
                })
                .collect();
            let top = Vec3::new(dice.range(-0.3, 0.3), 0.75, dice.range(-0.3, 0.3)) * size;
            for i in 0..4 {
                let (a, b) = (ring[i], ring[(i + 1) % 4]);
                let n = (top - a).cross(b - a).normalize_or(Vec3::Y);
                let n = n * n.y.signum();
                for (p, above) in [(a, 0.0), (b, 0.0), (top, top.y)] {
                    heap.corner(foot + p, above, 0.0, n, color);
                }
            }
        }
    }
    (!heap.points.is_empty()).then(|| {
        ground::mesh(heap.points, heap.normals, heap.indices)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, heap.uvs)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, heap.colors)
    })
}
