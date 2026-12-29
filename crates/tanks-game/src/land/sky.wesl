//! The sky: from the haze at the horizon to the zenith, with the sun, clouds
//! drifting on a high sheet, and stars at night.

import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    mesh_view_bindings::{view, globals},
    forward_io::{VertexOutput, FragmentOutput},
    pbr_functions::main_pass_post_lighting_processing,
};

struct Look {
    zenith: vec4<f32>,
    horizon: vec4<f32>,
    sun: vec4<f32>,
    glow: vec4<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> look: Look;
@group(constants::MATERIAL_BIND_GROUP) @binding(101) var clouds: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(102) var clouds_sampler: sampler;

fn hash3(p: vec3<f32>) -> vec3<f32> {
    let q = bitcast<vec3<u32>>(vec3<i32>(p));
    var h = (q.x * 1597334677u) ^ (q.y * 3812015801u) ^ (q.z * 2798796415u);
    h = (h ^ (h >> 16u)) * 0x7feb352du;
    let a = (h ^ (h >> 15u)) * 0x846ca68bu;
    let b = (a ^ (a >> 13u)) * 0x9e3779b1u;
    let c = (b ^ (b >> 14u)) * 0x85ebca6bu;
    return vec3<f32>(vec3<u32>(a, b, c) >> vec3(8u)) / 16777216.0;
}

fn stars(ray: vec3<f32>) -> vec3<f32> {
    let p = ray * 110.0;
    let cell = floor(p);
    let chance = hash3(cell);
    let star = normalize(cell + 0.5 + (chance.yzx - 0.5) * 0.3) * 110.0;
    let size = 0.10 + 0.10 * chance.z * chance.z;
    let light = exp(-dot(p - star, p - star) / (size * size * 0.35));
    let bright = 0.25 + 1.6 * chance.z * chance.z * chance.z;
    return mix(vec3(0.7, 0.82, 1.0), vec3(1.0, 0.86, 0.7), chance.y) * light * bright
        * step(chance.x, 0.035);
}

// How thick the clouds are over a place on their sheet.
fn thickness(at: vec2<f32>) -> f32 {
    let base = textureSampleLevel(clouds, clouds_sampler, at, 0.0).r;
    let fine = textureSampleLevel(clouds, clouds_sampler, at * 3.7 + vec2(0.37, 0.71), 0.0).r;
    let wisps = textureSampleLevel(clouds, clouds_sampler, at * 11.0 + vec2(0.13, 0.29), 0.0).r;
    return base * 0.8 + fine * 0.14 + wisps * 0.06;
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var pbr = pbr_input_from_standard_material(in, is_front);
    let ray = normalize(in.world_position.xyz - view.world_position.xyz);
    let up = max(ray.y, 0.0);
    var sky = mix(look.horizon.rgb, look.zenith.rgb, pow(smoothstep(0.0, 0.8, up), 0.7));

    let toward = max(dot(ray, look.sun.xyz), 0.0);
    let night = look.glow.a;
    // The haze glows round the sun, more so near the horizon.
    let haze = pow(toward, 6.0) * 0.16 * (1.0 - up) + pow(toward, 60.0) * 0.22;
    sky += look.glow.rgb * haze * look.sun.w * mix(1.0, 0.4, night);
    if night > 0.5 {
        sky += stars(ray) * smoothstep(0.03, 0.25, up);
    }
    let disc = smoothstep(0.99985, 0.99995, toward) * mix(14.0, 2.4, night);
    sky += look.glow.rgb * disc;

    if up > 0.005 && look.horizon.a > 0.0 {
        let at = ray.xz / (ray.y + 0.1) * 0.11 + globals.time * vec2(0.0003, 0.00012);
        let open = mix(0.66, 0.36, look.horizon.a);
        let here = thickness(at);
        let cover = smoothstep(open, open + 0.2, here);
        // Lit where less cloud lies towards the sun.
        let sunward = thickness(at + look.sun.xz * 0.012);
        let lit = clamp(0.62 + (here - sunward) * 4.0 - 0.38 * smoothstep(open + 0.08, open + 0.3, here), 0.0, 1.0);
        let shade = mix(look.zenith.rgb, look.horizon.rgb, 0.8) * mix(1.0, 0.7, night);
        let bright = look.glow.rgb * mix(1.5, 0.3, night) + look.glow.rgb * pow(toward, 12.0) * 0.5;
        let colour = mix(shade, bright, lit);
        let far = smoothstep(0.01, 0.2, up);
        sky = mix(sky, mix(look.horizon.rgb, colour, far), cover * 0.94 * smoothstep(0.0, 0.1, up));
    }

    pbr.material.base_color = vec4(sky, 1.0);
    var o: FragmentOutput;
    o.color = main_pass_post_lighting_processing(pbr, pbr.material.base_color);
    return o;
}
