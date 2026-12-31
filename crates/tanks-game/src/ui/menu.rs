//! The first screen: play against bots, host or join.

use bevy::prelude::*;

use super::{
    Act, Field, Typed,
    garage::{
        Garage,
        mine::{self, Beneath, Page},
        offer,
    },
    saved::Saved,
    theme::*,
};
use crate::{Screen, account::Account, args::Args, session::Session};

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Menu), open.run_if(not(mine::open)))
        .add_systems(Update, (notice, accounts).run_if(in_state(Screen::Menu)));
}

#[derive(Component, Clone, Copy, Default)]
struct Notice;

#[derive(Component, Clone, Copy, Default)]
struct Accounts;

pub fn open(
    mut typed: ResMut<Typed>,
    mut garage: ResMut<Garage>,
    args: Res<Args>,
    saved: Res<Saved>,
    account: Res<Account>,
    mut commands: Commands,
) {
    garage.viewed = None;
    typed.name = account.name.clone();
    if typed.address.is_empty() {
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
            Accounts
            Node {
                position_type: PositionType::Absolute,
                top: px(24),
                right: px(24),
                width: px(360),
                padding: UiRect::all(px(12)),
                flex_direction: FlexDirection::Column,
                row_gap: px(7),
                border_radius: BorderRadius::all(px(4)),
            }
            BackgroundColor(PANEL)
            --
            @words("TANKS", 68.0, ACCENT)
            --
            @words("Two teams, one life each. Destroy the enemy or take their base.", 18.0, INK)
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

/// Who plays, what they have, and the other accounts on this computer.
fn accounts(account: Res<Account>, places: Query<(Entity, Ref<Accounts>)>, mut commands: Commands) {
    for (place, new) in &places {
        if !(new.is_added() || account.is_changed()) {
            continue;
        }
        let others: Vec<Box<dyn Scene>> = (account.others().iter())
            .map(|n| -> Box<dyn Scene> { Box::new(small(n, Act::Account(n.clone()), false)) })
            .collect();
        let change = when(
            !others.is_empty(),
            bsn_list! {
                @words("Change to", 14.0, QUIET)
                --
                Node { column_gap: px(5), row_gap: px(5), flex_wrap: FlexWrap::Wrap }
                Children [ {others} ]
            },
        );
        refill(
            &mut commands,
            place,
            bsn_list! {
                @words(account.name.clone(), 22.0, ACCENT)
                --
                @words(offer::purse(&account), 15.0, INK)
                --
                {change}
                --
                @row(bsn_list! {
                    @input(Field::Account, String::new(), 200.0)
                    --
                    @small("New account", Act::NewAccount, false)
                })
                --
                @words("Kept on this computer, without a password.", 13.0, QUIET)
            },
        );
    }
}

fn notice(session: Res<Session>, mut texts: Query<&mut Text, With<Notice>>) {
    for mut text in &mut texts {
        let now = session.notice.as_deref().unwrap_or_default();
        if text.0 != now {
            text.0 = now.to_string();
        }
    }
}
