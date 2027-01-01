//! What the account holds, and what it takes to unlock a tank.

use bevy::prelude::*;
use tanks_core::{Assets as Files, Tank};

use crate::{
    account::{Account, number, sum},
    session::Session,
    ui::{Act, theme::*},
};

pub fn purse(account: &Account) -> String {
    let (silver, experience) = (number(account.silver()), number(account.experience()));
    format!("{silver} silver · {experience} experience")
}

/// The price of a tank, and what is still missing.
pub fn terms(tank: &Tank, files: &Files, account: &Account) -> String {
    let id = &tank.shape.id;
    let Some(price) = account.price(id) else {
        return String::new();
    };
    let mut text = sum(price);
    let before: Vec<&str> = (account.before(id).into_iter())
        .filter_map(|b| Some(files.tank(b)?.shape.name.as_str()))
        .collect();
    if !before.is_empty() {
        text += &format!(", after {}", before.join(" or "));
    }
    text
}

/// For the page about a tank that the account lacks.
pub fn scenes(
    tank: &Tank,
    session: &Session,
    account: &Account,
    tries: bool,
) -> Vec<Box<dyn Scene>> {
    let Some(files) = &session.files else {
        return Vec::new();
    };
    let id = &tank.shape.id;
    let affords = account.affords(id);
    let color = if affords { GOOD } else { BAD };
    let text = format!("Not yours yet. It costs {}.", terms(tank, files, account));
    let mut all: Vec<Box<dyn Scene>> = vec![Box::new(words(text, 15.0, color))];
    if affords {
        let act = Act::Unlock(id.clone());
        all.push(Box::new(bsn! {
            @button("Unlock it", act, false)
            Node { align_self: AlignSelf::FlexStart }
        }));
    }
    if tries {
        all.push(Box::new(bsn! {
            @button("Test battle", Act::Try(id.clone()), false)
            Node { align_self: AlignSelf::FlexStart }
        }));
        let about = "10 against 10 with hard bots, in this tank as it was built. It earns nothing.";
        all.push(Box::new(words(about, 14.0, QUIET)));
    }
    all
}
