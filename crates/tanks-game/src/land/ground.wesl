//! The ground: six kinds blended for each pixel, by how much of each the map
//! has there and by the height in their textures, so that stones show through
//! grass before it ends. Steep slopes show rock. After mrow's `ground.wesl`.

import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    mesh_view_bindings::view,
    forward_io::{VertexOutput, FragmentOutput},
    pbr_functions::{apply_pbr_lighting, main_pass_post_lighting_processing},
};

struct Look {
    tints: array<vec4<f32>, 6>,
    shapes: array<vec4<f32>, 6>,
    land: vec4<f32>,
    cliff: vec4<f32>,
    means: array<vec4<f32>, 6>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> look: Look;
@group(constants::MATERIAL_BIND_GROUP) @binding(101) var colours: texture_2d_array<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(102) var tiles: sampler;
@group(constants::MATERIAL_BIND_GROUP) @binding(103) var normals: texture_2d_array<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(104) var first: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(105) var once: sampler;
@group(constants::MATERIAL_BIND_GROUP) @binding(106) var second: texture_2d<f32>;

// How far a texture's height can push its kind over its neighbour.
const DEPTH: f32 = 0.22;
// Metres between the furrows of a field.
const ROW: f32 = 0.8;

fn hash(p: vec2<f32>) -> f32 {
    let q = bitcast<vec2<u32>>(vec2<i32>(p));
    var h = (q.x * 1597334677u) ^ (q.y * 3812015801u);
    h = (h ^ (h >> 16u)) * 0x7feb352du;
    h = (h ^ (h >> 15u)) * 0x846ca68bu;
    h = h ^ (h >> 16u);
    return f32(h) / 4294967295.0;
}

fn noise(p: vec2<f32>) -> f32 {
    let i = floor(p);
    let f = fract(p);
    let u = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
        u.y,
    );
}

struct Texels {
    colour: vec4<f32>, // and a height
    normal: vec3<f32>,
}

// A layer at `uv` without the grid of its repeats: a slow noise picks one of
// eight places in the texture, and neighbouring ones fade into each other
// (Inigo Quilez, "texture repetition").
fn untiled(layer: i32, uv: vec2<f32>, dx: vec2<f32>, dy: vec2<f32>) -> Texels {
    let pick = noise(uv * 0.13) * 8.0;
    let a = sin(vec2(3.0, 7.0) * floor(pick));
    let b = sin(vec2(3.0, 7.0) * (floor(pick) + 1.0));
    let colour_a = textureSampleGrad(colours, tiles, uv + a, layer, dx, dy);
    let colour_b = textureSampleGrad(colours, tiles, uv + b, layer, dx, dy);
    let normal_a = textureSampleGrad(normals, tiles, uv + a, layer, dx, dy).xy;
    let normal_b = textureSampleGrad(normals, tiles, uv + b, layer, dx, dy).xy;
    let apart = dot(colour_a.rgb - colour_b.rgb, vec3(1.0));
    let fade = smoothstep(0.2, 0.8, fract(pick) - 0.1 * apart);
    return Texels(mix(colour_a, colour_b, fade), lifted(mix(normal_a, normal_b, fade)));
}

fn laid(layer: i32, uv: vec2<f32>, dx: vec2<f32>, dy: vec2<f32>) -> Texels {
    let n = textureSampleGrad(normals, tiles, uv, layer, dx, dy).xy;
    return Texels(textureSampleGrad(colours, tiles, uv, layer, dx, dy), lifted(n));
}

fn lifted(texel: vec2<f32>) -> vec3<f32> {
    let xy = texel * 2.0 - 1.0;
    return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.0)));
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var pbr = pbr_input_from_standard_material(in, is_front);
    let p = in.world_position.xyz;
    let n = normalize(in.world_normal);
    let dx = dpdx(p);
    let dy = dpdy(p);
    let pixel = max(length(dx.xz), length(dy.xz));

    // Edges wander off the grid they were painted on.
    let astray = vec2(noise(p.xz * 0.45), noise(p.xz * 0.45 + 37.0)) - 0.5
        + 0.45 * (vec2(noise(p.xz * 1.7), noise(p.xz * 1.7 + 19.0)) - 0.5);
    let side = f32(textureDimensions(first).x);
    let half_ = look.land.x;
    let uv = ((p.xz + astray * 2.2 + half_) / (2.0 * half_) * (side - 1.0) + 0.5) / side;
    let one = textureSampleLevel(first, once, uv, 0.0);
    let two = textureSampleLevel(second, once, uv, 0.0);
    var weights = array<f32, 7>(one.x, one.y, one.z, one.w, two.x, two.y, 0.0);
    // Beyond the map it is all grass, or what stands for it.
    let out = smoothstep(0.0, 25.0, max(abs(p.x), abs(p.z)) - half_ + astray.x * 20.0);
    let steep = smoothstep(0.2, 0.34, 1.0 - n.y + (noise(p.xz * 0.6) - 0.5) * 0.1);
    for (var i = 0; i < 6; i++) {
        weights[i] = mix(weights[i], f32(i == 0), out) * (1.0 - steep);
    }
    weights[6] = steep;

    var albedo = vec3(0.0);
    var normal = vec3(0.0);
    var rough = 0.0;
    var total = 0.0;
    var seen: array<vec4<f32>, 7>;
    var bumps: array<vec3<f32>, 7>;
    var top = 0.0;
    let macro_ = noise(p.xz / 31.0) * 0.55 + noise(p.xz / 9.0) * 0.3 + noise(p.xz / 2.7) * 0.15;
    for (var i = 0; i < 6; i++) {
        if weights[i] < 0.004 {
            continue;
        }
        let shape = look.shapes[i];
        let scale = 1.0 / shape.x;
        let layer = i32(look.tints[i].w + 0.5);
        var t: Texels;
        if i == 3 {
            // Setts repeat as they were laid.
            t = laid(layer, p.xz * scale, dx.xz * scale, dy.xz * scale);
        } else {
            t = untiled(layer, p.xz * scale, dx.xz * scale, dy.xz * scale);
        }
        // From afar the repeats would show: a larger copy takes over.
        let far = smoothstep(0.03, 0.15, pixel) * 0.7;
        if i != 3 && far > 0.0 {
            let wide = scale * 0.17;
            let large = untiled(layer, p.xz * wide + 0.4, dx.xz * wide, dy.xz * wide);
            t.colour = mix(t.colour, large.colour, far);
        }
        // Most of the texture's own colour gives way to the ground's.
        let share = t.colour.rgb * look.tints[i].rgb;
        let mean = look.means[i].rgb;
        let light = dot(share, vec3(0.3, 0.5, 0.2)) / dot(mean, vec3(0.3, 0.5, 0.2));
        var colour = mix(mean * light, share, 0.55);
        var bump = vec3(t.normal.x * shape.z, t.normal.z, -t.normal.y * shape.z);
        if i == 4 && look.land.z > 0.5 {
            // Stubble stands on the ridges between the furrows.
            let s = dot(p.xz, vec2(0.94, 0.34)) + 0.12 * noise(p.xz / 5.0);
            let ridge = 0.5 + 0.5 * cos(s * 6.2831853 / ROW);
            let near = 1.0 - smoothstep(ROW * 0.12, ROW * 0.45, pixel);
            colour *= mix(1.0, 0.62 + 0.76 * ridge, near);
            bump += vec3(0.94, 0.0, 0.34) * sin(s * 6.2831853 / ROW) * 0.4 * near;
            let lane = abs(fract(s / 14.0) - 0.5) * 14.0;
            colour *= 1.0 - 0.25 * (1.0 - smoothstep(0.2, 0.5 + pixel, abs(lane - 0.9)));
        }
        if i == 0 && look.tints[0].w < 0.5 {
            // Grass, not snow or sand: lush here, dry there.
            let dry = smoothstep(0.45, 0.75, noise(p.xz / 19.0 + 7.0) * 0.7 + noise(p.xz / 4.0) * 0.3);
            colour *= mix(vec3(0.92, 1.0, 0.9), vec3(1.45, 1.12, 1.0), dry * clamp(look.land.w * 3.0, 0.0, 1.0));
        }
        seen[i] = vec4(colour, t.colour.a);
        bumps[i] = bump;
        top = max(top, weights[i] + t.colour.a * 0.5);
    }
    if steep > 0.004 {
        // Rock lies on from the three sides.
        var facing = pow(abs(n), vec3(4.0));
        facing /= facing.x + facing.y + facing.z;
        let q = p / 6.0;
        let u = dx / 6.0;
        let v = dy / 6.0;
        let layer = i32(look.cliff.w + 0.5);
        let a = untiled(layer, vec2(q.z, -q.y), vec2(u.z, -u.y), vec2(v.z, -v.y));
        let b = untiled(layer, q.xz, u.xz, v.xz);
        let c = untiled(layer, vec2(q.x, -q.y), vec2(u.x, -u.y), vec2(v.x, -v.y));
        let t = a.colour * facing.x + b.colour * facing.y + c.colour * facing.z;
        seen[6] = vec4(t.rgb * look.cliff.rgb, t.a);
        bumps[6] = vec3(0.0, 1.0, 0.0)
            + vec3(0.0, a.normal.y, a.normal.x) * facing.x
            + vec3(b.normal.x, 0.0, -b.normal.y) * facing.y
            + vec3(c.normal.x, c.normal.y, 0.0) * facing.z;
        top = max(top, steep + t.a * 0.5);
    }
    for (var i = 0; i < 7; i++) {
        if weights[i] < 0.004 {
            continue;
        }
        let w = max(weights[i] + seen[i].a * 0.5 - top + DEPTH, 0.0);
        total += w;
        albedo += seen[i].rgb * w;
        normal += normalize(bumps[i]) * w;
        rough += select(look.shapes[min(i, 5)].y, 0.92, i == 6) * w;
    }
    albedo /= max(total, 1e-4);
    normal = normalize(normal);
    rough /= max(total, 1e-4);

    albedo *= 1.0 + look.land.w * (macro_ - 0.5) * 2.0;
    // Damp by the water, and dark under it.
    let above = p.y - look.land.y + (macro_ - 0.5) * 0.8;
    let damp = 1.0 - smoothstep(0.1, 1.1, above);
    albedo *= 1.0 - 0.5 * damp;
    rough = mix(rough, 0.5, damp * 0.7);

    pbr.material.base_color = vec4(albedo, 1.0);
    pbr.material.perceptual_roughness = rough;
    // The bumps lean with the slope.
    pbr.N = normalize(vec3(normal.x + n.x, normal.y * n.y, normal.z + n.z));

    var o: FragmentOutput;
    o.color = main_pass_post_lighting_processing(pbr, apply_pbr_lighting(pbr));
    return o;
}
