//! The water: clear at the shore, dark where it is deep, with small waves.

use bevy::{
    asset::embedded_asset,
    light::NotShadowCaster,
    pbr::{ExtendedMaterial, MaterialExtension},
    prelude::*,
    render::render_resource::{AsBindGroup, ShaderType},
    shader::ShaderRef,
};

use super::{Land, beyond, ground};

type WaterMaterial = ExtendedMaterial<StandardMaterial, Waves>;

#[derive(Asset, AsBindGroup, TypePath, Clone)]
struct Waves {
    #[uniform(100)]
    look: WaveLook,
}

#[derive(Clone, Copy, ShaderType)]
struct WaveLook {
    /// The sky that it mirrors, low and high.
    horizon: Vec4,
    zenith: Vec4,
}

impl MaterialExtension for Waves {
    fn fragment_shader() -> ShaderRef {
        "embedded://tanks_game/land/water.wesl".into()
    }
}

pub fn plugin(app: &mut App) {
    embedded_asset!(app, "water.wesl");
    app.add_plugins(MaterialPlugin::<WaterMaterial>::default());
}

pub fn spawn(world: &mut World, land: &Land) -> Vec<Entity> {
    let Some(level) = land.water else {
        return vec![];
    };
    // Every second height sample, and one far out on each side.
    let last = land.size - 1;
    let mut at: Vec<f32> = (0..=last)
        .step_by(2)
        .map(|i| i as f32 * land.cell - land.half)
        .collect();
    let out = land.half + beyond::REACH;
    at.insert(0, -out);
    at.push(out);
    let wide = at.len();
    let (mut points, mut depths) = (Vec::new(), Vec::new());
    for z in &at {
        for x in &at {
            let cell = |v: f32| (((v + land.half) / land.cell).max(0.0) as usize).min(last);
            let depth = level - land.heights[cell(*z) * land.size + cell(*x)];
            points.push([*x, level, *z]);
            depths.push([depth.clamp(-1.0, 4.0), 0.0, 0.0, 1.0]);
        }
    }
    // Only where there is water, or may be under the smooth edge of the land.
    let wet = |i: u32| depths[i as usize][0] > -0.9;
    let indices = ground::grid(wide as u32, wide as u32 - 1);
    let indices = (indices.chunks_exact(3))
        .filter(|t| t.iter().any(|i| wet(*i)))
        .flatten()
        .copied()
        .collect();
    let normals = vec![[0.0, 1.0, 0.0]; points.len()];
    let mesh = ground::mesh(points, normals, indices)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, depths);
    let mesh = world.resource_mut::<Assets<Mesh>>().add(mesh);
    let rgb = |c: Color| c.to_linear().to_vec3().extend(1.0);
    let material = world
        .resource_mut::<Assets<WaterMaterial>>()
        .add(WaterMaterial {
            base: StandardMaterial {
                base_color: land.mood.water,
                perceptual_roughness: 0.12,
                alpha_mode: AlphaMode::Blend,
                ..default()
            },
            extension: Waves {
                look: WaveLook {
                    horizon: rgb(land.mood.sky),
                    zenith: rgb(land.mood.zenith),
                },
            },
        });
    let sheet = (Mesh3d(mesh), MeshMaterial3d(material), NotShadowCaster);
    vec![world.spawn(sheet).id()]
}
