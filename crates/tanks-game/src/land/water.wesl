//! Still water with small waves. The vertex colour's red is its depth.

import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    mesh_view_bindings::{view, globals},
    mesh_bindings::mesh,
    forward_io::{VertexOutput, FragmentOutput},
    pbr_functions::{apply_pbr_lighting, main_pass_post_lighting_processing},
};

struct Look {
    horizon: vec4<f32>,
    zenith: vec4<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> look: Look;

// The slope of a few waves running all ways, gone where a pixel holds many.
fn slope(p: vec2<f32>, pixel: f32) -> vec2<f32> {
    var sum = vec2(0.0);
    var turn = vec2(0.8, 0.6);
    var length_ = 5.3;
    for (var i = 0; i < 7; i++) {
        let k = 6.2831853 / length_;
        let bend = sin(p.yx * k * 0.31 + f32(i) * 1.7) * 0.8;
        let phase = dot(p, turn) * k + globals.time * sqrt(9.8 * k) * 0.45 + bend.x + bend.y;
        sum += turn * cos(phase) * 0.035 * (1.0 - smoothstep(length_ * 0.2, length_ * 0.6, pixel));
        turn = vec2(turn.x * -0.42 - turn.y * 0.907, turn.x * 0.907 - turn.y * 0.42);
        length_ *= 0.67;
    }
    return sum;
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var input = in;
    let depth = in.color.r;
    input.color = vec4(1.0);
    var pbr = pbr_input_from_standard_material(input, is_front);
    let p = in.world_position.xyz;
    let pixel = max(length(dpdx(p.xz)), length(dpdy(p.xz)));
    let s = slope(p.xz, pixel);
    pbr.N = normalize(vec3(-s.x, 1.0, -s.y));

    let deep = smoothstep(0.0, 1.8, depth);
    pbr.material.base_color = vec4(
        pbr.material.base_color.rgb * mix(1.5, 0.75, deep),
        mix(0.35, 1.0, deep) * pbr.material.base_color.a,
    );
    var colour = apply_pbr_lighting(pbr);
    // It mirrors the sky the more, the flatter one looks at it.
    let away = reflect(-pbr.V, pbr.N);
    let mirror = 0.03 + 0.97 * pow(1.0 - max(dot(pbr.N, pbr.V), 0.0), 5.0);
    let sky = mix(look.horizon.rgb, look.zenith.rgb, pow(clamp(away.y, 0.0, 1.0), 0.6));
    colour = vec4(mix(colour.rgb, sky, mirror * 0.75), max(colour.a, mirror * 0.9));

    var o: FragmentOutput;
    o.color = main_pass_post_lighting_processing(pbr, colour);
    return o;
}
