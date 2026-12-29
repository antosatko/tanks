//! Grass that sways in the wind and sinks into the ground far from the camera.
//! `uv.x` is how many metres above the ground a corner is, `uv.y` whether the
//! wind moves it.

import bevy_pbr::render::{
    mesh_functions,
    mesh_view_bindings::{view, globals},
    forward_io::{Vertex, VertexOutput, decompress_vertex},
    view_transformations::position_world_to_clip,
};

@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> reach: vec4<f32>;

@vertex
fn vertex(vertex_in: Vertex) -> VertexOutput {
    var out: VertexOutput;
    let vertex = decompress_vertex(vertex_in, vertex_in.instance_index);
    let world_from_local = mesh_functions::get_world_from_local(vertex_in.instance_index);
    var p = mesh_functions::mesh_position_local_to_world(world_from_local, vec4(vertex.position, 1.0)).xyz;
    let away = distance(p.xz, view.world_position.xz);
    let gone = smoothstep(reach.x, reach.y, away);
    p.y -= (vertex.uv.x + 0.05) * gone;
    let gust = 0.5 + 0.5 * sin(p.x * 0.21 + p.z * 0.09 - globals.time * 1.5 + sin(p.z * 0.13) * 2.0);
    let flutter = sin(globals.time * 5.0 + p.x * 3.0 + p.z * 4.1);
    let bend = vertex.uv.y * vertex.uv.x * (0.08 + 0.32 * gust + 0.06 * flutter);
    p += vec3(0.96, 0.0, 0.29) * bend;

    out.world_position = vec4(p, 1.0);
    out.position = position_world_to_clip(p);
    out.world_normal = mesh_functions::mesh_normal_local_to_world(vertex.normal, vertex_in.instance_index);
    out.uv = vertex.uv;
@if(VERTEX_COLORS)
    out.color = vertex.color;
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex_in.instance_index;
    return out;
}
