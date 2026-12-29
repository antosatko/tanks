//! The ground: textures of six kinds, blended for each pixel in `ground.wesl`.

use bevy::{
    asset::{RenderAssetUsages, embedded_asset},
    image::{
        CompressedImageFormats, ImageAddressMode, ImageFilterMode, ImageSampler,
        ImageSamplerDescriptor, ImageType,
    },
    mesh::{Indices, PrimitiveTopology},
    pbr::{ExtendedMaterial, MaterialExtension},
    prelude::*,
    render::render_resource::{AsBindGroup, Extent3d, ShaderType, TextureDimension, TextureFormat},
    shader::ShaderRef,
};
use tanks_core::GroundKind;

use super::Land;
use crate::{mips, mood::ground_color};

/// Height samples along one side of a piece of land.
const PIECE: usize = 64;
/// The textures in `assets/ground`, one below the other, and their mean colours.
const LAYERS: usize = 10;
const MEANS: [[f32; 3]; LAYERS] = [
    [0.611, 0.590, 0.366],
    [0.478, 0.382, 0.266],
    [0.320, 0.311, 0.284],
    [0.708, 0.622, 0.442],
    [0.783, 0.788, 0.789],
    [0.471, 0.471, 0.471],
    [0.345, 0.251, 0.153],
    [0.290, 0.286, 0.271],
    [0.549, 0.541, 0.510],
    [0.627, 0.608, 0.557],
];
const KINDS: [GroundKind; 6] = [
    GroundKind::Grass,
    GroundKind::Dirt,
    GroundKind::Road,
    GroundKind::Cobble,
    GroundKind::Field,
    GroundKind::Rock,
];

pub type GroundMaterial = ExtendedMaterial<StandardMaterial, Soil>;

#[derive(Asset, AsBindGroup, TypePath, Clone)]
pub struct Soil {
    #[uniform(100)]
    look: SoilLook,
    #[texture(101, dimension = "2d_array")]
    #[sampler(102)]
    colours: Handle<Image>,
    #[texture(103, dimension = "2d_array")]
    normals: Handle<Image>,
    /// How much there is of each kind: grass, dirt, road and cobbles; field, rock.
    #[texture(104)]
    #[sampler(105)]
    first: Handle<Image>,
    #[texture(106)]
    second: Handle<Image>,
}

#[derive(Clone, Copy, Default, ShaderType)]
struct SoilLook {
    /// By kind: what turns the texture's colour into the ground's, and the layer.
    tints: [Vec4; 6],
    /// By kind: metres to a tile, how rough it is, and how strong its bumps are.
    shapes: [Vec4; 6],
    /// Half the map's width, the water's level, whether fields have furrows, and
    /// how much paler or darker patches of the ground are.
    land: Vec4,
    /// What steep slopes show: colour and layer.
    cliff: Vec4,
    /// By kind: its mean colour.
    means: [Vec4; 6],
}

impl MaterialExtension for Soil {
    fn fragment_shader() -> ShaderRef {
        "embedded://tanks_game/land/ground.wesl".into()
    }
}

/// The textures of the ground, loaded once.
#[derive(Resource)]
struct Textures {
    colours: Handle<Image>,
    normals: Handle<Image>,
}

pub fn plugin(app: &mut App) {
    embedded_asset!(app, "ground.wesl");
    app.add_plugins(MaterialPlugin::<GroundMaterial>::default())
        .add_systems(Startup, load);
}

fn load(server: Res<AssetServer>, mut commands: Commands) {
    let folder = tanks_core::Assets::folder().join("ground");
    // In the background: there are many pixels to make mipmaps of.
    let start = |name: &str, srgb: bool| {
        let path = folder.join(name);
        server.add_async(async move { strip(&path, srgb) })
    };
    commands.insert_resource(Textures {
        colours: start("ground_albedo.webp", true),
        normals: start("ground_normal.webp", false),
    });
}

/// Reads textures that stand one below the other.
fn strip(path: &std::path::Path, srgb: bool) -> std::io::Result<Image> {
    let bytes = std::fs::read(path)?;
    let sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::Repeat,
        address_mode_v: ImageAddressMode::Repeat,
        mag_filter: ImageFilterMode::Linear,
        min_filter: ImageFilterMode::Linear,
        mipmap_filter: ImageFilterMode::Linear,
        anisotropy_clamp: 8,
        ..default()
    });
    let mut image = Image::from_buffer(
        &bytes,
        ImageType::Extension("webp"),
        CompressedImageFormats::NONE,
        srgb,
        sampler,
        RenderAssetUsages::RENDER_WORLD,
    )
    .map_err(std::io::Error::other)?;
    image
        .reinterpret_stacked_2d_as_array(LAYERS as u32)
        .map_err(std::io::Error::other)?;
    mips::fill_layers(&mut image);
    Ok(image)
}

/// Which texture shows a kind of ground: its layer, metres to a tile, how rough
/// it is and how strong its bumps are.
fn texture(look: &str, kind: GroundKind) -> (usize, f32, f32, f32) {
    use GroundKind::*;
    match (look, kind) {
        ("winter", Grass | Field) => (4, 6.0, 0.8, 1.0),
        ("winter", Rock) => (4, 11.0, 0.22, 0.35),
        ("desert", Grass | Field) => (3, 5.0, 0.95, 0.8),
        ("mine", Rock) => (1, 3.0, 0.75, 1.0),
        ("mine", Field) => (6, 5.0, 0.95, 1.0),
        (_, Grass) => (0, 5.0, 0.95, 1.0),
        (_, Dirt) => (1, 3.5, 0.95, 0.9),
        (_, Road) => (5, 4.0, 0.9, 1.0),
        (_, Cobble) => (8, 4.0, 0.8, 1.0),
        (_, Field) => (6, 4.0, 0.95, 1.0),
        (_, Rock) => (2, 6.0, 0.88, 1.0),
    }
}

fn tint(color: Vec3, layer: usize) -> Vec4 {
    let [r, g, b] = MEANS[layer];
    let mean = Color::srgb(r, g, b).to_linear().to_vec3();
    (color / mean).extend(layer as f32)
}

pub fn material(world: &mut World, land: &Land) -> Handle<GroundMaterial> {
    let mut look = SoilLook::default();
    for (i, kind) in KINDS.into_iter().enumerate() {
        let (layer, tile, rough, bumps) = texture(&land.look, kind);
        look.tints[i] = tint(ground_color(&land.look, kind), layer);
        look.means[i] = ground_color(&land.look, kind).extend(1.0);
        look.shapes[i] = Vec4::new(tile, rough, bumps, 0.0);
    }
    let furrows = !["winter", "desert", "mine"].contains(&land.look.as_str());
    look.land = Vec4::new(
        land.half,
        land.water.unwrap_or(-1e4),
        f32::from(furrows),
        if land.look == "winter" { 0.12 } else { 0.32 },
    );
    let cliff = match land.look.as_str() {
        "winter" => Vec3::new(0.2, 0.21, 0.23),
        "desert" => Vec3::new(0.34, 0.2, 0.115),
        "mine" => Vec3::new(0.1, 0.085, 0.07),
        _ => Vec3::new(0.2, 0.17, 0.13),
    };
    look.cliff = tint(cliff, 2);

    let [first, second] = weights(land);
    let mut images = world.resource_mut::<Assets<Image>>();
    let (first, second) = (images.add(first), images.add(second));
    let textures = world.resource::<Textures>();
    let soil = Soil {
        look,
        colours: textures.colours.clone(),
        normals: textures.normals.clone(),
        first,
        second,
    };
    world
        .resource_mut::<Assets<GroundMaterial>>()
        .add(GroundMaterial {
            base: StandardMaterial {
                perceptual_roughness: 0.95,
                reflectance: 0.2,
                ..default()
            },
            extension: soil,
        })
}

/// How much of each kind there is at each height sample, a little blurred so that
/// no edge shows the grid it was painted on.
fn weights(land: &Land) -> [Image; 2] {
    let n = land.size;
    let mut rows = [vec![0u8; n * n * 4], vec![0u8; n * n * 4]];
    for z in 0..n {
        for x in 0..n {
            let mut sums = [0u32; 6];
            for (dz, wz) in [(0, 1), (1, 2), (2, 1)] {
                for (dx, wx) in [(0, 1), (1, 2), (2, 1)] {
                    let near = |v: usize, d: usize| (v + d).saturating_sub(1).min(n - 1);
                    sums[land.kinds[near(z, dz) * n + near(x, dx)] as usize] += wz * wx;
                }
            }
            for (k, sum) in sums.into_iter().enumerate() {
                rows[k / 4][(z * n + x) * 4 + k % 4] = (sum * 255 / 16) as u8;
            }
        }
    }
    rows.map(|data| {
        let size = Extent3d {
            width: n as u32,
            height: n as u32,
            depth_or_array_layers: 1,
        };
        let mut image = Image::new(
            size,
            TextureDimension::D2,
            data,
            TextureFormat::Rgba8Unorm,
            RenderAssetUsages::RENDER_WORLD,
        );
        image.sampler = ImageSampler::linear();
        image
    })
}

/// The material that `beyond` shares.
#[derive(Resource, Clone)]
pub struct Shared(pub Handle<GroundMaterial>);

pub fn spawn(world: &mut World, land: &Land) -> Vec<Entity> {
    let soil = material(world, land);
    world.insert_resource(Shared(soil.clone()));
    let last = land.size - 1;
    let mut out = Vec::new();
    for z in (0..last).step_by(PIECE) {
        for x in (0..last).step_by(PIECE) {
            let mesh = piece(land, x, z);
            let mesh = world.resource_mut::<Assets<Mesh>>().add(mesh);
            out.push(
                world
                    .spawn((Mesh3d(mesh), MeshMaterial3d(soil.clone())))
                    .id(),
            );
        }
    }
    out
}

fn piece(land: &Land, x0: usize, z0: usize) -> Mesh {
    let n = land.size;
    let (x1, z1) = ((x0 + PIECE).min(n - 1), (z0 + PIECE).min(n - 1));
    let wide = (x1 - x0 + 1) as u32;
    let (mut points, mut normals) = (vec![], vec![]);
    for z in z0..=z1 {
        for x in x0..=x1 {
            let at = Vec2::new(x as f32, z as f32) * land.cell - land.half;
            points.push([at.x, land.heights[z * n + x], at.y]);
            normals.push(land.normals[z * n + x].to_array());
        }
    }
    mesh(points, normals, grid(wide, (z1 - z0) as u32))
}

/// The triangles of rows of `wide` points. Cells are split as the simulation does.
pub fn grid(wide: u32, rows: u32) -> Vec<u32> {
    let cells = (0..rows).flat_map(|z| (0..wide - 1).map(move |x| z * wide + x));
    cells
        .flat_map(|a| {
            let (b, c, d) = (a + 1, a + wide, a + wide + 1);
            [a, c, b, b, c, d]
        })
        .collect()
}

pub fn mesh(points: Vec<[f32; 3]>, normals: Vec<[f32; 3]>, indices: Vec<u32>) -> Mesh {
    Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, points)
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
    .with_inserted_indices(Indices::U32(indices))
}
