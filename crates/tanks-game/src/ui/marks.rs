//! Around the cross: four strokes when a shell of the player's strikes, and
//! where the shells come from that strike the player.

use bevy::prelude::*;

use super::{
    strikes::{MOST, Mark, Strike, Strikes},
    theme::*,
};
use crate::{Screen, Step, camera::Eye, session::Battlefield, tanks::Tanks};

/// Seconds a direction shows, and how far from the cross.
const SHOWN: f32 = 2.6;
const AWAY: f32 = 150.0;
/// Dark edges, for bright ground.
const EDGE: Color = Color::srgba(0.0, 0.0, 0.0, 0.6);

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        (hits, ways)
            .after(super::feed::note)
            .in_set(Step::Show)
            .run_if(in_state(Screen::Battle)),
    );
}

/// A stroke of the hit marker: which way from the cross.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Stroke(Vec2);

/// Turned towards where a blow came from, by its place among the last ones.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Way(usize);

/// What of a `Way` can be seen.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Arrow(usize);

fn stroke(x: f32, y: f32) -> impl Scene {
    bsn! {
        Stroke({Vec2::new(x, y)})
        Node {
            position_type: PositionType::Absolute,
            left: percent(50),
            top: percent(50),
            width: px(14),
            height: px(5),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(1)),
        }
        BackgroundColor(INK)
        BorderColor::all(EDGE)
        Visibility::Hidden
        Pickable::IGNORE
    }
}

fn arrow(i: usize, wide: f32, high: f32) -> impl Scene {
    bsn! {
        Arrow(i)
        Node {
            width: px(wide),
            height: px(high),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(2)),
        }
        BackgroundColor(BAD)
        BorderColor::all(EDGE)
        Pickable::IGNORE
    }
}

fn way(i: usize) -> impl Scene {
    bsn! {
        Way(i)
        Node {
            position_type: PositionType::Absolute,
            left: percent(50),
            top: percent(50),
            width: px(2.0 * AWAY),
            height: px(2.0 * AWAY),
            margin: UiRect { left: px(-AWAY), top: px(-AWAY) },
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
        }
        template(|_| Ok(UiTransform::default()))
        Visibility::Hidden
        Pickable::IGNORE
        // Narrower outwards, to point there.
        Children [ @arrow(i, 16.0, 6.0) -- @arrow(i, 40.0, 6.0) -- @arrow(i, 70.0, 7.0) ]
    }
}

fn open(mut commands: Commands) {
    let ways: Vec<Box<dyn Scene>> = (0..MOST)
        .map(|i| Box::new(way(i)) as Box<dyn Scene>)
        .collect();
    commands.spawn_scene(bsn! {
        Node { width: percent(100), height: percent(100), position_type: PositionType::Absolute }
        Pickable::IGNORE
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            {ways}
            --
            @stroke(-1.0, -1.0)
            --
            @stroke(1.0, -1.0)
            --
            @stroke(-1.0, 1.0)
            --
            @stroke(1.0, 1.0)
        ]
    });
}

/// White for harm, yellow for none, red and wider for a kill.
#[allow(clippy::type_complexity)]
fn hits(
    strikes: Res<Strikes>,
    mut strokes: Query<(
        &Stroke,
        &mut Node,
        &mut UiTransform,
        &mut BackgroundColor,
        &mut BorderColor,
        &mut Visibility,
    )>,
) {
    for (Stroke(to), mut node, mut turn, mut color, mut border, mut visible) in &mut strokes {
        let Some((mark, age)) = strikes.mark else {
            visible.set_if_neq(Visibility::Hidden);
            continue;
        };
        visible.set_if_neq(Visibility::Inherited);
        let (paint, far) = match mark {
            Mark::Killed => (BAD, 23.0),
            Mark::Harmed => (Color::WHITE, 18.0),
            Mark::Failed => (ACCENT, 18.0),
        };
        // Clear at first, then gone quickly.
        let left = 1.0 - age / mark.lasts();
        let alpha = (left * 2.0).clamp(0.0, 1.0);
        let at = *to * (far + 5.0 * left);
        node.margin = UiRect {
            left: px(at.x - 7.0),
            top: px(at.y - 2.5),
            ..default()
        };
        turn.rotation = Rot2::radians(to.to_angle());
        color.0 = paint.with_alpha(alpha);
        *border = BorderColor::all(EDGE.with_alpha(0.6 * alpha));
    }
}

/// The turn from straight up on the screen, clockwise, to what lies towards `to`
/// for whoever looks along `ahead`. Both are ways over the ground: x, z.
fn bearing(ahead: Vec2, to: Vec2) -> f32 {
    let right = Vec2::new(-ahead.y, ahead.x);
    to.dot(right).atan2(to.dot(ahead))
}

fn ways(
    strikes: Res<Strikes>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    eye: Single<&Transform, With<Eye>>,
    mut ways: Query<(&Way, &mut UiTransform, &mut Visibility)>,
    mut arrows: Query<(&Arrow, &mut BackgroundColor, &mut BorderColor)>,
) {
    let own = field.you.and_then(|i| tanks.list.get(i));
    let flat = |v: Vec3| Vec2::new(v.x, v.z);
    // Newest first, so that one that ends does not move the others' colours.
    let recent = |i: usize| -> Option<(&Strike, Vec3)> {
        let told = strikes.got.iter().rev().filter(|s| s.age < SHOWN);
        told.filter_map(|s| Some((s, s.from?))).nth(i)
    };
    for (Way(i), mut turn, mut visible) in &mut ways {
        let Some(((_, from), own)) = recent(*i).zip(own.filter(|t| t.hp > 0)) else {
            visible.set_if_neq(Visibility::Hidden);
            continue;
        };
        visible.set_if_neq(Visibility::Inherited);
        let to = flat(from - own.pose.body.pos);
        turn.rotation = Rot2::radians(bearing(flat(*eye.forward()), to));
    }
    for (Arrow(i), mut color, mut border) in &mut arrows {
        let Some((strike, _)) = recent(*i) else {
            continue;
        };
        let alpha = ((1.0 - strike.age / SHOWN) * 2.5).clamp(0.0, 1.0);
        let paint = if strike.harmed() { BAD } else { GOOD };
        color.set_if_neq(BackgroundColor(paint.with_alpha(alpha)));
        border.set_if_neq(BorderColor::all(EDGE.with_alpha(0.6 * alpha)));
    }
}

#[cfg(test)]
mod tests {
    use std::f32::consts::{FRAC_PI_2, PI};

    use super::*;

    #[test]
    fn a_blow_from_the_right_shows_on_the_right() {
        // Looking north, along -z: east, +x, is on the right.
        let north = Vec2::NEG_Y;
        assert!(bearing(north, north).abs() < 1e-5);
        assert!((bearing(north, Vec2::X) - FRAC_PI_2).abs() < 1e-5);
        assert!((bearing(north, Vec2::NEG_X) + FRAC_PI_2).abs() < 1e-5);
        assert!((bearing(north, Vec2::Y).abs() - PI).abs() < 1e-5);
        assert!((bearing(Vec2::X, Vec2::Y) - FRAC_PI_2).abs() < 1e-5);
    }
}
