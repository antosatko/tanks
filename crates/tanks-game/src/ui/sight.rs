//! The cross where the player looks, and the ring where the shots land.

use bevy::prelude::*;

use super::theme::*;
use crate::{
    Screen, Step,
    aim::{Aim, Chance},
    camera::Eye,
    session::Battlefield,
    tanks::Tanks,
};

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        sight.in_set(Step::Show).run_if(in_state(Screen::Battle)),
    );
}

/// The ring in which the gun's shots land.
#[derive(Component, Clone, Copy, Default)]
struct Ring;

/// The dot in the middle of the ring.
#[derive(Component, Clone, Copy, Default)]
struct Landing;

/// The cross in the middle of the screen.
#[derive(Component, Clone, Copy, Default)]
struct Cross;

/// A stroke of the cross, measured from the middle of the screen.
fn stroke(left: f32, top: f32, width: f32, height: f32) -> impl Scene {
    bsn! {
        Node {
            position_type: PositionType::Absolute,
            left: percent(50),
            top: percent(50),
            width: px(width),
            height: px(height),
            margin: UiRect { left: px(left), top: px(top) },
        }
        BackgroundColor(INK)
        Cross
        Pickable::IGNORE
    }
}

fn open(mut commands: Commands) {
    commands.spawn_scene(bsn! {
        Node { width: percent(100), height: percent(100), position_type: PositionType::Absolute }
        Pickable::IGNORE
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            // The cross: where the player looks.
            @stroke(-13.0, -1.0, 8.0, 2.0)
            --
            @stroke(5.0, -1.0, 8.0, 2.0)
            --
            @stroke(-1.0, -13.0, 2.0, 8.0)
            --
            @stroke(-1.0, 5.0, 2.0, 8.0)
            --
            Node {
                position_type: PositionType::Absolute,
                border: UiRect::all(px(2)),
                border_radius: BorderRadius::all(percent(50)),
            }
            BorderColor::all(INK)
            Ring
            Pickable::IGNORE
            Children [
                // Where the shell goes if it does not stray.
                Node {
                    position_type: PositionType::Absolute,
                    left: percent(50),
                    top: percent(50),
                    width: px(8),
                    height: px(8),
                    margin: UiRect { left: px(-4), top: px(-4) },
                    border_radius: BorderRadius::all(percent(50)),
                }
                BackgroundColor(INK)
                Landing
                Pickable::IGNORE
            ]
        ]
    });
}

#[allow(clippy::type_complexity)]
fn sight(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    scale: Res<UiScale>,
    aim: Res<Aim>,
    eye: Single<(&Camera, &Transform, &Projection), With<Eye>>,
    mut ring: Query<(&mut Node, &mut BorderColor, &mut Visibility), (With<Ring>, Without<Cross>)>,
    mut cross: Query<&mut Visibility, With<Cross>>,
    mut landing: Query<&mut BackgroundColor, With<Landing>>,
) {
    let (camera, place, lens) = *eye;
    let alive = field
        .you
        .and_then(|i| tanks.list.get(i))
        .is_some_and(|t| t.hp > 0);
    for mut visible in &mut cross {
        visible.set_if_neq(if alive {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        });
    }
    let Ok((mut node, mut border, mut visible)) = ring.single_mut() else {
        return;
    };
    let at = camera
        .world_to_viewport(&GlobalTransform::from(*place), aim.gun)
        .ok();
    let (Some(at), true) = (at, alive) else {
        visible.set_if_neq(Visibility::Hidden);
        return;
    };
    visible.set_if_neq(Visibility::Inherited);
    let high = camera.logical_viewport_size().map_or(720.0, |s| s.y);
    let fov = if let Projection::Perspective(p) = lens {
        p.fov
    } else {
        1.0
    };
    // While the gun is still turning, the edge shows which way it is.
    let size = camera.logical_viewport_size().unwrap_or(Vec2::splat(high));
    let at = at.clamp(Vec2::splat(12.0), size - 12.0);
    let away = place.translation.distance(aim.gun).max(1.0);
    let radius = (aim.radius / away / (fov / 2.0).tan() * high / 2.0).clamp(9.0, high);
    // The window's pixels to those of the interface.
    let (at, radius) = (at / scale.0, radius / scale.0);
    node.left = px(at.x - radius);
    node.top = px(at.y - radius);
    node.width = px(radius * 2.0);
    node.height = px(radius * 2.0);
    let color = match aim.chance {
        Chance::None => INK,
        Chance::Good => GOOD,
        Chance::Even => ACCENT,
        Chance::Poor => BAD,
    };
    border.set_if_neq(BorderColor::all(color));
    for mut dot in &mut landing {
        dot.set_if_neq(BackgroundColor(color));
    }
}
