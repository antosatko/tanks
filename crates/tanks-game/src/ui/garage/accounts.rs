//! Who plays: the accounts on this computer.

use bevy::prelude::*;

use crate::{
    account::{Account, number},
    ui::{Act, Field, theme::*},
};

pub fn scenes(account: &Account) -> Vec<Box<dyn Scene>> {
    let battles: u32 = account.deeds().map(|d| d.1.battles).sum();
    let wins: u32 = account.deeds().map(|d| d.1.wins).sum();
    let share = 100.0 * wins as f32 / battles.max(1) as f32;
    let line = format!("{} battles, {share:.0}% won", number(battles));
    let others: Vec<Box<dyn Scene>> = (account.others().iter())
        .map(|n| -> Box<dyn Scene> { Box::new(button(n, Act::Account(n.clone()), false)) })
        .collect();
    let change = when(
        !others.is_empty(),
        bsn_list! {
            @panel("Change to", bsn_list! {
                Node { column_gap: px(6), row_gap: px(6), flex_wrap: FlexWrap::Wrap }
                Children [ {others} ]
            })
            Node { width: px(460) }
        },
    );
    let silver = figure(
        "silver",
        format!("{} silver", number(account.silver())),
        16.0,
        INK,
    );
    let tokens = format!("{} experimental tokens", number(account.tokens()));
    let tokens = figure("token", tokens, 16.0, INK);
    vec![Box::new(bsn! {
        Node {
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            row_gap: px(12),
            padding: UiRect::top(px(30)),
        }
        Children [
            @panel("Account", bsn_list! {
                @words(account.name.clone(), 30.0, ACCENT)
                --
                @words(line, 16.0, INK)
                --
                {one(silver)}
                --
                {one(tokens)}
                --
                @words("Kept on this computer, without a password. The settings change its name.", 14.0, QUIET)
            })
            Node { width: px(460) }
            --
            {change}
            --
            @panel("New account", bsn_list! {
                @row(bsn_list! {
                    @input(Field::Account, String::new(), 290.0)
                    --
                    @button("Create", Act::NewAccount, false)
                })
            })
            Node { width: px(460) }
        ]
    })]
}
