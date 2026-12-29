//! The country round the map: the land goes on as hills with woods on them, or as
//! open water where the map ends in water.

use bevy::{light::NotShadowCaster, prelude::*};
use tanks_sim::geom::Dice;

use super::{Land, ground, noise, smooth};

/// Metres that it reaches past the edge.
pub const REACH: f32 = 1700.0;
/// Metres from the edge to each ring of points.
const RINGS: [f32; 16] = [
    0.0, 5.0, 12.0, 24.0, 42.0, 68.0, 105.0, 155.0, 220.0, 300.0, 400.0, 530.0, 700.0, 930.0,
    1250.0, REACH,
];

/// How the hills are: how high, and what wood stands on them.
struct Country {
    high: f32,
    /// How much of the land is wood, and which textures of leaves it has.
    wood: f32,
    leaves: &'static [&'static str],
}

fn country(look: &str) -> Country {
    let (high, wood, leaves): (_, _, &[&str]) = match look {
        "winter" => (150.0, 0.6, &["leaves-pine", "leaves-pine-snow"]),
        "desert" => (55.0, 0.0, &[]),
        "mine" => (45.0, 0.35, &["leaves-oak", "leaves-pine"]),
        "night" => (40.0, 0.35, &["leaves-oak"]),
        _ => (80.0, 0.5, &["leaves-oak", "leaves-pine"]),
    };
    Country { high, wood, leaves }
}

struct Hills<'a> {
    land: &'a Land,
    /// The level the hills rise from, and how high they are.
    base: f32,
    high: f32,
}

impl Hills<'_> {
    /// The land's height at the edge, on the way from the middle to a place.
    fn edge(&self, p: Vec2) -> f32 {
        let q = p * self.land.half / p.abs().max_element();
        let last = self.land.size - 1;
        let at =
            ((q + self.land.half) / self.land.cell).clamp(Vec2::ZERO, Vec2::splat(last as f32));
        let i = at.floor().min(Vec2::splat(last as f32 - 1.0));
        let f = at - i;
        let h = |x: usize, z: usize| self.land.heights[z * self.land.size + x];
        let (x, z) = (i.x as usize, i.y as usize);
        let top = h(x, z).lerp(h(x + 1, z), f.x);
        top.lerp(h(x, z + 1).lerp(h(x + 1, z + 1), f.x), f.y)
    }

    fn height(&self, p: Vec2) -> f32 {
        let away = (p.abs().max_element() - self.land.half).max(0.0);
        let edge = self.edge(p);
        let rise = noise(p / 330.0 + 5.3) * 0.62 + noise(p / 140.0) * 0.28 + noise(p / 55.0) * 0.1;
        let hill = self.base + self.high * smooth(0.18, 0.95, rise) * smooth(20.0, 800.0, away);
        let mut far = hill + noise(p / 37.0) * 3.0;
        if let Some(level) = self.land.water {
            // A river runs on, and so does the sea.
            far = (level - 3.0).lerp(far, smooth(level - 1.0, level + 1.0, edge));
        }
        edge.lerp(far, smooth(0.0, 260.0, away))
    }
}

pub fn spawn(world: &mut World, land: &Land) -> Vec<Entity> {
    let country = country(&land.look);
    let n = land.size;
    let rim = (0..n).flat_map(|i| [i, (n - 1) * n + i, i * n, i * n + n - 1]);
    let mean = rim.map(|i| land.heights[i]).sum::<f32>() / (4 * n) as f32;
    let hills = Hills {
        land,
        base: mean.max(land.water.map_or(f32::MIN, |w| w + 2.0)),
        high: country.high,
    };
    let mut out = vec![rings(world, &hills)];
    for (k, name) in country.leaves.iter().enumerate() {
        out.extend(wood(world, &hills, &country, name, k));
    }
    out
}

fn rings(world: &mut World, hills: &Hills) -> Entity {
    let land = hills.land;
    let last = land.size - 1;
    // Once round, a point to each height sample of the edge.
    let side = |i: usize| i as f32 * land.cell - land.half;
    let round: Vec<Vec2> = (0..4 * last)
        .map(|i| {
            let along = side(i % last);
            match i / last {
                0 => Vec2::new(along, -land.half),
                1 => Vec2::new(land.half, along),
                2 => Vec2::new(-along, land.half),
                _ => Vec2::new(-land.half, -along),
            }
        })
        .collect();
    let wide = round.len();
    let mut points = Vec::with_capacity(wide * RINGS.len());
    for away in RINGS {
        for p in &round {
            let p = *p * (1.0 + away / land.half);
            points.push(Vec3::new(p.x, hills.height(p), p.y));
        }
    }
    let at = |ring: usize, i: usize| points[ring * wide + i % wide];
    let mut normals = Vec::with_capacity(points.len());
    for ring in 0..RINGS.len() {
        for i in 0..wide {
            if ring == 0 {
                let cell = (round[i] + land.half) / land.cell;
                let (x, z) = (cell.x.round() as usize, cell.y.round() as usize);
                normals.push(land.normals[z * land.size + x].to_array());
                continue;
            }
            // Over a few points, as they stand close along the rings.
            let along = at(ring, i + 4) - at(ring, i + wide - 4);
            let across = at((ring + 1).min(RINGS.len() - 1), i) - at(ring - 1, i);
            let up = along.cross(across).normalize_or(Vec3::Y);
            normals.push((up * up.y.signum()).to_array());
        }
    }
    let mut indices = Vec::new();
    for ring in 0..RINGS.len() - 1 {
        for i in 0..wide {
            let j = (i + 1) % wide;
            let [a, b] = [i, j].map(|k| (ring * wide + k) as u32);
            let [c, d] = [a, b].map(|k| k + wide as u32);
            indices.extend([a, b, c, b, d, c]);
        }
    }
    let points = points.into_iter().map(|p| p.to_array()).collect();
    let mesh = ground::mesh(points, normals, indices);
    let mesh = world.resource_mut::<Assets<Mesh>>().add(mesh);
    let soil = world.resource::<ground::Shared>().0.clone();
    world
        .spawn((Mesh3d(mesh), MeshMaterial3d(soil), NotShadowCaster))
        .id()
}

/// Trees too far off to see that each is two crossed pictures of a sprig.
fn wood(
    world: &mut World,
    hills: &Hills,
    country: &Country,
    leaves: &str,
    k: usize,
) -> Vec<Entity> {
    const STEP: f32 = 13.0;
    let land = hills.land;
    let picture = world
        .resource::<AssetServer>()
        .load(format!("props/textures/{leaves}.png"));
    let material = world
        .resource_mut::<Assets<StandardMaterial>>()
        .add(StandardMaterial {
            base_color_texture: Some(picture),
            alpha_mode: AlphaMode::Mask(0.5),
            cull_mode: None,
            perceptual_roughness: 1.0,
            reflectance: 0.1,
            ..default()
        });
    let tint = match (land.look.as_str(), leaves) {
        (_, "leaves-pine-snow") => Vec3::new(0.8, 0.84, 0.9),
        ("autumn", "leaves-oak") => Vec3::new(0.85, 0.42, 0.25),
        ("evening", _) => Vec3::new(0.5, 0.42, 0.35),
        (_, "leaves-pine") => Vec3::new(0.28, 0.36, 0.3),
        _ => Vec3::new(0.34, 0.4, 0.3),
    };
    let mut dice = Dice::new(31 + k as u64);
    let cells = ((land.half + 900.0) / STEP) as i32;
    // A mesh to each quarter, so that not all are drawn at once.
    type Heap = (
        Vec<[f32; 3]>,
        Vec<[f32; 3]>,
        Vec<[f32; 2]>,
        Vec<[f32; 4]>,
        Vec<u32>,
    );
    let mut quarters: [Heap; 4] = default();
    for z in -cells..=cells {
        for x in -cells..=cells {
            let shift = Vec2::new(dice.unit(), dice.unit());
            let (size, luck, shade) = (dice.unit(), dice.unit(), dice.range(0.7, 1.1));
            let p = (Vec2::new(x as f32, z as f32) + shift) * STEP;
            let away = p.abs().max_element() - land.half;
            if away < 28.0 {
                continue;
            }
            let thick = noise(p / 170.0 + 11.0) * 0.75 + noise(p / 45.0) * 0.25;
            // Kinds of trees keep to themselves, more or less.
            let own = noise(p / 90.0 + 50.0) > 0.5;
            let odd = country.leaves.len() > 1 && (own == (k == 0)) == (luck < 0.85);
            if thick < 1.0 - country.wood * 0.95 || odd && country.leaves.len() > 1 {
                continue;
            }
            let y = hills.height(p);
            if land.water.is_some_and(|w| y < w + 0.8) {
                continue;
            }
            let tall = 7.0 + 7.0 * size;
            let (points, normals, uvs, colors, indices) =
                &mut quarters[usize::from(p.x > 0.0) + 2 * usize::from(p.y > 0.0)];
            for turn in [0.0, 1.57f32] {
                let side = Vec2::from_angle(turn + luck * 3.0) * tall * 0.55;
                let start = points.len() as u32;
                for (s, up) in [(-1.0, 0.0), (1.0, 0.0), (1.0, 1.0), (-1.0, 1.0)] {
                    points.push([p.x + side.x * s, y - 0.7 + tall * up, p.y + side.y * s]);
                    normals.push(
                        Vec3::new(side.x * s * 0.06, 1.0, side.y * s * 0.06)
                            .normalize()
                            .to_array(),
                    );
                    uvs.push([0.5 + 0.5 * s, 1.0 - up]);
                    let c = tint * shade * (0.55 + 0.45 * up);
                    colors.push(c.extend(1.0).to_array());
                }
                indices.extend([0, 1, 2, 0, 2, 3].map(|i| i + start));
            }
        }
    }
    let filled = quarters.into_iter().filter(|q| !q.0.is_empty());
    filled
        .map(|(points, normals, uvs, colors, indices)| {
            let mesh = ground::mesh(points, normals, indices)
                .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uvs)
                .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colors);
            let mesh = world.resource_mut::<Assets<Mesh>>().add(mesh);
            world
                .spawn((
                    Mesh3d(mesh),
                    MeshMaterial3d(material.clone()),
                    NotShadowCaster,
                ))
                .id()
        })
        .collect()
}
