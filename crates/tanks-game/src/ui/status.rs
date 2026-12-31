//! The two teams, and the hints of the first battle.

use bevy::prelude::*;

use super::{help, hud::alive, lobby::roman, saved::Saved, theme::*};
use crate::{
    Screen, Step,
    controls::{Paused, Wishes},
    session::Battlefield,
    tanks::Tanks,
};

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        (lists, hints)
            .in_set(Step::Show)
            .run_if(in_state(Screen::Battle)),
    );
}

#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Place {
    #[default]
    Friends,
    Enemies,
    Hints,
}

/// What a place was last made from.
#[derive(Component, Clone, Debug, Default)]
struct Shown(String);

fn place(place: Place, back: Color, node: Node) -> impl SceneList {
    bsn_list! {
        template(move |_| Ok(place))
        Shown("")
        template(move |_| Ok(Node { flex_direction: FlexDirection::Column, ..node.clone() }))
        BackgroundColor(back)
        Pickable::IGNORE
    }
}

fn open(mut commands: Commands) {
    let list = Node {
        width: px(230),
        padding: UiRect::axes(px(9), px(6)),
        row_gap: px(1),
        border_radius: BorderRadius::all(px(4)),
        ..default()
    };
    let friends = place(Place::Friends, SHADE, list.clone());
    let hints = place(
        Place::Hints,
        SHADE,
        Node {
            display: Display::None,
            ..list.clone()
        },
    );
    let enemies = place(
        Place::Enemies,
        SHADE,
        Node {
            position_type: PositionType::Absolute,
            right: px(16),
            top: px(12),
            ..list
        },
    );
    commands.spawn_scene(bsn! {
        Node { width: percent(100), height: percent(100), position_type: PositionType::Absolute }
        Pickable::IGNORE
        GlobalZIndex(5)
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            Node {
                position_type: PositionType::Absolute,
                left: px(16),
                top: px(12),
                flex_direction: FlexDirection::Column,
                row_gap: px(8),
            }
            Pickable::IGNORE
            Children [
                {friends}
                --
                {hints}
            ]
            --
            {enemies}
        ]
    });
}

fn lists(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    wishes: Res<Wishes>,
    mut places: Query<(Entity, &Place, &mut Shown)>,
    mut commands: Commands,
) {
    let more = wishes.details;
    for (entity, place, mut shown) in &mut places {
        let friends = match place {
            Place::Friends => true,
            Place::Enemies => false,
            _ => continue,
        };
        let all = field.start.roster.iter().enumerate();
        let seats: Vec<usize> = all
            .filter(|(_, s)| (s.team == field.team) == friends)
            .map(|(i, _)| i)
            .collect();
        let mut key = format!("{more}");
        for &i in &seats {
            let hp = tanks.list.get(i).map_or(0, |t| t.hp);
            // The exact health matters only while it is shown.
            key += &format!(" {}", if more { hp } else { hp.min(1) });
        }
        if shown.0 == key {
            continue;
        }
        shown.0 = key;
        let title = if friends { "Your team" } else { "Enemies" };
        let mut lines: Vec<Box<dyn Scene>> = vec![Box::new(words(
            title,
            15.0,
            if friends { GOOD } else { BAD },
        ))];
        for i in seats {
            let shape = &field.tanks[i].0.shape;
            let color = match (alive(&tanks, i), Some(i) == field.you) {
                (false, _) => QUIET.with_alpha(0.5),
                (_, true) => ACCENT,
                _ => INK,
            };
            let right = if more {
                format!("{}  {} HP", roman(shape.tier), tanks.list[i].hp)
            } else {
                field.seat(i).name.clone()
            };
            let tank = shape.name.clone();
            lines.push(Box::new(bsn! {
                Node { justify_content: JustifyContent::SpaceBetween, column_gap: px(8), height: px(20) }
                Pickable::IGNORE
                Children [
                    Node { overflow: Overflow::clip(), flex_shrink: 1.0, min_width: px(0) }
                    Pickable::IGNORE
                    Children [ @words(tank, 15.0, color) template(|_| Ok(TextLayout::no_wrap())) ]
                    --
                    Node { flex_shrink: 0.0 }
                    Pickable::IGNORE
                    Children [ @words(right, 13.0, {QUIET.with_alpha(color.alpha())}) ]
                ]
            }));
        }
        refill(&mut commands, entity, lines);
    }
}

/// The most needed keys, until the player puts them away with `H`.
fn hints(
    keys: Res<ButtonInput<KeyCode>>,
    paused: Res<Paused>,
    mut saved: ResMut<Saved>,
    mut places: Query<(Entity, &Place, &mut Shown, &mut Node)>,
    mut commands: Commands,
) {
    if keys.just_pressed(KeyCode::KeyH) && !paused.0 {
        saved.hinted = !saved.hinted;
    }
    for (entity, place, mut shown, mut node) in &mut places {
        let now = if saved.hinted { "off" } else { "on" };
        if *place != Place::Hints || shown.0 == now {
            continue;
        }
        shown.0 = now.into();
        node.display = if saved.hinted {
            Display::None
        } else {
            Display::Flex
        };
        let mut lines = help::keys(14.0, 88.0);
        lines.truncate(7);
        lines.push(Box::new(words("H hides this", 14.0, QUIET)));
        refill(&mut commands, entity, lines);
    }
}
