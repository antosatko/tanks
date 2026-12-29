//! What lies over a battle: its result, and the menu behind `Esc`.

use bevy::prelude::*;
use tanks_net::Score;
use tanks_sim::Winner;

use super::{Act, theme::*};
use crate::{
    Screen, Step,
    controls::Paused,
    session::{Battlefield, Session},
};

/// Seconds the server shows the result, as in `tanks-net`'s server.
const SHOWN: f32 = 12.0;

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
    let leave = if session.hosting() {
        "Leave and stop hosting"
    } else {
        "Leave"
    };
    if let Some((winner, scores)) = &field.over {
        refill(
            &mut commands,
            entity,
            bsn_list! { @result(&field, *winner, scores) },
        );
    } else if paused.0 {
        let end = when(
            session.admin,
            bsn_list! {
                @button("End the match for all", Act::EndMatch, false)
            },
        );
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
                })
                Node { width: px(310) }
            },
        );
    } else {
        refill(&mut commands, entity, Vec::<Box<dyn Scene>>::new());
    }
}

/// How a match was won, as far as the players can tell.
fn why(field: &Battlefield, scores: &[Score]) -> &'static str {
    let left = |friend: bool| {
        let on = |i: &usize| (field.seat(*i).team == field.team) == friend;
        (0..scores.len()).filter(on).any(|i| scores[i].alive)
    };
    let base = |team: u8| field.capture[team as usize] >= 99.0;
    match (left(true), left(false)) {
        (true, false) => "All enemies are destroyed.",
        (false, true) => "Your whole team is destroyed.",
        (false, false) => "Nobody is left.",
        _ if base(field.team) => "Your team took the enemy base.",
        _ if base(1 - field.team) => "The enemy took your base.",
        _ if field.time >= field.start.rules.time_limit as f32 - 1.0 => "The time is up.",
        _ => "The match was ended.",
    }
}

fn result(field: &Battlefield, winner: Winner, scores: &[Score]) -> impl Scene + use<> {
    let (title, color) = match winner {
        Winner::Team(t) if t == field.team => ("Victory", GOOD),
        Winner::Team(_) => ("Defeat", BAD),
        Winner::Draw => ("Draw", ACCENT),
    };
    let own = field.you.map(|i| {
        let mut by: Vec<f32> = scores.iter().map(|s| s.damage).collect();
        by.sort_by(|a, b| b.total_cmp(a));
        let place = by.iter().position(|d| *d <= scores[i].damage).unwrap_or(0) + 1;
        let s = &scores[i];
        let place = if s.damage > 0.0 {
            format!(", place {place} of {} by damage", scores.len())
        } else {
            String::new()
        };
        format!("You: {:.0} damage, {}{place}", s.damage, kills(s.kills))
    });
    let team = |friend: bool| -> Vec<Box<dyn Scene>> {
        let on = |i: &usize| (field.seat(*i).team == field.team) == friend;
        let mut order: Vec<usize> = (0..scores.len()).filter(on).collect();
        order.sort_by(|a, b| scores[*b].damage.total_cmp(&scores[*a].damage));
        let title = if friend { "Your team" } else { "Enemies" };
        let mut rows: Vec<Box<dyn Scene>> = vec![
            Box::new(words(title, 20.0, if friend { GOOD } else { BAD })),
            score_row(
                ["Player", "Tank", "Damage", "Kills"].map(String::from),
                QUIET,
            ),
        ];
        for i in order {
            let (seat, score) = (field.seat(i), &scores[i]);
            let color = match (Some(i) == field.you, score.alive) {
                (true, _) => ACCENT,
                (_, true) => INK,
                _ => QUIET.with_alpha(0.75),
            };
            let cells = [
                seat.name.clone(),
                field.tanks[i].0.shape.name.clone(),
                format!("{:.0}", score.damage),
                score.kills.to_string(),
            ];
            rows.push(score_row(cells, color));
        }
        rows
    };
    let (friends, enemies) = (team(true), team(false));
    let column = || Node {
        flex_direction: FlexDirection::Column,
        row_gap: px(3),
        ..default()
    };
    bsn! {
        Node {
            padding: UiRect::axes(px(26), px(16)),
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            row_gap: px(8),
            border_radius: BorderRadius::all(px(6)),
        }
        BackgroundColor(BACK)
        Children [
            @words(title, 52.0, color)
            --
            @words(why(field, scores), 20.0, INK)
            --
            @words(own.unwrap_or_default(), 19.0, ACCENT)
            --
            Node { column_gap: px(34) }
            Children [
                template(move |_| Ok(column()))
                Children [ {friends} ]
                --
                template(move |_| Ok(column()))
                Children [ {enemies} ]
            ]
            --
            @words("Dimmed: destroyed", 14.0, QUIET)
            --
            @words("", 17.0, INK)
            Left(SHOWN)
            --
            @button("Leave the game", Act::Leave, false)
        ]
    }
}

fn kills(n: u32) -> String {
    if n == 1 {
        "1 kill".into()
    } else {
        format!("{n} kills")
    }
}

fn tick(time: Res<Time>, mut texts: Query<(&mut Left, &mut Text)>) {
    for (mut left, mut text) in &mut texts {
        left.0 = (left.0 - time.delta_secs()).max(0.0);
        let now = format!("Back to the garage in {:.0} s", left.0.ceil());
        if text.0 != now {
            text.0 = now;
        }
    }
}

fn score_row(cells: [String; 4], color: Color) -> Box<dyn Scene> {
    let [name, tank, damage, kills] = cells;
    let cell = |text: String, width: f32| {
        bsn! {
            Node { width: px(width), overflow: Overflow::clip() }
            Pickable::IGNORE
            Children [ @words(text, 15.0, color) template(|_| Ok(TextLayout::no_wrap())) ]
        }
    };
    let (name, tank) = (cell(name, 110.0), cell(tank, 190.0));
    let (damage, kills) = (cell(damage, 62.0), cell(kills, 36.0));
    Box::new(bsn! {
        Node { column_gap: px(8) }
        Pickable::IGNORE
        Children [ {name} -- {tank} -- {damage} -- {kills} ]
    })
}
