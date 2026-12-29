//! Puts the player's look on the tank on show. [`coat`] is the one place that
//! knows how; the rest only says when.

use bevy::{gltf::GltfMaterialName, prelude::*};
use tanks_core::Look;

use super::studio::Exhibit;
use crate::setups::Setups;

pub fn plugin(app: &mut App) {
    app.add_systems(Update, dress);
}

/// What a tank on show was painted with last; none before its model is there.
#[derive(Component, Default)]
pub struct Worn(pub Option<Option<Look>>);

/// A part's material as the model has it.
#[derive(Component)]
struct Bare(Handle<StandardMaterial>);

type Parts<'w, 's> = Query<
    'w,
    's,
    (
        &'static GltfMaterialName,
        &'static mut MeshMaterial3d<StandardMaterial>,
        Option<&'static Bare>,
    ),
>;

fn dress(
    setups: Res<Setups>,
    children: Query<&Children>,
    mut exhibits: Query<(Entity, &Exhibit, &mut Worn, Ref<Visibility>)>,
    mut parts: Parts,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut commands: Commands,
) {
    for (tank, exhibit, mut worn, visible) in &mut exhibits {
        let shown = *visible == Visibility::Visible;
        if !shown || !(setups.is_changed() || worn.0.is_none()) {
            continue;
        }
        let look = setups.of(&exhibit.0).look;
        if worn.0.as_ref() == Some(&look) {
            continue;
        }
        let all = children.iter_descendants(tank).collect::<Vec<_>>();
        coat(
            &all,
            look.as_ref(),
            &mut parts,
            &mut materials,
            &mut commands,
        );
        worn.0 = Some(look);
    }
}

/// Paints a tank's parts with a look, or with its own paint.
///
/// STAND-IN: shows only the base colour and the gloss. The real paint, with
/// patterns, wear, number and emblem, takes its place here.
fn coat(
    tank: &[Entity],
    look: Option<&Look>,
    parts: &mut Parts,
    materials: &mut Assets<StandardMaterial>,
    commands: &mut Commands,
) {
    for &part in tank {
        let Ok((name, mut material, bare)) = parts.get_mut(part) else {
            continue;
        };
        if name.0 != "paint" {
            continue;
        }
        let own = bare.map_or_else(|| material.0.clone(), |b| b.0.clone());
        if bare.is_none() {
            commands.entity(part).insert(Bare(own.clone()));
        }
        let Some(look) = look else {
            material.0 = own;
            continue;
        };
        let Some(mut tinted) = materials.get(&own).cloned() else {
            continue;
        };
        let [r, g, b] = look.colors[0];
        tinted.base_color = Color::srgb_u8(r, g, b);
        tinted.base_color_texture = None;
        tinted.perceptual_roughness = 0.95 - 0.6 * look.gloss;
        material.0 = materials.add(tinted);
    }
}
