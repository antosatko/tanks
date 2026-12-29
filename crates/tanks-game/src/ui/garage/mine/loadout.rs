//! The page of upgrades: those that fit the tank, those it carries, and what
//! they make of its figures.

use std::sync::Arc;

use bevy::{
    input_focus::tab_navigation::TabIndex, picking::hover::Hovered, prelude::*, ui_widgets::Button,
};
use tanks_core::{Assets as Files, Setup, Tank, setup::SLOTS};

use crate::{
    setups::Setups,
    ui::{Act, garage::Garage, theme::*},
    upgrades::{self, Change, Upgrade, choose},
};

type Scenes = Vec<Box<dyn Scene>>;

/// Takes an upgrade along or leaves it. Another of the same kind makes room.
pub fn toggle(id: &str, files: &Files, garage: &Garage, setups: &mut Setups) {
    let Some(tank) = garage.viewed.as_ref().and_then(|t| files.tank(t)) else {
        return;
    };
    let mut setup = setups.of(&tank.shape.id);
    setup.upgrades = toggled(&upgrades::list(files), tank, &setup.upgrades, id);
    setups.set(&tank.shape.id, setup);
}

fn toggled(all: &[Upgrade], tank: &Tank, old: &[String], id: &str) -> Vec<String> {
    let mut kept = choose(all, tank, old);
    if kept.iter().any(|u| u.id == id) {
        kept.retain(|u| u.id != id);
    } else if let Some(new) = all.iter().find(|u| u.id == id && u.fits(tank)) {
        kept.retain(|u| u.kind != new.kind);
        if kept.len() < SLOTS {
            kept.push(new);
        } else {
            return old.to_vec();
        }
    }
    kept.into_iter().map(|u| u.id.clone()).collect()
}

/// The left side: what fits this tank, by kind.
pub fn choice(files: &Files, tank: &Tank, setup: &Setup) -> Scenes {
    let list = upgrades::list(files);
    let carried = choose(&list, tank, &setup.upgrades);
    let full = carried.len() >= SLOTS;
    let (line, color) = if full {
        (
            "All places are taken. Take one off, or choose another of the same kind.",
            ACCENT,
        )
    } else {
        (
            "Each gives something and costs something. A tank carries one of each kind.",
            QUIET,
        )
    };
    let mut all: Scenes = vec![
        Box::new(words("Upgrades for this tank", 20.0, ACCENT)),
        Box::new(words(line, 15.0, color)),
    ];
    let mut kinds = Vec::new();
    for u in list.iter().filter(|u| u.fits(tank)) {
        if !kinds.contains(&u.kind) {
            kinds.push(u.kind);
        }
    }
    for kind in kinds {
        all.push(Box::new(bsn! {
            @words(kind.name(), 16.0, ACCENT)
            Node { margin: UiRect::top(px(4)) }
        }));
        let room = !full || carried.iter().any(|c| c.kind == kind);
        for u in list.iter().filter(|u| u.kind == kind && u.fits(tank)) {
            let own = carried.iter().any(|c| c.id == u.id);
            all.push(card(u, own, room));
        }
    }
    all
}

fn card(u: &Upgrade, own: bool, room: bool) -> Box<dyn Scene> {
    let pale = |color: Color| color.with_alpha(if room { 1.0 } else { 0.45 });
    let changes = |changes: Vec<Change>, color: Color| -> Scenes {
        let text = |c: Change| format!("{} {}", c.name, c.amount).trim().to_string();
        let lines = changes.into_iter().map(text);
        lines
            .map(|t| Box::new(words(t, 14.0, pale(color))) as Box<dyn Scene>)
            .collect()
    };
    let (gains, costs) = (changes(u.gains(), GOOD), changes(u.costs(), BAD));
    let (id, name, about) = (u.id.clone(), u.name.clone(), u.about.clone());
    let mark = if own { "Carried" } else { "" };
    let (ink, quiet) = (pale(INK), pale(QUIET));
    Box::new(bsn! {
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(own)
        Weight::Usual
        template(move |_| Ok(Act::Upgrade(id.clone())))
        Node {
            padding: UiRect::axes(px(10), px(7)),
            flex_direction: FlexDirection::Column,
            row_gap: px(1),
            border_radius: BorderRadius::all(px(3)),
            flex_shrink: 0.0,
        }
        BackgroundColor(PANEL)
        Children [
            Node { justify_content: JustifyContent::SpaceBetween }
            Pickable::IGNORE
            Children [ @words(name, 17.0, ink) -- @words(mark, 14.0, ACCENT) ]
            --
            @words(about, 14.0, quiet)
            --
            Node { column_gap: px(12), flex_wrap: FlexWrap::Wrap }
            Pickable::IGNORE
            Children [ {gains} -- {costs} ]
        ]
    })
}

/// The right side: the places, and the tank before and after.
pub fn carried(files: &Files, tank: &Arc<Tank>, setup: &Setup) -> Scenes {
    let list = upgrades::list(files);
    let carried = choose(&list, tank, &setup.upgrades);
    let count = format!("Carried: {} of {SLOTS}", carried.len());
    let mut all: Scenes = vec![Box::new(words(count, 20.0, ACCENT))];
    for place in 0..SLOTS {
        let (name, color, off): (_, _, Box<dyn SceneList>) = match carried.get(place) {
            Some(u) => {
                let act = Act::Upgrade(u.id.clone());
                let off = bsn_list! { @small("Take off", act, false) };
                (u.name.clone(), INK, Box::new(off))
            }
            None => {
                let none: Scenes = Vec::new();
                ("Free place".into(), QUIET, Box::new(none))
            }
        };
        all.push(Box::new(bsn! {
            Node {
                min_height: px(34),
                padding: UiRect::axes(px(8), px(4)),
                align_items: AlignItems::Center,
                justify_content: JustifyContent::SpaceBetween,
                border_radius: BorderRadius::all(px(3)),
                flex_shrink: 0.0,
            }
            BackgroundColor(HOLLOW)
            Children [ @words(name, 16.0, color) -- {off} ]
        }));
    }
    all.push(Box::new(bsn! {
        @words("What they change", 20.0, ACCENT)
        Node { margin: UiRect::top(px(6)) }
    }));
    let after = upgrades::equip(files, tank, &setup.upgrades);
    let figures = upgrades::figures(tank, &after);
    if figures.is_empty() {
        let line = "Nothing yet. Choose upgrades on the left, and you see here what the tank gains and loses.";
        all.push(Box::new(words(line, 15.0, QUIET)));
        return all;
    }
    all.push(line("", "before", "after", QUIET));
    for f in figures {
        let color = if f.better { GOOD } else { BAD };
        all.push(line(&f.name, &f.before, &f.after, color));
    }
    all
}

fn line(what: &str, before: &str, after: &str, color: Color) -> Box<dyn Scene> {
    let (what, before, after) = (what.to_string(), before.to_string(), after.to_string());
    Box::new(bsn! {
        Node { flex_shrink: 0.0, column_gap: px(6) }
        Children [
            Node { width: px(136), flex_shrink: 0.0 }
            Children [ @words(what, 15.0, QUIET) ]
            --
            Node { width: px(80), flex_shrink: 0.0 }
            Children [ @words(before, 15.0, INK) ]
            --
            Node { width: px(80), flex_shrink: 0.0 }
            Children [ @words(after, 15.0, color) ]
        ]
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_tank_carries_one_upgrade_of_each_kind() {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
        let files = Files::load(root).unwrap();
        let list = upgrades::list(&files);
        let tank = files.tank("t7-skoda-t-40").unwrap();
        let mut ids: Vec<String> = vec!["unknown".into()];
        for (id, left) in [
            ("rammer", vec!["rammer"]),
            ("tuned-engine", vec!["rammer", "tuned-engine"]),
            ("steady-mount", vec!["tuned-engine", "steady-mount"]),
            ("tuned-engine", vec!["steady-mount"]),
        ] {
            ids = toggled(&list, tank, &ids, id);
            assert_eq!(ids, left);
        }
        let after = upgrades::equip(&files, tank, &ids);
        assert!(!upgrades::figures(tank, &after).is_empty());
    }
}
