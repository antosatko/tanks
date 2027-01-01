//! What the account holds, what a tank costs, and how far its experience has come.

use bevy::{picking::hover::Hovered, prelude::*};
use tanks_core::{
    Assets as Files, Tank,
    economy::{MILESTONES, Opens, Progress},
};

use crate::{
    account::{Account, number},
    ui::{Act, theme::*, tips},
};

/// The bar ends here, where the last milestone is.
const END: f32 = 2.0;

pub fn purse(account: &Account) -> impl Scene + use<> {
    let silver = figure("silver", number(account.silver()), 17.0, INK);
    let tokens = figure("token", number(account.tokens()), 17.0, INK);
    bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(14), flex_shrink: 0.0 }
        Children [
            Node
            Hovered(false)
            tips::Tip(tips::SILVER)
            Children [ {one(silver)} ]
            --
            Node
            Hovered(false)
            tips::Tip(tips::TOKENS)
            Children [ {one(tokens)} ]
        ]
    }
}

/// What a tank costs, in words, and what has to be done before.
pub fn terms(tank: &Tank, files: &Files, account: &Account) -> String {
    let id = &tank.shape.id;
    if let Some(fare) = account.fare(id) {
        return match fare {
            1 => "1 token a battle".into(),
            n => format!("{n} tokens a battle"),
        };
    }
    let Some(price) = account.price(id) else {
        return String::new();
    };
    let mut text = format!("{} silver", number(price));
    let before: Vec<&str> = (account.before(id).into_iter())
        .filter_map(|b| Some(files.tank(b)?.shape.name.as_str()))
        .collect();
    if !before.is_empty() {
        text += &format!(", once {} is researched", before.join(" or "));
    }
    text
}

/// For a tank that the account does not own.
pub fn scenes(tank: &Tank, files: &Files, account: &Account, tries: bool) -> Vec<Box<dyn Scene>> {
    let id = &tank.shape.id;
    let text = terms(tank, files, account);
    let mut all: Vec<Box<dyn Scene>> = Vec::new();
    let mut buttons: Vec<Box<dyn Scene>> = Vec::new();
    if account.fare(id).is_some() {
        let (color, more) = if account.plays(id) {
            (GOOD, "It is paid when the battle begins.")
        } else {
            (BAD, "Hard medals bring tokens.")
        };
        all.push(Box::new(figure("token", text, 16.0, color)));
        all.push(Box::new(words(more, 14.0, QUIET)));
    } else {
        let affords = account.affords(id);
        let color = if affords { GOOD } else { BAD };
        let text = format!("Not yours yet. It costs {text}.");
        all.push(Box::new(words(text, 15.0, color)));
        if affords {
            let act = Act::Buy(id.clone());
            buttons.push(Box::new(icon_button("silver", "Buy it", act, false)));
        }
    }
    if tries {
        let act = Act::Try(id.clone());
        buttons.push(Box::new(bsn! {
            @button("Test battle", act, false)
            Hovered(false)
            tips::Tip(tips::TRIAL)
        }));
    }
    all.push(Box::new(row(buttons)));
    all
}

fn milestone(what: Opens, place: usize) -> (&'static str, &'static str) {
    match (what, place) {
        (Opens::Slot, 0) => ("upgrade", "A first place for an upgrade."),
        (Opens::Slot, 2) => ("upgrade", "A second place for an upgrade."),
        (Opens::Slot, _) => ("upgrade", "A third place for an upgrade."),
        (Opens::Paint, _) => ("paint", "You may paint the tank."),
        (Opens::Research, _) => (
            "tree",
            "The tank is researched: those it leads to can be bought.",
        ),
        (Opens::Marks, _) => (
            "medal",
            "Marks on the gun, for the damage in your last battles.",
        ),
    }
}

/// What the next milestone opens, in a few words.
pub fn next(progress: Progress) -> String {
    let Some((share, what)) = progress.next() else {
        return "Everything is open.".into();
    };
    let what = match what {
        Opens::Slot => "a place for an upgrade",
        Opens::Paint => "painting",
        Opens::Research => "research of the next tank",
        Opens::Marks => "marks on the gun",
    };
    let left = progress.at(share) - progress.experience;
    format!("{} more for {what}", number(left))
}

/// The tank's experience as a bar with its milestones. `from` is where it stood
/// before the last battle.
pub fn course(progress: Progress, from: Option<u32>) -> Box<dyn Scene> {
    let part = |x: u32| 100.0 * (x as f32 / progress.whole.max(1) as f32 / END).min(1.0);
    let (now, before) = (
        part(progress.experience),
        part(from.unwrap_or(progress.experience)),
    );
    let marks = MILESTONES.iter().enumerate().map(|(i, (share, what))| {
        let (name, tip) = milestone(*what, i);
        let reached = progress.experience >= progress.at(*share);
        let color = if reached {
            ACCENT
        } else {
            QUIET.with_alpha(0.55)
        };
        let at = 100.0 * share / END;
        let text = number(progress.at(*share));
        let mark: Box<dyn Scene> = Box::new(bsn! {
            Node {
                position_type: PositionType::Absolute,
                left: percent(at),
                top: px(-3),
                width: px(36),
                margin: UiRect::left(px(-18)),
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(2),
            }
            Hovered(false)
            tips::Tip(tip)
            Children [
                Node { width: px(2), height: px(16) }
                BackgroundColor(color)
                --
                @icon(name, Vec2::splat(17.0), color)
                --
                @words(text, 11.0, color)
                template(|_| Ok(TextLayout::no_wrap()))
            ]
        });
        mark
    });
    let marks: Vec<Box<dyn Scene>> = marks.collect();
    Box::new(bsn! {
        Node { height: px(52), padding: UiRect::new(px(2), px(14), px(4), px(0)), flex_shrink: 0.0 }
        Children [
            Node { width: percent(100), height: px(10) }
            BackgroundColor(HOLLOW)
            Children [
                Node { position_type: PositionType::Absolute, width: percent(now), height: percent(100) }
                BackgroundColor(GOOD)
                --
                Node { position_type: PositionType::Absolute, width: percent(before), height: percent(100) }
                BackgroundColor(ACCENT)
                --
                {marks}
            ]
        ]
    })
}

/// The course with its figures.
pub fn standing(progress: Progress) -> Vec<Box<dyn Scene>> {
    let text = format!(
        "{} / {}",
        number(progress.experience),
        number(progress.whole)
    );
    vec![
        Box::new(bsn! {
            Node { align_items: AlignItems::Center, column_gap: px(10), flex_shrink: 0.0 }
            Children [
                @figure("experience", text, 15.0, INK)
                --
                @words(next(progress), 14.0, QUIET)
            ]
        }),
        course(progress, None),
    ]
}
