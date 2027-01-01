//! The marks that a gun crew earns: white rings round the barrel. A model whose root
//! has [`Rings`] wears that many on its first gun, and they move with it.

use bevy::{
    asset::RenderAssetUsages,
    mesh::{Indices, PrimitiveTopology, VertexAttributeValues},
    prelude::*,
    world_serialization::WorldInstanceReady,
};

/// Metres: how wide a ring is, and from one to the next; less on a short gun.
const WIDE: f32 = 0.03;
const STEP: f32 = 0.075;
/// How far a ring stands off the barrel.
const OFF: f32 = 0.003;
const MOST: u8 = 3;
const SIDES: usize = 24;

pub fn plugin(app: &mut App) {
    app.add_observer(|ready: On<WorldInstanceReady>, mut commands: Commands| {
        if let Ok(mut root) = commands.get_entity(ready.entity) {
            root.try_insert(Loaded);
        }
    })
    .add_systems(PostUpdate, paint.before(TransformSystems::Propagate));
}

/// Marks on the gun, up to three. Beside the model's `WorldAssetRoot`.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Rings(pub u8);

/// A model that is there.
#[derive(Component)]
struct Loaded;

/// The rings on a model, with its root.
#[derive(Component)]
pub struct Ring(Entity);

#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn paint(
    roots: Query<(Entity, &Rings), (With<Loaded>, Or<(Changed<Rings>, Added<Loaded>)>)>,
    old: Query<(Entity, &Ring)>,
    children: Query<&Children>,
    names: Query<&Name>,
    shapes: Query<&Mesh3d>,
    mut white: Local<Option<Handle<StandardMaterial>>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut commands: Commands,
) {
    for (root, rings) in &roots {
        for (ring, _) in old.iter().filter(|(_, on)| on.0 == root) {
            commands.entity(ring).despawn();
        }
        let count = rings.0.min(MOST);
        // A mesh may be named after its node, so that the first is the node.
        let gun = (children.iter_descendants(root))
            .find(|e| names.get(*e).is_ok_and(|n| n.as_str() == "gun-0"));
        let Some(gun) = gun.filter(|_| count > 0) else {
            continue;
        };
        let mut tris = Vec::new();
        for part in children.get(gun).into_iter().flatten().chain([&gun]) {
            if let Some(mesh) = shapes.get(*part).ok().and_then(|m| meshes.get(&m.0)) {
                triangles(mesh, &mut tris);
            }
        }
        let Some(barrel) = Barrel::find(&tris) else {
            continue;
        };
        let white = white.get_or_insert_with(|| {
            materials.add(StandardMaterial {
                base_color: Color::srgb(0.86, 0.86, 0.82),
                perceptual_roughness: 0.8,
                ..default()
            })
        });
        commands.spawn((
            Ring(root),
            ChildOf(gun),
            Mesh3d(meshes.add(barrel.rings(count))),
            MeshMaterial3d(white.clone()),
            bevy::light::NotShadowCaster,
        ));
    }
}

fn triangles(mesh: &Mesh, out: &mut Vec<[Vec3; 3]>) {
    let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION)
    else {
        return;
    };
    let order: Vec<usize> = match mesh.indices() {
        Some(indices) => indices.iter().collect(),
        None => (0..points.len()).collect(),
    };
    let at = |i: usize| points.get(i).map_or(Vec3::ZERO, |p| Vec3::from(*p));
    out.extend(
        order
            .chunks_exact(3)
            .map(|t| [at(t[0]), at(t[1]), at(t[2])]),
    );
}

/// Where rings fit on a barrel, which points along -Z.
#[derive(Debug)]
struct Barrel {
    axis: Vec2,
    wide: f32,
    step: f32,
    /// The front of the first ring.
    from: f32,
    /// At each ring.
    radius: [f32; MOST as usize],
}

impl Barrel {
    fn find(tris: &[[Vec3; 3]]) -> Option<Self> {
        let points = || tris.iter().flatten();
        let tip = points().map(|p| p.z).reduce(f32::min)?;
        let long = (-tip).max(0.3);
        let (mut low, mut high) = (Vec2::MAX, Vec2::MIN);
        for p in points().filter(|p| p.z < tip + 0.005) {
            (low, high) = (low.min(p.xy()), high.max(p.xy()));
        }
        // What is foremost may be something beside the barrel.
        let axes = [(low + high) / 2.0, Vec2::ZERO];
        let found = axes.map(|axis| Self::along(tris, axis, tip, long));
        let most = |b: &Self| b.radius.iter().copied().fold(0.0, f32::max);
        (found.into_iter().flatten()).min_by(|a, b| most(a).total_cmp(&most(b)))
    }

    fn along(tris: &[[Vec3; 3]], axis: Vec2, tip: f32, long: f32) -> Option<Self> {
        let (wide, step) = (WIDE.min(long * 0.02), STEP.min(long * 0.05));
        // A muzzle brake or a sleeve is thicker than the barrel behind it.
        let radius = |z: f32| cut(tris, axis, z);
        let steps = (long * 0.6 / 0.02) as usize;
        let thin = (1..steps).filter_map(|i| radius(tip + i as f32 * 0.02));
        let thin = thin.reduce(f32::min)?;
        let at = |from: f32| {
            let mut all = [0.0; MOST as usize];
            for (i, r) in all.iter_mut().enumerate() {
                let z = from + i as f32 * step;
                *r = radius(z)?.max(radius(z + wide)?);
            }
            Some(all)
        };
        let places = (2..steps).map(|i| tip + i as f32 * 0.02);
        let fits = places.filter_map(|from| Some((from, at(from)?)));
        let most = |r: &[f32; 3]| r.iter().copied().fold(0.0, f32::max);
        let mut best: Option<(f32, [f32; 3])> = None;
        for (from, radius) in fits {
            if most(&radius) < thin * 1.25 {
                best = Some((from, radius));
                break;
            }
            if best.as_ref().is_none_or(|b| most(&radius) < most(&b.1)) {
                best = Some((from, radius));
            }
        }
        best.map(|(from, radius)| Self {
            axis,
            wide,
            step,
            from,
            radius,
        })
    }

    fn rings(&self, count: u8) -> Mesh {
        let (mut points, mut normals, mut order) = (Vec::new(), Vec::new(), Vec::new());
        for i in 0..usize::from(count.min(MOST)) {
            let start = points.len() as u32;
            let front = self.from + i as f32 * self.step;
            for side in 0..=SIDES {
                let turn = side as f32 / SIDES as f32 * std::f32::consts::TAU;
                let out = Vec2::from_angle(turn);
                let at = self.axis + out * (self.radius[i] + OFF);
                points.extend([at.extend(front), at.extend(front + self.wide)]);
                normals.extend([out.extend(0.0); 2]);
            }
            for k in (0..SIDES as u32).map(|k| start + k * 2) {
                order.extend([k, k + 2, k + 1, k + 1, k + 2, k + 3]);
            }
        }
        Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, points)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
        .with_inserted_indices(Indices::U32(order))
    }
}

/// The radius at `z` of what lies round the axis, without what stands beside it, such as
/// a machine gun.
fn cut(tris: &[[Vec3; 3]], axis: Vec2, z: f32) -> Option<f32> {
    let mut far: Vec<f32> = Vec::new();
    for [a, b, c] in tris {
        for (p, q) in [(a, b), (b, c), (c, a)] {
            if (p.z <= z) != (q.z <= z) {
                let at = p.lerp(*q, (z - p.z) / (q.z - p.z));
                far.push(at.xy().distance(axis));
            }
        }
    }
    far.sort_by(f32::total_cmp);
    let mut radius = *far.first()?;
    for r in far {
        if r > radius + radius.max(0.025) {
            break;
        }
        radius = r;
    }
    (radius < 0.4).then_some(radius)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A barrel of this radius, with a muzzle brake and a machine gun beside it.
    fn gun(radius: f32) -> Vec<[Vec3; 3]> {
        let mut tris = Vec::new();
        let mut tube = |r: f32, from: f32, to: f32, x: f32| {
            let mesh = Mesh::from(Cylinder::new(r, to - from));
            let turn = Quat::from_rotation_x(std::f32::consts::FRAC_PI_2);
            let place = Transform::from_xyz(x, 0.0, (from + to) / 2.0).with_rotation(turn);
            triangles(&mesh.transformed_by(place), &mut tris);
        };
        tube(radius, -3.0, 0.0, 0.0);
        tube(radius * 1.8, -3.2, -2.9, 0.0);
        tube(0.015, -2.95, 0.0, 0.3);
        tris
    }

    #[test]
    fn rings_lie_behind_the_muzzle_brake() {
        let barrel = Barrel::find(&gun(0.06)).unwrap();
        assert!((-2.91..-2.8).contains(&barrel.from), "{barrel:?}");
        assert!(barrel.radius.iter().all(|r| (r - 0.06).abs() < 0.002));
        assert!(barrel.axis.length() < 1e-3);
        let mesh = barrel.rings(2);
        assert_eq!(mesh.count_vertices(), 2 * 2 * (SIDES + 1));
        // They face outwards.
        let mut tris = Vec::new();
        triangles(&mesh, &mut tris);
        for [a, b, c] in tris {
            let out = (b - a).cross(c - a);
            assert!(out.xy().dot(a.xy() + b.xy() + c.xy()) > 0.0);
        }
    }

    /// The first gun of a model file, as far as the exporter's files need it.
    fn model(file: &[u8]) -> Option<Vec<[Vec3; 3]>> {
        let long = u32::from_le_bytes(file[12..16].try_into().unwrap()) as usize;
        let all: serde_json::Value = serde_json::from_slice(&file[20..20 + long]).unwrap();
        let data = &file[28 + long..];
        let number = |v: &serde_json::Value| v.as_u64().unwrap_or(0) as usize;
        let bytes = |i: &serde_json::Value| {
            let a = &all["accessors"][number(i)];
            let view = &all["bufferViews"][number(&a["bufferView"])];
            let from = number(&view["byteOffset"]) + number(&a["byteOffset"]);
            let step = number(&view["byteStride"]);
            (number(&a["componentType"]), number(&a["count"]), step, from)
        };
        let node = (all["nodes"].as_array()?.iter()).find(|n| n["name"] == "gun-0")?;
        let mut tris = Vec::new();
        for part in all["meshes"][number(&node["mesh"])]["primitives"].as_array()? {
            let (_, _, step, from) = bytes(&part["attributes"]["POSITION"]);
            let (kind, count, _, order) = bytes(&part["indices"]);
            let wide = if kind == 5125 { 4 } else { 2 };
            let point = |i: usize| {
                let at = order + i * wide;
                let n = (0..wide).fold(0, |n, b| n | usize::from(data[at + b]) << (8 * b));
                let at = from + n * step.max(12);
                Vec3::from_array(std::array::from_fn(|k| {
                    f32::from_le_bytes(data[at + k * 4..at + k * 4 + 4].try_into().unwrap())
                }))
            };
            tris.extend((0..count / 3).map(|t| [0, 1, 2].map(|k| point(t * 3 + k))));
        }
        Some(tris)
    }

    #[test]
    fn every_gun_has_room_for_them() {
        let files =
            tanks_core::Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        for tank in &files.tanks {
            let id = &tank.shape.id;
            let file = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets/tanks/");
            let file = std::fs::read(format!("{file}{id}.glb")).unwrap();
            let Some(tris) = model(&file) else { continue };
            let barrel = Barrel::find(&tris).unwrap_or_else(|| panic!("{id}"));
            let bore = tank.shape.guns[0].caliber / 2000.0;
            let most = barrel.radius.iter().copied().fold(0.0, f32::max);
            assert!(
                most > bore * 0.3 && most < bore * 2.0 + 0.1,
                "{id}: {barrel:?}"
            );
        }
    }
}
