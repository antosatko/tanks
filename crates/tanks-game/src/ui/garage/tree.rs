//! The tech tree: the tanks of a nation in columns from tier I down, on a
//! sheet, and a button for each nation. A click chooses a tank as in the list, and
//! one that is locked can be bought here.

use bevy::{
    input_focus::tab_navigation::TabIndex, picking::hover::Hovered, prelude::*, ui_widgets::Button,
};
use tanks_core::{
    Assets as Files, Tank,
    tree::{Tree, ways},
};

use super::{
    Garage, Lock, Page as At,
    frame::{HEAD, paint_of},
    offer, picked,
};
use crate::{
    Screen,
    account::Account,
    session::Session,
    ui::{Act, theme::*},
};

/// A card, and from one card to the next.
const CARD: Vec2 = Vec2::new(74.0, 80.0);
const STEP: Vec2 = Vec2::new(79.0, 99.0);
/// Between lines beside each other that run across.
const LANE: f32 = 5.0;
/// Room for the tiers at the left and for a word on top.
const LEFT: f32 = 30.0;
const TOP: f32 = 24.0;
/// Cards beside each other among the tanks that stand apart.
const APART: usize = 2;
const LINE: Color = Color::srgb(0.5, 0.48, 0.36);

pub fn plugin(app: &mut App) {
    app.add_systems(
        Update,
        (show, mark).chain().run_if(not(in_state(Screen::Battle))),
    )
    .add_systems(OnEnter(Screen::Battle), clear);
}

/// The whole page, and the nation it shows.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Page(usize);

/// The tank a card stands for, by its place among all.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Card(usize);

#[derive(Component, Clone, Copy, Debug, Default)]
struct Picture(usize);

/// Tells about the chosen tank.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Remark;

/// How far its experience has come, along the lower edge of a card.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Done(usize);

/// Holds the button that unlocks the chosen tank, and what it was made for.
#[derive(Component, Clone, Debug, Default)]
struct Unlock(Option<(String, bool)>);

/// The name on a card, whose colour tells whether the tank is the player's.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Name(usize);

fn clear(pages: Query<Entity, With<Page>>, mut commands: Commands) {
    for page in &pages {
        commands.entity(page).despawn();
    }
}

fn show(
    session: Res<Session>,
    garage: Res<Garage>,
    pages: Query<(Entity, &Page)>,
    mut commands: Commands,
) {
    let nation = garage.nation;
    let mut open = false;
    for (page, shown) in &pages {
        if garage.page == At::Tree && shown.0 == nation {
            open = true;
        } else {
            commands.entity(page).despawn();
        }
    }
    if open || garage.page != At::Tree {
        return;
    }
    let Some(files) = &session.files else { return };
    let tree = files.tree().unwrap_or_else(|e| {
        warn!("{e}");
        Tree::default()
    });
    let nations = tree.nations();
    let (size, contents) = drawing(files, &tree, nations.get(nation).copied());
    let tabs: Vec<Box<dyn Scene>> = (nations.iter().enumerate())
        .map(|(n, name)| -> Box<dyn Scene> { Box::new(small(*name, Act::Nation(n), n == nation)) })
        .collect();
    let wide = size.x + 10.0;
    commands.spawn_scene(bsn! {
        Page(nation)
        Node {
            position_type: PositionType::Absolute,
            top: px(HEAD),
            left: px(0),
            right: px(0),
            bottom: px(0),
            padding: UiRect::new(px(10), px(10), px(2), px(10)),
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            row_gap: px(6),
        }
        GlobalZIndex(6)
        BackgroundColor(BACK)
        Children [
            Node { min_height: px(30), align_items: AlignItems::Center, column_gap: px(12) }
            Children [
                @words("", 16.0, INK)
                Remark
                --
                Unlock(None)
                Node { flex_shrink: 0.0, column_gap: px(8) }
            ]
            --
            @words("White: yours. Green: you can buy it now. Yellow: researched, silver is missing. Grey: locked. The bar is the tank's experience.", 14.0, QUIET)
            --
            Node { width: percent(100), flex_wrap: FlexWrap::Wrap, justify_content: JustifyContent::Center, column_gap: px(6), row_gap: px(4) }
            Children [ {tabs} ]
            --
            Node { flex_grow: 1.0, flex_basis: px(0), min_height: px(0), width: px(wide), max_width: percent(100) }
            Children [
                @scrolls(bsn_list! {
                    Node { width: px(size.x), height: px(size.y), flex_shrink: 0.0 }
                    Children [ {contents} ]
                })
            ]
        ]
    });
}

fn row(tank: &Tank) -> f32 {
    TOP + f32::from(tank.shape.tier.max(1) - 1) * STEP.y
}

/// All that stands on the page of a nation, and how much room it takes.
fn drawing(files: &Files, tree: &Tree, nation: Option<&str>) -> (Vec2, Vec<Box<dyn Scene>>) {
    let mut shown = tree.layout(files.tanks.iter().map(|t| &**t));
    let lines: Vec<usize> = (0..tree.lines.len())
        .filter(|n| Some(tree.lines[*n].nation.as_str()) == nation)
        .collect();
    // From here on a line is known by its place among those of the nation.
    shown.placed = (shown.placed.iter())
        .filter_map(|&(i, n)| Some((i, lines.iter().position(|l| *l == n)?)))
        .collect();
    let here = |i: usize| shown.placed.iter().any(|p| p.0 == i);
    shown.links.retain(|&(a, b)| here(a) && here(b));
    let column = |n: usize| LEFT + n as f32 * STEP.x;
    let mut out: Vec<Box<dyn Scene>> = Vec::new();
    let tiers = files.tanks.iter().map(|t| t.shape.tier).max().unwrap_or(1);
    let size = Vec2::new(
        column(lines.len() + APART) + 14.0,
        TOP + f32::from(tiers) * STEP.y,
    );
    for tier in 1..=tiers {
        let at = Vec2::new(0.0, TOP + f32::from(tier - 1) * STEP.y);
        if tier % 2 == 1 {
            let wide = Vec2::new(size.x - 10.0, STEP.y);
            out.push(bar(at - Vec2::Y * 8.0, wide, PANEL));
        }
        out.push(label(roman(tier), at + Vec2::new(4.0, 24.0), LEFT, ACCENT));
    }
    let apart = Vec2::new(column(lines.len()) + 4.0, 3.0);
    out.push(label("Apart and special", apart, CARD.x * 2.0, INK));

    let tier = |i: usize| files.tanks[i].shape.tier.max(1);
    let spot = |i: usize| {
        let line = shown.placed.iter().find(|p| p.0 == i);
        (line.map_or(0, |p| p.1), tier(i))
    };
    let cards: Vec<_> = shown.placed.iter().map(|p| spot(p.0)).collect();
    let links: Vec<_> = (shown.links.iter())
        .map(|&(a, b)| (spot(a), spot(b)))
        .collect();
    let top = |tier: u8| TOP + f32::from(tier - 1) * STEP.y;
    for way in ways(&cards, &links) {
        let x = |n: usize| column(n) + CARD.x / 2.0 - 1.0;
        let (from, to) = (x(way.from.0), x(way.to.0));
        let (high, low) = (top(way.from.1) + CARD.y, top(way.to.1));
        let turn = top(way.below) + CARD.y + 4.0 + way.lane as f32 * LANE;
        let across = Vec2::new((from - to).abs() + 2.0, 2.0);
        out.push(bar(
            Vec2::new(from, high),
            Vec2::new(2.0, turn - high),
            LINE,
        ));
        out.push(bar(Vec2::new(from.min(to), turn), across, LINE));
        out.push(bar(Vec2::new(to, turn), Vec2::new(2.0, low - turn), LINE));
    }
    for &(i, n) in &shown.placed {
        let at = Vec2::new(column(n), row(&files.tanks[i]));
        out.push(card(i, &files.tanks[i], at, CARD));
    }
    for tier in 1..=tiers {
        let here = shown
            .apart
            .iter()
            .filter(|i| files.tanks[**i].shape.tier == tier);
        let here: Vec<usize> = here.copied().collect();
        // More than two share the room of two.
        let wide = APART as f32 * STEP.x / here.len().max(APART) as f32;
        for (k, i) in here.into_iter().enumerate() {
            let tank = &files.tanks[i];
            let at = Vec2::new(apart.x + k as f32 * wide, row(tank));
            out.push(card(i, tank, at, Vec2::new(wide - STEP.x + CARD.x, CARD.y)));
        }
    }
    (size, out)
}

fn bar(at: Vec2, size: Vec2, color: Color) -> Box<dyn Scene> {
    Box::new(bsn! {
        Node {
            position_type: PositionType::Absolute,
            left: px(at.x),
            top: px(at.y),
            width: px(size.x),
            height: px(size.y),
        }
        BackgroundColor(color)
        Pickable::IGNORE
    })
}

fn label(text: &str, at: Vec2, wide: f32, color: Color) -> Box<dyn Scene> {
    let text = text.to_string();
    Box::new(bsn! {
        Node {
            position_type: PositionType::Absolute,
            left: px(at.x),
            top: px(at.y),
            width: px(wide),
        }
        Pickable::IGNORE
        Children [
            @words(text, 14.0, color)
            template(|_| Ok(bevy::text::LineHeight::Px(14.0)))
        ]
    })
}

fn card(i: usize, tank: &Tank, at: Vec2, size: Vec2) -> Box<dyn Scene> {
    let id = tank.shape.id.clone();
    let name = tank.shape.name.clone();
    let file = format!("tanks/thumbs/{id}.webp");
    let wide = (size.x - 6.0).min(58.0);
    let picture = when(
        Files::folder().join(&file).is_file(),
        bsn_list! {
            Picture(i)
            Node { width: px(wide), height: px(wide * 0.62), flex_shrink: 0.0 }
            template(move |ctx| Ok(ImageNode::new(ctx.resource::<AssetServer>().load(file.clone()))))
            Pickable::IGNORE
        },
    );
    Box::new(bsn! {
        Card(i)
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(false)
        Weight::Usual
        template(move |_| Ok(Act::View(id.clone())))
        Node {
            position_type: PositionType::Absolute,
            left: px(at.x),
            top: px(at.y),
            width: px(size.x),
            height: px(size.y),
            padding: UiRect::all(px(3)),
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            border_radius: BorderRadius::all(px(3)),
            overflow: Overflow::clip(),
        }
        BackgroundColor(PANEL)
        Children [
            {picture}
            --
            @words(name, 12.0, INK)
            Name(i)
            template(|_| Ok(bevy::text::LineHeight::Px(12.5)))
            template(|_| Ok(TextLayout::justify(Justify::Center)))
            --
            Node {
                position_type: PositionType::Absolute,
                left: px(0),
                bottom: px(0),
                width: percent(0),
                height: px(3),
            }
            Done(i)
            BackgroundColor(ACCENT)
            Pickable::IGNORE
        ]
    })
}

/// Marks the chosen tank and pales those that cannot play in the next match.
fn mark(
    session: Res<Session>,
    garage: Res<Garage>,
    new: Query<(), Added<Card>>,
    mut cards: Query<(&Card, &mut Chosen)>,
    mut pictures: Query<(&Picture, &mut ImageNode)>,
    account: Res<Account>,
    mut names: Query<(&Name, &mut TextColor), Without<Remark>>,
    mut remark: Query<(&mut Text, &mut TextColor), With<Remark>>,
    mut done: Query<(&Done, &mut Node)>,
    mut unlock: Query<(Entity, &mut Unlock)>,
    mut commands: Commands,
) {
    if garage.page != At::Tree
        || !(session.is_changed() || garage.is_changed() || account.is_changed() || !new.is_empty())
    {
        return;
    }
    let Some(files) = &session.files else { return };
    let lobby = garage.bound(&session);
    let misfit = |t: &Tank| match lobby {
        Some(l) => garage.misfit(t, l),
        None => garage.lock(t).map(Lock::words),
    };
    for (Card(i), mut chosen) in &mut cards {
        chosen.0 = garage.viewed.as_ref() == Some(&files.tanks[*i].shape.id);
    }
    for (Picture(i), mut image) in &mut pictures {
        let fits = misfit(&files.tanks[*i]).is_none();
        image.color = Color::WHITE.with_alpha(if fits { 1.0 } else { 0.35 });
    }
    for (Name(i), mut color) in &mut names {
        let paint = match garage.lock(&files.tanks[*i]) {
            None => INK,
            Some(lock) => paint_of(lock),
        };
        color.set_if_neq(TextColor(paint));
    }
    for (Done(i), mut node) in &mut done {
        let share = account.progress(&files.tanks[*i].shape.id).share();
        node.width = percent(100.0 * share.min(1.0));
    }
    let viewed = garage.viewed.as_ref().and_then(|id| files.tank(id));
    let affords = viewed.filter(|t| account.affords(&t.shape.id));
    let open = garage.free(&session);
    for (place, mut shown) in &mut unlock {
        let lacks = viewed.filter(|t| !account.owns(&t.shape.id));
        let now = lacks.map(|t| (t.shape.id.clone(), affords.is_some()));
        if shown.0 != now {
            let mut buttons: Vec<Box<dyn Scene>> = Vec::new();
            if let Some((id, affords)) = &now {
                if open {
                    let act = Act::Try(id.clone());
                    buttons.push(Box::new(button("Test battle", act, false)));
                }
                if *affords {
                    let act = Act::Buy(id.clone());
                    buttons.push(Box::new(button("Buy it", act, false)));
                }
            }
            shown.0 = now;
            refill(&mut commands, place, buttons);
        }
    }
    for (mut text, mut color) in &mut remark {
        let (now, paint) = match viewed {
            None => (String::new(), INK),
            Some(t) if garage.lock(t).is_some() => {
                let color = if affords.is_some() { GOOD } else { BAD };
                let name = &t.shape.name;
                (
                    format!("{name}: {}", offer::terms(t, files, &account)),
                    color,
                )
            }
            Some(t) => match misfit(t) {
                Some(why) => (format!("{}: {why}", t.shape.name), BAD),
                None if picked(&session) == Some(t.shape.id.as_str()) => {
                    (format!("Your tank: {}", t.shape.name), ACCENT)
                }
                None => (t.shape.name.clone(), INK),
            },
        };
        if text.0 != now {
            text.0 = now;
        }
        color.set_if_neq(TextColor(paint));
    }
}
