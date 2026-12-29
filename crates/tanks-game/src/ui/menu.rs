//! The first screen: play against bots, host or join.

use bevy::prelude::*;

use super::{
    Act, Field, Typed,
    garage::{
        Garage,
        mine::{self, Beneath, Page},
    },
    saved::Saved,
    theme::*,
};
use crate::{Screen, args::Args, session::Session};

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Menu), open.run_if(not(mine::open)))
        .add_systems(Update, notice.run_if(in_state(Screen::Menu)));
}

#[derive(Component, Clone, Copy, Default)]
struct Notice;

pub fn open(
    mut typed: ResMut<Typed>,
    mut garage: ResMut<Garage>,
    args: Res<Args>,
    saved: Res<Saved>,
    mut commands: Commands,
) {
    garage.viewed = None;
    if typed.name.is_empty() {
        typed.name = args.name.clone().unwrap_or_else(|| saved.name.clone());
        typed.address = args.join.clone().unwrap_or_else(|| saved.address.clone());
    }
    let field = |label: &str, field: Field, text: String| {
        let label = label.to_string();
        bsn! {
            Node { align_items: AlignItems::Center, column_gap: px(10) }
            Children [
                Node { width: px(120) }
                Children [ @words(label, 16.0, QUIET) ]
                --
                @input(field, text, 230.0)
            ]
        }
    };
    let name = field("Your name", Field::Name, typed.name.clone());
    let address = field("Host's address", Field::Address, typed.address.clone());
    let password = field("Password, if any", Field::Password, typed.password.clone());
    commands.spawn_scene(bsn! {
        Beneath
        Node {
            width: percent(100),
            height: percent(100),
            padding: UiRect::left(px(56)),
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::FlexStart,
            justify_content: JustifyContent::Center,
            row_gap: px(13),
        }
        Pickable::IGNORE
        DespawnOnExit::<Screen>(Screen::Menu)
        Children [
            @words("TANKS", 68.0, ACCENT)
            --
            @words("Two teams, one life each. Destroy the enemy or take their base.", 18.0, INK)
            --
            {name}
            --
            @main_button("Play against bots", Act::Play)
            Node { width: px(400) }
            --
            @words("New here? Start with this. You choose a tank and begin when you like.", 15.0, QUIET)
            --
            @button("My garage", Act::Mine(Some(Page::Tank)), false)
            Node { width: px(400) }
            --
            @words("All tanks: look at them, paint them and give them upgrades.", 15.0, QUIET)
            --
            @panel("Play with others", bsn_list! {
                @words("One of you hosts on their computer. The others type the address that the host's lobby shows.", 15.0, QUIET)
                --
                {password}
                --
                {address}
                --
                Node { column_gap: px(10), margin: UiRect::top(px(4)) }
                Children [
                    @button("Join", Act::Join, false)
                    --
                    @button("Host a game", Act::Host, false)
                ]
            })
            Node { width: px(400) }
            --
            @words("", 17.0, BAD)
            Notice
            Node { max_width: px(480) }
            --
            @row(bsn_list! {
                @button("How to play", Act::Help(true), false)
                --
                @button("Settings", Act::Settings(true), false)
                --
                @button("Quit", Act::Quit, false)
            })
        ]
    });
}

fn notice(session: Res<Session>, mut texts: Query<&mut Text, With<Notice>>) {
    for mut text in &mut texts {
        let now = session.notice.as_deref().unwrap_or_default();
        if text.0 != now {
            text.0 = now.to_string();
        }
    }
}
