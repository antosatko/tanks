//! What makes the land look like land: the ground with its textures, the grass
//! on it, the water, the sky, and the country beyond the edge of the map. None
//! of it matters to the battle.

mod beyond;
mod grass;
mod ground;
mod sky;
mod water;

use bevy::prelude::*;
use tanks_sim::Ground;

use crate::{Screen, mood::Mood};

pub fn plugin(app: &mut App) {
    app.add_plugins((ground::plugin, grass::plugin, sky::plugin, water::plugin));
}

/// Everything there is to draw of the land itself.
pub fn spawn(commands: &mut Commands, ground: &Ground, mood: &Mood) {
    let here = DespawnOnExit(Screen::Battle);
    // Each makes its own from the world, when the commands are applied.
    let land = std::sync::Arc::new(Land::new(ground, mood));
    for part in [
        ground::spawn as fn(&mut World, &Land) -> Vec<Entity>,
        beyond::spawn,
        sky::spawn,
        water::spawn,
    ] {
        let (land, here) = (land.clone(), here.clone());
        commands.queue(move |world: &mut World| {
            for entity in part(world, &land) {
                world.entity_mut(entity).insert(here.clone());
            }
        });
    }
}

/// What the parts need to know of the map.
struct Land {
    look: String,
    size: usize,
    cell: f32,
    half: f32,
    water: Option<f32>,
    heights: Vec<f32>,
    normals: Vec<Vec3>,
    /// Indices into `GroundKind`'s order.
    kinds: Vec<u8>,
    mood: Mood,
    /// Towards the sun.
    sun: Vec3,
}

impl Land {
    fn new(ground: &Ground, mood: &Mood) -> Self {
        let map = &ground.map;
        let at = |i: usize| {
            Vec2::new((i % map.size) as f32, (i / map.size) as f32) * map.cell - map.half()
        };
        let turn = Quat::from_euler(
            EulerRot::YXZ,
            map.sun.yaw.to_radians(),
            -map.sun.pitch.to_radians(),
            0.0,
        );
        Self {
            look: map.look.clone(),
            size: map.size,
            cell: map.cell,
            half: map.half(),
            water: map.water,
            heights: map.heights.clone(),
            normals: (0..map.size * map.size)
                .map(|i| ground.normal(at(i)))
                .collect(),
            kinds: (map.kinds.iter())
                .map(|k| map.ground.kinds[*k as usize] as u8)
                .collect(),
            mood: mood.clone(),
            sun: turn * Vec3::Z,
        }
    }
}

/// Smooth noise between 0 and 1, a knot to each unit.
fn noise(p: Vec2) -> f32 {
    let knot = |x: f32, z: f32| {
        let mut h = (x as i32 as u32).wrapping_mul(1_597_334_677)
            ^ (z as i32 as u32).wrapping_mul(3_812_015_801);
        h = (h ^ (h >> 16)).wrapping_mul(0x7feb_352d);
        h = (h ^ (h >> 15)).wrapping_mul(0x846c_a68b);
        (h ^ (h >> 16)) as f32 / u32::MAX as f32
    };
    let i = p.floor();
    let f = p - i;
    let u = f * f * (3.0 - 2.0 * f);
    let top = knot(i.x, i.y).lerp(knot(i.x + 1.0, i.y), u.x);
    let low = knot(i.x, i.y + 1.0).lerp(knot(i.x + 1.0, i.y + 1.0), u.x);
    top.lerp(low, u.y)
}

fn smooth(low: f32, high: f32, v: f32) -> f32 {
    let t = ((v - low) / (high - low)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}
