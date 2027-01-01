//! What lies over a battle: its result, and the menu behind `Esc`.

use bevy::prelude::*;
use tanks_net::Score;
use tanks_sim::Winner;

use super::{Act, theme::*};
use crate::{
    Screen, Step,
    controls::Paused,
    history::why,
    session::{Battlefield, Session},
};

/// Seconds until the garage opens by itself. The server would wait for 20.
const SHOWN: f32 = 7.0;
const TRIAL: &str = "A test battle earns nothing.";

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        (sheet, tick)
            .in_set(Step::Show)
            .run_if(in_state(Screen::Battle)),
    );
}

/// Holds the sheet, and what it was made from: over, paused, admin.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Sheet(Option<(bool, bool, bool)>);

#[derive(Component, Clone, Copy, Debug, Default)]
struct Left(f32);

fn open(mut commands: Commands) {
    commands.spawn_scene(bsn! {
        Sheet(None)
        Node {
            position_type: PositionType::Absolute,
            width: percent(100),
            height: percent(100),
            align_items: AlignItems::Center,
            justify_content: JustifyContent::Center,
        }
        Pickable::IGNORE
        GlobalZIndex(6)
        DespawnOnExit::<Screen>(Screen::Battle)
    });
}

fn sheet(
    field: Res<Battlefield>,
    paused: Res<Paused>,
    session: Res<Session>,
    mut sheets: Query<(Entity, &mut Sheet)>,
    mut commands: Commands,
) {
    let Ok((entity, mut sheet)) = sheets.single_mut() else {
        return;
    };
    let now = Some((field.over.is_some(), paused.0, session.admin));
    if sheet.0 == now {
        return;
    }
    sheet.0 = now;
    let leave = if field.trial {
        "Leave the test battle"
    } else if session.hosting() {
        "Leave and stop hosting"
    } else {
        "Leave"
    };
    if let Some((winner, scores)) = &field.over {
        let scene = result(&field, *winner, scores);
        refill(
            &mut commands,
            entity,
            vec![Box::new(scene) as Box<dyn Scene>],
        );
    } else if paused.0 {
        let end = when(
            session.admin && !field.trial,
            bsn_list! {
                @button("End the match for all", Act::EndMatch, false)
            },
        );
        let note = if field.trial {
            TRIAL
        } else {
            "Who leaves before the end earns nothing."
        };
        refill(
            &mut commands,
            entity,
            bsn_list! {
                @panel("Menu", bsn_list! {
                    @main_button("Back to the battle", Act::Resume)
                    --
                    @button("How to play", Act::Help(true), false)
                    --
                    {end}
                    --
                    @button(leave, Act::Leave, false)
                    --
                    @words("The battle goes on meanwhile.", 15.0, QUIET)
                    --
                    @words(note, 15.0, QUIET)
                })
                Node { width: px(310) }
            },
        );
    } else {
        refill(&mut commands, entity, Vec::<Box<dyn Scene>>::new());
    }
}

fn result(field: &Battlefield, winner: Winner, scores: &[Score]) -> impl Scene + use<> {
    let (title, symbol, color) = match winner {
        Winner::Team(t) if t == field.team => ("Victory", "victory", GOOD),
        Winner::Team(_) => ("Defeat", "defeat", BAD),
        Winner::Draw => ("Draw", "defeat", ACCENT),
    };
    bsn! {
        Node {
            padding: UiRect::axes(px(60), px(22)),
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            row_gap: px(10),
            border_radius: BorderRadius::all(px(6)),
        }
        BackgroundColor(SHADE)
        Children [
            @icon(symbol, Vec2::splat(64.0), color)
            --
            @words(title, 64.0, color)
            --
            @words(why(field, scores), 20.0, INK)
            --
            @main_button("To the garage", Act::Home)
            --
            @words("", 15.0, QUIET)
            Left(SHOWN)
        ]
    }
}

/// The summary comes up in the garage, by itself if nobody presses the button.
fn tick(
    time: Res<Time>,
    mut done: Local<bool>,
    mut texts: Query<(&mut Left, &mut Text)>,
    mut commands: Commands,
) {
    if texts.is_empty() {
        *done = false;
    }
    for (mut left, mut text) in &mut texts {
        left.0 = (left.0 - time.delta_secs()).max(0.0);
        let now = format!("The garage opens by itself in {:.0} s", left.0.ceil());
        if text.0 != now {
            text.0 = now;
        }
        if left.0 <= 0.0 && !std::mem::replace(&mut *done, true) {
            commands
                .queue(|world: &mut World| world.run_system_cached_with(super::perform, Act::Home));
        }
    }
}
