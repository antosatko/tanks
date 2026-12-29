//! Mipmaps for the models' textures: image files carry none, and brick and
//! roof tiles without them shimmer in the distance, as leaves do.

use std::collections::{HashSet, VecDeque};

use bevy::{
    image::{ImageAddressMode, ImageFilterMode, ImageSampler, ImageSamplerDescriptor},
    prelude::*,
    render::render_resource::{TextureDimension, TextureFormat},
    tasks::{AsyncComputeTaskPool, Task, block_on, poll_once},
};

use crate::paint::TankMaterial;

pub fn plugin(app: &mut App) {
    app.add_systems(Update, add);
}

/// A tank's texture being filled in the background: they are large.
type Work = (AssetId<Image>, Task<Image>);

fn add(
    mut events: MessageReader<AssetEvent<Image>>,
    mut images: ResMut<Assets<Image>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut skins: ResMut<Assets<TankMaterial>>,
    mut work: Local<Vec<Work>>,
    mut waiting: Local<VecDeque<AssetId<Image>>>,
    mut filled: Local<HashSet<AssetId<Image>>>,
    server: Res<AssetServer>,
) {
    waiting.extend(events.read().filter_map(|e| match e {
        AssetEvent::Added { id } => Some(*id),
        _ => None,
    }));
    // A few at a time, so that loading a map does not stop the picture.
    let mut done = 0;
    while done < 2
        && let Some(id) = waiting.pop_front()
    {
        let path = server.get_path(id);
        let below = |folder: &str| (path.as_ref()).is_some_and(|p| p.path().starts_with(folder));
        if below("tanks") {
            if let Some(image) = images.get(id).filter(|i| wanted(i, true)) {
                let mut image = image.clone();
                let task = AsyncComputeTaskPool::get().spawn(async move {
                    fill(&mut image, false);
                    image
                });
                work.push((id, task));
            }
            continue;
        }
        // Pictures of the interface are drawn as they are.
        let model = below("props");
        if images.get(id).is_some_and(|i| wanted(i, model))
            && let Some(mut image) = images.get_mut(id)
        {
            fill(&mut image, true);
            filled.insert(id);
            done += 1;
        }
    }
    work.retain_mut(|(id, task)| {
        let Some(image) = block_on(poll_once(task)) else {
            return true;
        };
        if let Some(mut old) = images.get_mut(*id) {
            *old = image;
            filled.insert(*id);
        }
        false
    });
    // A material already on the graphics card still shows the picture as it was.
    if waiting.is_empty() && !filled.is_empty() {
        let shown: Vec<_> = (materials.iter())
            .filter(|(_, m)| textures(m).any(|t| filled.contains(&t.id())))
            .map(|(id, _)| id)
            .collect();
        for id in shown {
            if let Some(mut material) = materials.get_mut(id) {
                // Writing to it has it sent anew.
                let _ = &mut *material;
            }
        }
        let shown: Vec<_> = (skins.iter())
            .filter(|(_, m)| textures(&m.base).any(|t| filled.contains(&t.id())))
            .map(|(id, _)| id)
            .collect();
        for id in shown {
            if let Some(mut skin) = skins.get_mut(id) {
                let _ = &mut *skin;
            }
        }
        filled.clear();
    }
}

fn textures(m: &StandardMaterial) -> impl Iterator<Item = &Handle<Image>> {
    [
        &m.base_color_texture,
        &m.normal_map_texture,
        &m.metallic_roughness_texture,
        &m.occlusion_texture,
        &m.emissive_texture,
    ]
    .into_iter()
    .flatten()
}

/// Opaque colour or surface textures, and the leaves of the models.
fn wanted(image: &Image, model: bool) -> bool {
    let d = &image.texture_descriptor;
    let known = [TextureFormat::Rgba8UnormSrgb, TextureFormat::Rgba8Unorm].contains(&d.format);
    known
        && d.dimension == TextureDimension::D2
        && d.mip_level_count == 1
        && d.size.depth_or_array_layers == 1
        && d.size.width.min(d.size.height) >= 32
        && (image.data.as_ref()).is_some_and(|data| model || solid(data))
}

fn solid(data: &[u8]) -> bool {
    data.chunks_exact(4 * 7).all(|texel| texel[3] > 250)
}

/// The share of a level that is drawn, with the cut-off at half.
fn cover(level: &[u8]) -> f32 {
    let drawn = level.chunks_exact(4).filter(|t| t[3] >= 128).count();
    drawn as f32 / (level.len() / 4) as f32
}

/// Averaging thins out leaves: this makes as much of a level drawn as there is of
/// the whole picture.
fn thicken(level: &mut [u8], share: f32) {
    let mut alpha: Vec<u8> = level.chunks_exact(4).map(|t| t[3]).collect();
    alpha.sort_unstable();
    let i = ((1.0 - share) * alpha.len() as f32) as usize;
    let edge = alpha[i.min(alpha.len() - 1)].max(1) as f32;
    for texel in level.chunks_exact_mut(4) {
        texel[3] = (texel[3] as f32 * 128.0 / edge).min(255.0) as u8;
    }
}

/// Gives a picture its smaller levels; it may have holes if `leaves`.
fn fill(image: &mut Image, leaves: bool) {
    let Some(level) = image.data.take() else {
        return;
    };
    let size = image.texture_descriptor.size;
    let srgb = image.texture_descriptor.format.is_srgb();
    let leaves = leaves && !solid(&level);
    let (all, levels) = shrink(
        level,
        size.width as usize,
        size.height as usize,
        srgb,
        leaves,
    );
    image.data = Some(all);
    image.texture_descriptor.mip_level_count = levels;
    let mut sampler = match &image.sampler {
        ImageSampler::Descriptor(d) => d.clone(),
        ImageSampler::Default => ImageSamplerDescriptor {
            address_mode_u: ImageAddressMode::Repeat,
            address_mode_v: ImageAddressMode::Repeat,
            ..ImageSamplerDescriptor::linear()
        },
    };
    sampler.mipmap_filter = ImageFilterMode::Linear;
    sampler.anisotropy_clamp = 8;
    (sampler.mag_filter, sampler.min_filter) = (ImageFilterMode::Linear, ImageFilterMode::Linear);
    image.sampler = ImageSampler::Descriptor(sampler);
}

/// The same for each layer of an array, whose alpha is a number like the others.
pub fn fill_layers(image: &mut Image) {
    let Some(data) = image.data.take() else {
        return;
    };
    let size = image.texture_descriptor.size;
    let srgb = image.texture_descriptor.format.is_srgb();
    let (w, h) = (size.width as usize, size.height as usize);
    let mut all = Vec::with_capacity(data.len() * 4 / 3 + 64);
    for layer in data.chunks_exact(w * h * 4) {
        let (levels, count) = shrink(layer.to_vec(), w, h, srgb, false);
        all.extend(levels);
        image.texture_descriptor.mip_level_count = count;
    }
    image.data = Some(all);
}

/// A picture with all its smaller levels behind it, and how many there are.
fn shrink(
    mut level: Vec<u8>,
    mut w: usize,
    mut h: usize,
    srgb: bool,
    leaves: bool,
) -> (Vec<u8>, u32) {
    // Squaring is near enough to linear light for an average.
    let light: Vec<f32> = (0..256)
        .map(|v| if srgb { (v * v) as f32 } else { v as f32 })
        .collect();
    let mut all = level.clone();
    let mut levels = 1;
    let leaves = leaves.then(|| cover(&level));
    while w > 1 || h > 1 {
        let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
        let mut next = Vec::with_capacity(nw * nh * 4);
        for y in 0..nh {
            let rows = [(2 * y).min(h - 1) * w, (2 * y + 1).min(h - 1) * w];
            for x in 0..nw {
                let columns = [(2 * x).min(w - 1), (2 * x + 1).min(w - 1)];
                if leaves.is_some() {
                    // What is not drawn must not darken the edges of what is.
                    let (mut sum, mut weight) = ([0.0; 3], 0.0);
                    for row in rows {
                        for column in columns {
                            let texel = &level[(row + column) * 4..][..4];
                            let a = texel[3] as f32 + 0.01;
                            weight += a;
                            for c in 0..3 {
                                sum[c] += light[texel[c] as usize] * a;
                            }
                        }
                    }
                    next.extend(sum.map(|v| {
                        let mean = v / weight;
                        if srgb { mean.sqrt() } else { mean }.round() as u8
                    }));
                    next.push((weight / 4.0).round().min(255.0) as u8);
                    continue;
                }
                for c in 0..4 {
                    let mut sum = 0.0;
                    for row in rows {
                        for column in columns {
                            sum += light[level[(row + column) * 4 + c] as usize];
                        }
                    }
                    let mean = sum / 4.0;
                    next.push(if srgb { mean.sqrt() } else { mean }.round() as u8);
                }
            }
        }
        if let Some(share) = leaves {
            // The levels after this one are made from what it was before.
            let mut thick = next.clone();
            thicken(&mut thick, share);
            all.extend_from_slice(&thick);
        } else {
            all.extend_from_slice(&next);
        }
        (level, w, h) = (next, nw, nh);
        levels += 1;
    }
    (all, levels)
}
