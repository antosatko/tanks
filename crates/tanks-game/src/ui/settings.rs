//! The settings sheet: general preferences, sound, and controls.

use bevy::prelude::*;
use tanks_core::BotSkill;

use super::{Act, Field, Typed, help, saved::Saved, theme::*};
use crate::Screen;

pub fn plugin(app: &mut App) {
    app.init_resource::<SettingsMenu>()
        .add_systems(Update, (close, sync).chain());
}

/// Which page of the settings sheet is open.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Tab {
    #[default]
    General,
    Audio,
    Controls,
}

/// A preference changed from the settings sheet.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Setting {
    Hints,
    MasterVolume(u8),
    EffectsVolume(u8),
    Sensitivity(u8),
    InvertLook,
}

#[derive(Resource, Default)]
pub struct SettingsMenu {
    pub open: bool,
    pub tab: Tab,
}

#[derive(Component, Clone, Copy, Debug, Default)]
struct Page;

/// The tab and preferences the page was last made from.
#[derive(Component, Clone, Debug, Default)]
struct Shown(Option<String>);

/// Escape closes the sheet without leaving the page under it.
fn close(
    keys: Res<ButtonInput<KeyCode>>,
    screen: Res<State<Screen>>,
    mut menu: ResMut<SettingsMenu>,
) {
    if *screen.get() != Screen::Battle && menu.open && keys.just_pressed(KeyCode::Escape) {
        menu.open = false;
    }
}

fn sync(
    menu: Res<SettingsMenu>,
    saved: Res<Saved>,
    typed: Res<Typed>,
    mut pages: Query<(Entity, &mut Shown), With<Page>>,
    mut commands: Commands,
) {
    if !menu.is_changed() && !saved.is_changed() {
        return;
    }
    if !menu.open {
        for (entity, _) in &pages {
            commands.entity(entity).despawn();
        }
        return;
    }

    let key = format!("{:?}{:?}", menu.tab, &*saved);
    if pages.is_empty() {
        let content = content(&menu, &saved, &typed);
        commands.spawn_scene(bsn! {
            Page
            template(move |_| Ok(Shown(Some(key.clone()))))
            Node {
                position_type: PositionType::Absolute,
                width: percent(100),
                height: percent(100),
                padding: UiRect::all(px(20)),
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                justify_content: JustifyContent::Center,
                row_gap: px(14),
            }
            BackgroundColor(BACK)
            GlobalZIndex(40)
            Children [ {content} ]
        });
        return;
    }

    let Ok((entity, mut shown)) = pages.single_mut() else {
        return;
    };
    if shown.0.as_ref() == Some(&key) {
        return;
    }
    shown.0 = Some(key);
    refill(&mut commands, entity, content(&menu, &saved, &typed));
}

fn content(menu: &SettingsMenu, saved: &Saved, typed: &Typed) -> Vec<Box<dyn Scene>> {
    let tabs = bsn! {
        Node { column_gap: px(6) }
        Children [
            @small("General", Act::SettingsTab(Tab::General), menu.tab == Tab::General)
            --
            @small("Audio", Act::SettingsTab(Tab::Audio), menu.tab == Tab::Audio)
            --
            @small("Controls", Act::SettingsTab(Tab::Controls), menu.tab == Tab::Controls)
        ]
    };
    let body = match menu.tab {
        Tab::General => general(saved, typed),
        Tab::Audio => audio(saved),
        Tab::Controls => controls(saved),
    };
    vec![
        Box::new(words("Settings", 34.0, ACCENT)),
        Box::new(tabs),
        Box::new(bsn! {
            Node {
                width: px(650),
                padding: UiRect::all(px(16)),
                flex_direction: FlexDirection::Column,
                row_gap: px(10),
                border_radius: BorderRadius::all(px(4)),
            }
            BackgroundColor(PANEL)
            Children [ {body} ]
        }),
        Box::new(main_button("Back to the garage", Act::Settings(false))),
    ]
}

fn general(saved: &Saved, typed: &Typed) -> Vec<Box<dyn Scene>> {
    let name = bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(8) }
        Children [
            Node { width: px(120), flex_shrink: 0.0 }
            Children [ @words("Account name", 15.0, QUIET) ]
            --
            @input(Field::Name, typed.name.clone(), 250.0)
            --
            @small("Save name", Act::SaveName, false)
        ]
    };
    let mut skills: Vec<Box<dyn Scene>> = vec![Box::new(words("Default bot skill", 15.0, QUIET))];
    for skill in [BotSkill::Easy, BotSkill::Normal, BotSkill::Hard] {
        skills.push(Box::new(small(
            format!("{skill:?}"),
            Act::Skill(skill),
            saved.skill == skill,
        )));
    }
    let hints = if saved.hinted {
        "Short hints: off"
    } else {
        "Short hints: on"
    };
    vec![
        Box::new(name),
        Box::new(bsn! {
            Node { flex_direction: FlexDirection::Column, row_gap: px(6) }
            Children [ {skills} ]
        }),
        Box::new(small(hints, Act::Setting(Setting::Hints), !saved.hinted)),
        Box::new(words(
            "Preferences are saved on this computer.",
            14.0,
            QUIET,
        )),
    ]
}

fn audio(saved: &Saved) -> Vec<Box<dyn Scene>> {
    vec![
        Box::new(volume("Master volume", saved.master_volume, true)),
        Box::new(volume("Effects volume", saved.effects_volume, false)),
        Box::new(words(
            "Volume changes are saved automatically.",
            14.0,
            QUIET,
        )),
    ]
}

fn volume(label: &str, current: u8, master: bool) -> Box<dyn Scene> {
    let label = label.to_string();
    let mut choices: Vec<Box<dyn Scene>> = Vec::new();
    for value in [0, 25, 50, 75, 100] {
        let setting = if master {
            Setting::MasterVolume(value)
        } else {
            Setting::EffectsVolume(value)
        };
        choices.push(Box::new(small(
            format!("{value}%"),
            Act::Setting(setting),
            current == value,
        )));
    }
    Box::new(bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(10) }
        Children [
            Node { width: px(140), flex_shrink: 0.0 }
            Children [ @words(label, 15.0, QUIET) ]
            --
            Node { column_gap: px(4) }
            Children [ {choices} ]
        ]
    })
}

fn controls(saved: &Saved) -> Vec<Box<dyn Scene>> {
    let mut sensitivity: Vec<Box<dyn Scene>> = Vec::new();
    for value in [50, 100, 150] {
        sensitivity.push(Box::new(small(
            format!("{value}%"),
            Act::Setting(Setting::Sensitivity(value)),
            saved.sensitivity == value,
        )));
    }
    let invert = if saved.invert_look {
        "Invert look: on"
    } else {
        "Invert look: off"
    };
    let mut all: Vec<Box<dyn Scene>> = vec![
        Box::new(bsn! {
            Node { align_items: AlignItems::Center, column_gap: px(10) }
            Children [
                Node { width: px(140), flex_shrink: 0.0 }
                Children [ @words("Mouse sensitivity", 15.0, QUIET) ]
                --
                Node { column_gap: px(4) }
                Children [ {sensitivity} ]
            ]
        }),
        Box::new(small(
            invert,
            Act::Setting(Setting::InvertLook),
            saved.invert_look,
        )),
        Box::new(words("Keys", 16.0, ACCENT)),
    ];
    all.extend(help::keys(14.0, 110.0));
    all
}
