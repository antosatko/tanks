//! A tank's paint. The model brings the finished colour of its own paint and masks:
//! where there is paint and how light each plate is, where the paint wears off first
//! and where dirt gathers. With a look of the player's, the colour is made anew from
//! those; `tools/sprocket/bake.py` does the same for the tank's own.

@if(BINDLESS)
import bevy_render::bindless::{bindless_samplers_filtering, bindless_textures_2d};
import bevy_pbr::render::{
    pbr_bindings,
    pbr_fragment::pbr_input_from_standard_material,
    mesh_functions::{get_world_from_local, get_tag},
    mesh_bindings::mesh,
    mesh_view_bindings::view,
    forward_io::{VertexOutput, FragmentOutput},
    pbr_functions::{apply_pbr_lighting, main_pass_post_lighting_processing},
};

struct Coat {
    // Where the part's node stands when the tank is at rest, and -1 if it is turned about.
    place: vec4<f32>,
    // Linear; the number of colours is in the first one's w.
    colors: array<vec4<f32>, 4>,
    // Pattern, scale, wear, dirt.
    look: vec4<f32>,
    // Gloss; whether it is painted by a look; whether it has burnt; whether the pattern goes on it.
    more: vec4<f32>,
    // The number's colour.
    ink: vec4<f32>,
    // From the node's frame to a mark's, half a unit each way: numbers, then emblems.
    // All 0 where there is no place for one, and the last number 0 if there is no picture.
    marks: array<mat4x4<f32>, 4>,
}

// Where the card can do it, all tanks' textures and coats are bound at once, so
// that many parts are drawn in one go.
@if(BINDLESS) {
struct CoatBindings {
    coat: u32,
    number: u32,
    clear_: u32,
    emblem: u32,
}
@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<storage> coat_indices: array<CoatBindings>;
@group(constants::MATERIAL_BIND_GROUP) @binding(101) var<storage> coats: array<Coat>;
}
@else {
@group(constants::MATERIAL_BIND_GROUP) @binding(50) var<uniform> only_coat: Coat;
@group(constants::MATERIAL_BIND_GROUP) @binding(51) var number: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(52) var clear_: sampler;
@group(constants::MATERIAL_BIND_GROUP) @binding(53) var emblem: texture_2d<f32>;
}

var<private> coat: Coat;
var<private> slot: u32;

// The model's material picture (0) or its masks (1).
fn sheet(which: i32, uv: vec2<f32>) -> vec4<f32> {
    @if(BINDLESS) {
        let at = pbr_bindings::material_indices[slot];
        if which == 0 {
            return textureSampleBias(bindless_textures_2d[at.metallic_roughness_texture], bindless_samplers_filtering[at.metallic_roughness_sampler], uv, view.mip_bias);
        }
        return textureSampleBias(bindless_textures_2d[at.occlusion_texture], bindless_samplers_filtering[at.occlusion_sampler], uv, view.mip_bias);
    }
    @else {
        if which == 0 {
            return textureSampleBias(pbr_bindings::metallic_roughness_texture, pbr_bindings::metallic_roughness_sampler, uv, view.mip_bias);
        }
        return textureSampleBias(pbr_bindings::occlusion_texture, pbr_bindings::occlusion_sampler, uv, view.mip_bias);
    }
}

// The number (0) or the emblem (1).
fn sign_at(which: i32, uv: vec2<f32>) -> vec4<f32> {
    @if(BINDLESS) {
        let at = coat_indices[slot];
        if which == 0 {
            return textureSample(bindless_textures_2d[at.number], bindless_samplers_filtering[at.clear_], uv);
        }
        return textureSample(bindless_textures_2d[at.emblem], bindless_samplers_filtering[at.clear_], uv);
    }
    @else {
        if which == 0 {
            return textureSample(number, clear_, uv);
        }
        return textureSample(emblem, clear_, uv);
    }
}

const EARTH: vec3<f32> = vec3(0.150, 0.108, 0.066);

fn hash(p: vec3<i32>, seed: i32) -> u32 {
    var h = (u32(p.x) * 73856093u) ^ (u32(p.y) * 19349663u) ^ (u32(p.z) * 83492791u) ^ (u32(seed) * 2654435761u);
    h = (h ^ (h >> 13u)) * 1274126177u;
    return h ^ (h >> 16u);
}

fn corner(p: vec3<i32>, seed: i32) -> f32 {
    return f32(hash(p, seed) & 0xffffu) / 32767.5 - 1.0;
}

// Smooth noise about 0, within 1.
fn noise(p: vec3<f32>, seed: i32) -> f32 {
    let i = vec3<i32>(floor(p));
    let f = fract(p);
    let u = f * f * (3.0 - 2.0 * f);
    let x0 = mix(
        mix(corner(i, seed), corner(i + vec3(1, 0, 0), seed), u.x),
        mix(corner(i + vec3(0, 1, 0), seed), corner(i + vec3(1, 1, 0), seed), u.x), u.y);
    let x1 = mix(
        mix(corner(i + vec3(0, 0, 1), seed), corner(i + vec3(1, 0, 1), seed), u.x),
        mix(corner(i + vec3(0, 1, 1), seed), corner(i + vec3(1, 1, 1), seed), u.x), u.y);
    return mix(x0, x1, u.z);
}

// The nearest of scattered points: its own number from 0 to 1, how far it is, and how
// much further the next one of another colour is.
fn cell(p: vec3<f32>, seed: i32, kinds: f32) -> vec3<f32> {
    let i = vec3<i32>(floor(p));
    var one = 99.0;
    var two = 99.0;
    var own = 0.0;
    for (var a = -1; a < 2; a++) {
        for (var b = -1; b < 2; b++) {
            for (var c = -1; c < 2; c++) {
                let k = i + vec3(a, b, c);
                let h = hash(k, seed);
                let q = vec3<f32>(k) + vec3(f32(h & 1023u), f32((h >> 10u) & 1023u), f32((h >> 20u) & 1023u)) / 1023.0;
                let d = distance(p, q);
                let kind = floor(f32((h * 7919u) & 0xffffu) / 65536.0 * kinds);
                if d < one {
                    if kind != own { two = one; }
                    one = d;
                    own = kind;
                } else if d < two && kind != own {
                    two = d;
                }
            }
        }
    }
    return vec3(own, one, two - one);
}

// How much of a colour lies where `field` is above 0, with a clean edge.
fn over(field: f32) -> f32 {
    let soft = max(fwidth(field) * 0.75, 0.004);
    return smoothstep(-soft, soft, field);
}

// The paint at a point of the tank at rest.
fn pattern(at: vec3<f32>) -> vec3<f32> {
    let count = i32(coat.colors[0].w);
    let kind = i32(coat.look.x);
    var colour = coat.colors[0].rgb;
    if count < 2 || kind == 0 || coat.more.w < 0.5 {
        return colour;
    }
    let p = at / coat.look.y;
    // Along a slant, as patches were sprayed.
    let q = vec3(p.x, p.y * 0.62 - p.z * 0.78, p.y * 0.78 + p.z * 0.62);
    if kind == 2 {
        let c = cell(vec3(q.x, q.y * 0.62, q.z) * 0.85, 5, f32(count));
        return coat.colors[i32(c.x)].rgb;
    }
    for (var i = count - 1; i > 0; i--) {
        let k = f32(i);
        var field = 0.0;
        if kind == 1 {
            let r = vec3(q.x, q.y * 0.6, q.z);
            field = noise(r, i * 2) + 0.35 * noise(r * 2.3, i * 2 + 1) - 0.06;
        } else if kind == 3 {
            let bend = 0.35 * noise(p * 0.9, 3) + 0.12 * noise(p * 3.1, 4);
            let along = (p.z - 0.45 * p.y) / 1.7 + bend;
            field = (sin((along + (k - 1.0) / f32(count - 1)) * 6.2831853) - 0.35) * 0.4;
        } else if kind == 4 {
            let c = cell(p * 3.2 + 7.7 * k, i, 1.0);
            field = 0.36 - c.y + 0.12 * noise(p * 9.0, i);
        } else {
            // Whitewash, gone where it was rubbed and rained on.
            field = 0.50 + 0.5 * noise(p * 1.7, 1) + 0.45 * noise(p * 7.0, 2)
                + 0.25 * noise(p * vec3(30.0, 5.0, 30.0), 3) - 0.7 * coat.look.z;
        }
        colour = mix(colour, coat.colors[i].rgb, over(field));
    }
    return colour;
}

@fragment
fn fragment(vertex: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var in = vertex;
    slot = mesh[in.instance_index].material_and_lightmap_bind_group_slot & 0xffffu;
    @if(BINDLESS)
    coat = coats[coat_indices[slot].coat];
    @else
    coat = only_coat;
    // A belt runs by its tag, so that its material stays as it is.
    in.uv.x += bitcast<f32>(get_tag(in.instance_index));
    var pbr = pbr_input_from_standard_material(in, is_front);

    let model = get_world_from_local(in.instance_index);
    let turn = transpose(mat3x3<f32>(model[0].xyz, model[1].xyz, model[2].xyz));
    let local = turn * (in.world_position.xyz - model[3].xyz);
    let rest = local * vec3(coat.place.w, 1.0, coat.place.w) + coat.place.xyz;

    if coat.more.y > 0.5 {
        let about = sheet(0, in.uv);
        let masks = sheet(1, in.uv);
        let covered = smoothstep(0.10, 0.28, about.r);
        let tone = max(about.r - 0.3, 0.0) / 0.7 * 1.6 * in.color.a;
        var colour = pattern(rest);

        let facing = turn * normalize(in.world_normal);
        for (var i = 0; i < 4; i++) {
            let to = coat.marks[i];
            let q = to * vec4(local, 1.0);
            let uv = vec2(q.x + 0.5, 0.5 - q.y);
            let out = vec3(to[0].z, to[1].z, to[2].z);
            var ink = vec4(0.0);
            if i < 2 {
                ink = vec4(coat.ink.rgb, sign_at(0, uv).a);
            } else {
                ink = sign_at(1, uv);
            }
            let there = all(abs(q.xyz) < vec3(0.5)) && dot(out, facing) > 0.0 && q.w > 0.5;
            colour = mix(colour, ink.rgb, select(0.0, ink.a * 0.93, there));
        }

        colour *= tone;
        // As `chips` and `soil` of bake.py.
        let edge = 1.0 - 0.62 * coat.look.z;
        let bare = smoothstep(edge, edge + 0.10, masks.g);
        let faded = smoothstep(edge - 0.14, edge, masks.g) * (1.0 - bare);
        colour = mix(colour, colour * 1.35 + 0.02, faded * 0.6);
        let rust = clamp(0.4 + 0.8 * noise(rest * 11.0, 7), 0.0, 1.0);
        let steel = mix(vec3(0.23, 0.225, 0.215), vec3(0.115, 0.050, 0.024), rust);
        colour = mix(colour, steel * masks.r, bare);
        let mud = clamp((masks.b - 0.85 + 0.85 * coat.look.w) / 0.45, 0.0, 1.0) * 0.92;
        let earth = EARTH * (0.97 + 0.25 * noise(rest * 11.0, 2)) * (0.45 + 0.55 * masks.r);
        colour = mix(colour, earth, mud);
        var rough = 0.76 - 0.50 * coat.more.x + 0.05 * noise(rest * 11.0, 2);
        rough = mix(mix(rough, 0.46 + 0.36 * rust, bare), 0.95, mud);
        let metal = (0.80 - 0.60 * rust) * bare * (1.0 - mud);

        // What is not painted keeps its colour and only takes more dirt.
        let usual = clamp((masks.b - 0.85 + 0.85 * 0.45) / 0.45, 0.0, 1.0) * 0.92;
        let extra = max(mud - usual, 0.0);
        let other = mix(pbr.material.base_color.rgb, earth, extra);
        pbr.material.base_color = vec4(mix(other, colour, covered), 1.0);
        pbr.material.perceptual_roughness = clamp(mix(pbr.material.perceptual_roughness, rough, covered), 0.089, 1.0);
        pbr.material.metallic = mix(pbr.material.metallic * (1.0 - extra), metal, covered);
    }
    if coat.more.z > 0.5 {
        // Soot, and rust where the fire took it all.
        let burnt = smoothstep(0.1, 0.6, noise(rest * 1.6, 11) + 0.5 * noise(rest * 7.0, 12));
        let ash = mix(vec3(0.011, 0.010, 0.0095), vec3(0.050, 0.026, 0.016), burnt);
        let old = dot(pbr.material.base_color.rgb, vec3(0.3, 0.5, 0.2));
        pbr.material.base_color = vec4(ash * (0.6 + 2.5 * old), 1.0);
        pbr.material.perceptual_roughness = 0.95;
        pbr.material.metallic = 0.0;
    }

    var o: FragmentOutput;
    o.color = main_pass_post_lighting_processing(pbr, apply_pbr_lighting(pbr));
    return o;
}
