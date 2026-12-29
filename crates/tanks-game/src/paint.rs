//! What tanks wear. A model whose root has a [`Coat`] shows the look in it, or
//! the tank's own paint; changing the `Coat` paints it anew at once, as nothing is
//! baked for it. [`Burnt`] beside it makes a wreck. `paint.wesl` does the painting.

use std::collections::HashMap;

use bevy::{
    asset::{RenderAssetUsages, embedded_asset},
    gltf::GltfMaterialName,
    image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor},
    pbr::{ExtendedMaterial, MaterialExtension},
    prelude::*,
    render::render_resource::{AsBindGroup, Extent3d, ShaderType, TextureDimension, TextureFormat},
    shader::ShaderRef,
    world_serialization::WorldInstanceReady,
};
use tanks_core::{Look, Pattern};

use crate::mips;

pub type TankMaterial = ExtendedMaterial<StandardMaterial, Skin>;

/// The look on a tank's model, on the entity that has its `WorldAssetRoot`.
/// None is the tank's own paint.
#[derive(Component, Clone, Debug, Default, PartialEq)]
pub struct Coat(pub Option<Look>);

/// A tank that has burnt out.
#[derive(Component)]
pub struct Burnt;

/// A model with our material on it.
#[derive(Component)]
struct Dressed {
    materials: Vec<Handle<TankMaterial>>,
    /// Windows and lamps.
    glass: Vec<Entity>,
    /// An emblem that has yet to load.
    awaited: Option<Handle<Image>>,
}

#[derive(Asset, AsBindGroup, TypePath, Clone)]
#[data(50, Sheet, binding_array(101))]
#[bindless(index_table(range(50..54), binding(100)))]
pub struct Skin {
    sheet: Sheet,
    #[texture(51)]
    #[sampler(52)]
    number: Option<Handle<Image>>,
    #[texture(53)]
    emblem: Option<Handle<Image>>,
}

/// As `Coat` in `paint.wesl`.
#[derive(Clone, Copy, Default, ShaderType)]
struct Sheet {
    place: Vec4,
    colors: [Vec4; 4],
    look: Vec4,
    more: Vec4,
    ink: Vec4,
    marks: [Mat4; 4],
}

impl From<&Skin> for Sheet {
    fn from(skin: &Skin) -> Self {
        skin.sheet
    }
}

impl MaterialExtension for Skin {
    fn fragment_shader() -> ShaderRef {
        "embedded://tanks_game/paint.wesl".into()
    }
}

/// Numbers drawn before.
#[derive(Resource, Default)]
struct Numbers(HashMap<String, Handle<Image>>);

pub fn plugin(app: &mut App) {
    embedded_asset!(app, "paint.wesl");
    app.add_plugins(MaterialPlugin::<TankMaterial>::default())
        .init_resource::<Numbers>()
        .add_observer(dress)
        .add_systems(PostUpdate, (await_emblem, repaint).chain());
}

/// No place for a mark.
const NONE: [Mat4; 4] = [Mat4::ZERO; 4];

/// The node a mesh hangs on.
#[derive(Clone)]
struct Node {
    name: String,
    /// Where it stands at rest.
    at: Transform,
}

/// Puts our material on a model that has just loaded.
#[allow(clippy::type_complexity)]
fn dress(
    ready: On<WorldInstanceReady>,
    coats: Query<(), With<Coat>>,
    children: Query<&Children>,
    names: Query<(&Name, &Transform)>,
    parts: Query<(&GltfMaterialName, &MeshMaterial3d<StandardMaterial>)>,
    plain: Res<Assets<StandardMaterial>>,
    mut materials: ResMut<Assets<TankMaterial>>,
    mut commands: Commands,
) {
    let root = ready.entity;
    if !coats.contains(root) {
        return;
    }
    let start = Node {
        name: String::new(),
        at: Transform::IDENTITY,
    };
    let mut todo = vec![(root, start)];
    let mut meshes: Vec<(Entity, Node)> = Vec::new();
    let mut marks: HashMap<String, [Mat4; 4]> = HashMap::new();
    let mut glass = Vec::new();
    while let Some((entity, mut node)) = todo.pop() {
        // A mesh is named after its node too.
        if entity != root
            && !parts.contains(entity)
            && let Ok((name, at)) = names.get(entity)
        {
            if let Some(place) = mark(name) {
                marks.entry(node.name.clone()).or_insert(NONE)[place] = at.to_matrix().inverse();
            }
            let kind = name.split('-').next().unwrap_or_default();
            if ["hull", "turret", "gun", "wheel", "track"].contains(&kind) {
                node = Node {
                    name: name.to_string(),
                    at: node.at * *at,
                };
            }
        }
        if let Ok((material, _)) = parts.get(entity) {
            match material.0.as_str() {
                "glass" => glass.push(entity),
                _ => meshes.push((entity, node.clone())),
            }
        }
        if let Ok(below) = children.get(entity) {
            todo.extend(below.iter().map(|child| (child, node.clone())));
        }
    }
    let mut made: HashMap<String, Handle<TankMaterial>> = HashMap::new();
    for (entity, node) in meshes {
        let Ok((_, own)) = parts.get(entity) else {
            continue;
        };
        // All wheels are alike, and so are both belts.
        let kind = node.name.split('-').next().unwrap_or_default();
        let rolls = ["wheel", "track"].contains(&kind);
        let key = if rolls { kind } else { &node.name }.to_string();
        if !made.contains_key(&key) {
            let Some(base) = plain.get(&own.0).cloned() else {
                continue;
            };
            let about = if (node.at.rotation * Vec3::X).x < 0.0 {
                -1.0
            } else {
                1.0
            };
            let sheet = Sheet {
                place: node.at.translation.extend(about),
                more: Vec4::W * f32::from(!rolls),
                marks: marks.get(&node.name).copied().unwrap_or(NONE),
                ..default()
            };
            let skin = Skin {
                sheet,
                number: None,
                emblem: None,
            };
            let material = TankMaterial {
                base: StandardMaterial {
                    reflectance: 0.42,
                    ..base
                },
                extension: skin,
            };
            made.insert(key.clone(), materials.add(material));
        }
        commands
            .entity(entity)
            .remove::<MeshMaterial3d<StandardMaterial>>()
            .insert(MeshMaterial3d(made[&key].clone()));
    }
    commands.entity(root).insert(Dressed {
        materials: made.into_values().collect(),
        glass,
        awaited: None,
    });
}

/// The place in `Sheet::marks` of a node such as `mark-number-0`.
fn mark(name: &str) -> Option<usize> {
    let (kind, n) = name.strip_prefix("mark-")?.split_once('-')?;
    let n = n.parse().ok().filter(|n| *n < 2)?;
    match kind {
        "number" => Some(n),
        "emblem" => Some(2 + n),
        _ => None,
    }
}

/// Paints a tank again once its emblem is there.
fn await_emblem(mut tanks: Query<(&mut Dressed, &mut Coat)>, images: Res<Assets<Image>>) {
    for (mut dressed, mut coat) in &mut tanks {
        if dressed.awaited.as_ref().is_some_and(|e| images.contains(e)) {
            dressed.awaited = None;
            coat.set_changed();
        }
    }
}

#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn repaint(
    mut tanks: Query<
        (&mut Dressed, &Coat, Has<Burnt>),
        Or<(Changed<Coat>, Added<Dressed>, Added<Burnt>)>,
    >,
    server: Res<AssetServer>,
    mut materials: ResMut<Assets<TankMaterial>>,
    mut plain: ResMut<Assets<StandardMaterial>>,
    mut images: ResMut<Assets<Image>>,
    mut numbers: ResMut<Numbers>,
    mut commands: Commands,
) {
    for (mut dressed, Coat(look), burnt) in &mut tanks {
        let look = look.clone().map(Look::clean);
        let number = look.as_ref().filter(|l| !l.number.is_empty()).map(|l| {
            let text = l.number.to_uppercase();
            let new = || images.add(lettering(&text));
            numbers.0.entry(text.clone()).or_insert_with(new).clone()
        });
        let emblem = (look.as_ref())
            .filter(|l| !l.emblem.is_empty())
            .map(|l| server.load::<Image>(format!("emblems/{}.png", l.emblem)));
        // A material with a picture that is not there would not be drawn at all.
        let there = emblem.as_ref().is_none_or(|e| images.contains(e));
        let (emblem, awaited) = if there {
            (emblem, None)
        } else {
            (None, emblem)
        };
        dressed.awaited = awaited;
        for handle in &dressed.materials {
            let Some(mut material) = materials.get_mut(handle) else {
                continue;
            };
            let skin = &mut material.extension;
            skin.sheet.wear(look.as_ref());
            skin.sheet.more.z = f32::from(burnt);
            // Without a picture the texture is white: then there is to be no mark.
            for (i, there) in [&number, &number, &emblem, &emblem].into_iter().enumerate() {
                skin.sheet.marks[i].w_axis.w = f32::from(there.is_some());
            }
            (skin.number, skin.emblem) = (number.clone(), emblem.clone());
        }
        if burnt && !dressed.glass.is_empty() {
            let soot = plain.add(StandardMaterial {
                base_color: Color::srgb(0.05, 0.05, 0.05),
                perceptual_roughness: 0.9,
                ..default()
            });
            for pane in &dressed.glass {
                commands.entity(*pane).insert(MeshMaterial3d(soot.clone()));
            }
        }
    }
}

impl Sheet {
    fn wear(&mut self, look: Option<&Look>) {
        self.more.y = f32::from(look.is_some());
        let Some(look) = look else { return };
        let light = |[r, g, b]: [u8; 3]| Color::srgb_u8(r, g, b).to_linear().to_vec3();
        for (to, from) in self.colors.iter_mut().zip(&look.colors) {
            *to = light(*from).extend(0.0);
        }
        self.colors[0].w = look.colors.len() as f32;
        let pattern = match look.pattern {
            Pattern::Plain => 0.0,
            Pattern::Patches => 1.0,
            Pattern::Splinter => 2.0,
            Pattern::Stripes => 3.0,
            Pattern::Spots => 4.0,
            Pattern::Winter => 5.0,
        };
        self.look = Vec4::new(pattern, look.scale, look.wear, look.dirt);
        self.more.x = look.gloss;
        // White on dark paint, black on light.
        let bright = light(look.colors[0]).dot(Vec3::new(0.2, 0.7, 0.1));
        let whitewashed = look.pattern == Pattern::Winter && look.colors.len() > 1;
        self.ink = Vec3::splat(if bright > 0.3 || whitewashed {
            0.02
        } else {
            0.62
        })
        .extend(1.0);
    }
}

// --- numbers ------------------------------------------------------------------

/// Strokes of each letter through points `xy`, 4 wide and 6 high.
const GLYPHS: [(char, &str); 36] = [
    ('0', "01 05 16 36 45 41 30 10 01"),
    ('1', "05 26 20"),
    ('2', "05 16 36 45 44 00 40"),
    ('3', "05 16 36 45 44 33 13,33 42 41 30 10 01"),
    ('4', "30 36 02 42"),
    ('5', "46 06 03 33 42 41 30 10 01"),
    ('6', "45 36 16 05 01 10 30 41 42 33 03"),
    ('7', "06 46 10"),
    ('8', "13 04 05 16 36 45 44 33 13 02 01 10 30 41 42 33"),
    ('9', "01 10 30 41 45 36 16 05 04 13 43"),
    ('A', "00 04 26 44 40,02 42"),
    ('B', "03 33 44 45 36 06 00 30 41 42 33"),
    ('C', "45 36 16 05 01 10 30 41"),
    ('D', "00 06 26 44 42 20 00"),
    ('E', "46 06 00 40,03 33"),
    ('F', "46 06 00,03 33"),
    ('G', "45 36 16 05 01 10 30 41 43 23"),
    ('H', "00 06,40 46,03 43"),
    ('I', "20 26"),
    ('J', "46 41 30 10 01"),
    ('K', "00 06,46 03 40"),
    ('L', "06 00 40"),
    ('M', "00 06 23 46 40"),
    ('N', "00 06 40 46"),
    ('O', "01 05 16 36 45 41 30 10 01"),
    ('P', "00 06 36 45 44 33 03"),
    ('Q', "01 05 16 36 45 41 30 10 01,22 40"),
    ('R', "00 06 36 45 44 33 03,23 40"),
    ('S', "45 36 16 05 04 13 33 42 41 30 10 01"),
    ('T', "06 46,26 20"),
    ('U', "06 01 10 30 41 46"),
    ('V', "06 20 46"),
    ('W', "06 10 24 30 46"),
    ('X', "00 46,06 40"),
    ('Y', "06 23 46,23 20"),
    ('Z', "06 46 00 40"),
];

/// Up to four letters, three times as wide as high, white with their shape in the alpha.
fn lettering(text: &str) -> Image {
    const SIZE: [usize; 2] = [384, 128];
    const STEP: f32 = 5.6;
    let mut lines: Vec<[Vec2; 2]> = Vec::new();
    let start = (text.chars().count() as f32 * STEP - (STEP - 4.0)) / -2.0;
    for (i, letter) in text.chars().enumerate() {
        let Some((_, strokes)) = GLYPHS.iter().find(|g| g.0 == letter) else {
            continue;
        };
        for stroke in strokes.split(',') {
            let points: Vec<Vec2> = (stroke.split(' ').map(str::as_bytes))
                .map(|p| Vec2::new(f32::from(p[0] - b'0'), f32::from(p[1] - b'0')))
                .map(|p| p + Vec2::new(start + i as f32 * STEP, -3.0))
                .collect();
            lines.extend(points.windows(2).map(|w| [w[0], w[1]]));
        }
    }
    // Pixels to a unit, so that four letters fill the width.
    let dense = SIZE[0] as f32 / (4.0 * STEP + 0.6);
    let mut data = Vec::with_capacity(SIZE[0] * SIZE[1] * 4);
    for y in 0..SIZE[1] {
        for x in 0..SIZE[0] {
            let at = Vec2::new(
                x as f32 + 0.5 - SIZE[0] as f32 / 2.0,
                SIZE[1] as f32 / 2.0 - y as f32 - 0.5,
            ) / dense;
            let near = lines.iter().map(|[a, b]| {
                let along = (*b - *a) / (*b - *a).length_squared();
                at.distance(*a + (*b - *a) * (at - *a).dot(along).clamp(0.0, 1.0))
            });
            let inside = (0.5 - near.fold(9.0, f32::min)) * dense + 0.5;
            data.extend([255, 255, 255, (inside.clamp(0.0, 1.0) * 255.0) as u8]);
        }
    }
    let size = Extent3d {
        width: SIZE[0] as u32,
        height: SIZE[1] as u32,
        depth_or_array_layers: 1,
    };
    let mut image = Image::new(
        size,
        TextureDimension::D2,
        data,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    );
    mips::fill_layers(&mut image);
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        mipmap_filter: ImageFilterMode::Linear,
        anisotropy_clamp: 8,
        ..ImageSamplerDescriptor::linear()
    });
    image
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn marks_have_their_places() {
        assert_eq!(mark("mark-number-1"), Some(1));
        assert_eq!(mark("mark-emblem-0"), Some(2));
        assert_eq!(mark("mark-emblem-2"), None);
        assert_eq!(mark("turret-0"), None);
    }

    #[test]
    fn a_number_is_drawn_in_the_middle() {
        let image = lettering("1");
        let data = image.data.unwrap();
        let alpha = |x: usize, y: usize| data[(y * 384 + x) * 4 + 3];
        assert_eq!(alpha(192, 64), 255);
        assert_eq!((alpha(20, 64), alpha(364, 64)), (0, 0));
        assert!(GLYPHS.iter().all(|(c, _)| c.is_ascii_alphanumeric()));
    }
}
