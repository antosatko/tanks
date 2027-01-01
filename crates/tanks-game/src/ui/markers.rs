//! Names and health over the tanks in sight.

use bevy::prelude::*;

use super::theme::*;
use crate::{
    Screen, Step, aim::Aim, camera::Eye, controls::Wishes, session::Battlefield, tanks::Tanks,
    world::team_color,
};

const WIDTH: f32 = 90.0;

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        (follow, write)
            .in_set(Step::Show)
            .run_if(in_state(Screen::Battle)),
    );
}

/// The marker of the tank in a seat.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Marker(usize);

#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Name(usize);

#[derive(Component, Clone, Copy, Debug, Default)]
struct Health(usize);

fn open(field: Res<Battlefield>, mut commands: Commands) {
    let mut markers: Vec<Box<dyn Scene>> = Vec::new();
    for (i, seat) in field.start.roster.iter().enumerate() {
        if Some(i) == field.you {
            continue;
        }
        let friend = seat.team == field.team;
        let (color, letters) = (team_color(friend), if friend { GOOD } else { BAD });
        markers.push(Box::new(bsn! {
            Marker(i)
            Node {
                position_type: PositionType::Absolute,
                width: px(WIDTH),
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(2),
            }
            Visibility::Hidden
            Pickable::IGNORE
            Children [
                @words("", 16.0, letters)
                Name(i)
                template(|_| Ok(TextLayout::no_wrap()))
                template(|_| Ok(shadow()))
                --
                Node { width: px(60), height: px(5) }
                BackgroundColor(SHADE)
                Pickable::IGNORE
                Children [
                    Health(i)
                    Node { height: percent(100) }
                    BackgroundColor(color)
                    Pickable::IGNORE
                ]
            ]
        }));
    }
    commands.spawn_scene(bsn! {
        Node { width: percent(100), height: percent(100), position_type: PositionType::Absolute }
        Pickable::IGNORE
        GlobalZIndex(-1)
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [ {markers} ]
    });
}

fn follow(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    scale: Res<UiScale>,
    eye: Single<(&Camera, &Transform), With<Eye>>,
    mut markers: Query<(&Marker, &mut Node, &mut Visibility)>,
) {
    let (camera, place) = *eye;
    let place = GlobalTransform::from(*place);
    for (Marker(i), mut node, mut visible) in &mut markers {
        let t = &tanks.list[*i];
        let top = field.tanks[*i].0.shape.bounds.max.y + 1.2;
        let at = (t.known && t.hp > 0)
            .then(|| {
                camera
                    .world_to_viewport(&place, t.pose.body.pos + Vec3::Y * top)
                    .ok()
            })
            .flatten();
        let Some(at) = at else {
            visible.set_if_neq(Visibility::Hidden);
            continue;
        };
        visible.set_if_neq(Visibility::Inherited);
        let at = at / scale.0;
        node.left = px(at.x - WIDTH / 2.0);
        node.top = px(at.y - 28.0);
    }
}

fn write(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    aim: Res<Aim>,
    wishes: Res<Wishes>,
    mut names: Query<(&Name, &mut Text)>,
    mut bars: Query<(&Health, &mut Node)>,
) {
    for (Name(i), mut text) in &mut names {
        let tank = &field.tanks[*i].0.shape.name;
        let now = if wishes.details || aim.enemy == Some(*i) {
            format!("{tank}\n{}  {} HP", field.seat(*i).name, tanks.list[*i].hp)
        } else {
            tank.clone()
        };
        if text.0 != now {
            text.0 = now;
        }
    }
    for (Health(i), mut node) in &mut bars {
        let share = tanks.list[*i].hp as f32 / field.tanks[*i].0.stats.hp;
        node.width = percent(share.clamp(0.0, 1.0) * 100.0);
    }
}
