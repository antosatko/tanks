//! The list of all tanks as cards with pictures, with its filters.

use bevy::{
    input_focus::tab_navigation::TabIndex,
    picking::{events::PointerScroll, hover::Hovered},
    prelude::*,
    ui_widgets::{
        Button, ControlOrientation, ScrollArea, ScrollIntoView, Scrollbar, ScrollbarThumb,
    },
};
use tanks_core::{Assets as Files, Class, Tank};

use super::{Filter, Garage, Page, Sort, frame::paint_of, picked, ratings::damage};
use crate::{
    Screen,
    account::Account,
    session::Session,
    setups::Setups,
    ui::{Act, Field, Typed, saved::Saved, theme::*, tips},
};

pub fn plugin(app: &mut App) {
    app.add_systems(
        Update,
        (arrange, bar, controls, step, follow).run_if(not(in_state(Screen::Battle))),
    )
    .add_observer(roll);
}

const CLASSES: [Class; 5] = [
    Class::Light,
    Class::Medium,
    Class::Heavy,
    Class::Td,
    Class::Spg,
];

pub fn class(class: Class) -> &'static str {
    match class {
        Class::Light => "Light",
        Class::Medium => "Medium",
        Class::Heavy => "Heavy",
        Class::Td => "Destroyer",
        Class::Spg => "Artillery",
    }
}

pub fn about(class: Class) -> &'static str {
    match class {
        Class::Light => tips::LIGHT,
        Class::Medium => tips::MEDIUM,
        Class::Heavy => tips::HEAVY,
        Class::Td => tips::TD,
        Class::Spg => tips::SPG,
    }
}

/// The tank a card stands for, by its place among all.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Card(usize);

#[derive(Component, Clone, Copy, Debug, Default)]
struct Picture(usize);

/// Says whether the tank is picked, or why it cannot be.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Remark(usize);

#[derive(Component, Clone, Copy, Debug, Default)]
struct Cards;

/// The filters, made anew when one is set.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Controls;

#[derive(Component, Clone, Copy, Debug, Default)]
struct Count;

/// How far a tank's experience has come, along the lower edge of its card.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Done(usize);

/// All tanks in a row, with their filters on top.
pub fn panel(files: &Files, search: String) -> Box<dyn Scene> {
    let cards: Vec<Box<dyn Scene>> = files
        .tanks
        .iter()
        .enumerate()
        .map(|(i, t)| card(i, t))
        .collect();
    Box::new(bsn! {
        Node {
            width: percent(100),
            min_width: px(0),
            padding: UiRect::axes(px(10), px(8)),
            flex_direction: FlexDirection::Column,
            row_gap: px(7),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(PANEL)
        Children [
            Node { align_items: AlignItems::Center, column_gap: px(8) }
            Pickable::IGNORE
            Children [
                Controls
                Node { align_items: AlignItems::Center, column_gap: px(4) }
                Pickable::IGNORE
                --
                Node { flex_grow: 1.0 }
                --
                @words("", 14.0, QUIET)
                Count
                --
                @words("Search", 14.0, QUIET)
                --
                @input(Field::Search, search, 110.0)
            ]
            --
            Node {
                width: percent(100),
                min_width: px(0),
                flex_direction: FlexDirection::Column,
                row_gap: px(4),
            }
            Pickable::IGNORE
            Children [
                Cards
                ScrollArea
                Node { height: px(112), column_gap: px(5), overflow: Overflow::scroll_x() }
                Children [ {cards} ]
            ]
        ]
    })
}

/// Gives the row its bar.
fn bar(rows: Query<(Entity, &ChildOf), Added<Cards>>, mut commands: Commands) {
    for (target, parent) in &rows {
        let bar = commands
            .spawn((
                Node {
                    width: percent(100),
                    height: px(7),
                    ..default()
                },
                Scrollbar::new(target, ControlOrientation::Horizontal, 40.0),
                children![(
                    Hovered::default(),
                    BackgroundColor(QUIET.with_alpha(0.4)),
                    ScrollbarThumb {
                        border_radius: BorderRadius::all(px(3)),
                        border: UiRect::ZERO,
                    },
                )],
            ))
            .id();
        commands.entity(parent.parent()).add_child(bar);
    }
}

/// The wheel moves the row along, although it turns up and down.
fn roll(
    mut scroll: On<PointerScroll>,
    mut rows: Query<(&ComputedNode, &mut ScrollPosition), With<Cards>>,
) {
    let Ok((node, mut at)) = rows.get_mut(scroll.entity) else {
        return;
    };
    if scroll.y == 0.0 {
        return;
    }
    scroll.propagate(false);
    let room = (node.content_size().x - node.size().x) * node.inverse_scale_factor;
    // A notch is about a card; a touch pad tells pixels.
    let by = match scroll.unit {
        bevy::input::mouse::MouseScrollUnit::Line => scroll.y * 110.0,
        bevy::input::mouse::MouseScrollUnit::Pixel => scroll.y,
    };
    at.x = (at.x - by).clamp(0.0, room.max(0.0));
}

/// Keeps the tank on show in sight when another is chosen.
fn follow(
    garage: Res<Garage>,
    session: Res<Session>,
    mut last: Local<(Option<String>, u8)>,
    new: Query<(), Added<Cards>>,
    cards: Query<(Entity, &Card, &Node)>,
    mut commands: Commands,
) {
    if last.0 != garage.viewed || !new.is_empty() {
        // The row is laid out anew first.
        *last = (garage.viewed.clone(), 3);
    }
    if last.1 == 0 || garage.page != Page::Tank {
        return;
    }
    last.1 -= 1;
    let Some(files) = session.files.as_ref().filter(|_| last.1 == 0) else {
        return;
    };
    for (entity, card, node) in &cards {
        let id = &files.tanks[card.0].shape.id;
        if garage.viewed.as_ref() == Some(id) && node.display != Display::None {
            commands.trigger(ScrollIntoView { entity });
        }
    }
}

fn card(i: usize, tank: &Tank) -> Box<dyn Scene> {
    let id = tank.shape.id.clone();
    let file = format!("tanks/thumbs/{id}.webp");
    let there = Files::folder().join(&file).is_file();
    let kind = format!("{}  {}", roman(tank.shape.tier), class(tank.stats.class));
    let name = tank.shape.name.clone();
    let size = Vec2::new(94.0, 58.0);
    let picture: Box<dyn SceneList> = if there {
        Box::new(bsn_list! {
            Picture(i)
            Node { width: px(size.x), height: px(size.y), flex_shrink: 0.0 }
            template(move |ctx| Ok(ImageNode::new(ctx.resource::<AssetServer>().load(file.clone()))))
            Pickable::IGNORE
        })
    } else {
        // No picture yet: `tools/sprocket/thumbs.py` makes them.
        Box::new(bsn_list! {
            Node {
                width: px(size.x),
                height: px(size.y),
                flex_shrink: 0.0,
                align_items: AlignItems::Center,
                justify_content: JustifyContent::Center,
            }
            Pickable::IGNORE
            Children [ @words(roman(tank.shape.tier), 34.0, QUIET.with_alpha(0.4)) ]
        })
    };
    let line = |text: String, color: Color| {
        bsn! {
            @words(text, 12.5, color)
            template(|_| Ok(bevy::text::LineHeight::Px(14.5)))
            template(|_| Ok(TextLayout::no_wrap()))
        }
    };
    let (name, kind) = (line(name, INK), line(kind, QUIET));
    let remark = line(String::new(), ACCENT);
    Box::new(bsn! {
        Card(i)
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(false)
        Weight::Usual
        template(move |_| Ok(Act::View(id.clone())))
        Node {
            width: px(104),
            height: px(112),
            padding: UiRect::all(px(4)),
            flex_direction: FlexDirection::Column,
            border_radius: BorderRadius::all(px(3)),
            overflow: Overflow::clip(),
            flex_shrink: 0.0,
        }
        BackgroundColor(PANEL)
        Children [
            {picture}
            --
            {name}
            --
            {kind}
            --
            {remark}
            Remark(i)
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

fn wanted(tank: &Tank, garage: &Garage, setups: &Setups, search: &str, fits: bool) -> bool {
    let f = &garage.filter;
    let name = plain(&tank.shape.name);
    (f.tiers.is_empty() || f.tiers.contains(&tank.shape.tier))
        && (f.classes.is_empty() || f.classes.contains(&tank.stats.class))
        && (tank.special || !f.special)
        && (garage.lock(tank).is_none() || !f.owned)
        && (setups.favourite(&tank.shape.id) || !f.favourites)
        && (fits || !f.fitting)
        && plain(search)
            .split_whitespace()
            .all(|word| name.contains(word))
}

/// Lower case and without accents, as people type.
fn plain(text: &str) -> String {
    let bare = |c| match c {
        'á' | 'ä' | 'â' | 'à' => 'a',
        'č' | 'ç' | 'ć' => 'c',
        'ď' => 'd',
        'é' | 'ě' | 'è' | 'ë' => 'e',
        'í' | 'ı' | 'î' => 'i',
        'ň' | 'ñ' => 'n',
        'ó' | 'ö' | 'ô' => 'o',
        'ř' => 'r',
        'š' | 'ş' => 's',
        'ť' => 't',
        'ú' | 'ů' | 'ü' => 'u',
        'ý' => 'y',
        'ž' => 'z',
        'ğ' => 'g',
        c => c,
    };
    text.to_lowercase().chars().map(bare).collect()
}

/// Shows, marks and orders the cards; they are made only once.
#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn arrange(
    session: Res<Session>,
    garage: Res<Garage>,
    typed: Res<Typed>,
    setups: Res<Setups>,
    account: Res<Account>,
    mut last: Local<String>,
    mut done: Query<(&Done, &mut Node), Without<Card>>,
    holder: Query<(Entity, Ref<Cards>)>,
    mut cards: Query<(Entity, &Card, &mut Node, &mut Chosen)>,
    mut pictures: Query<(&Picture, &mut ImageNode)>,
    mut remarks: Query<(&Remark, &mut Text, &mut TextColor), Without<Count>>,
    mut count: Query<&mut Text, With<Count>>,
    mut commands: Commands,
) {
    let Ok((holder, new)) = holder.single() else {
        return;
    };
    let Some(files) = &session.files else {
        return;
    };
    let lobby = garage.bound(&session);
    if account.is_changed() || new.is_added() {
        for (Done(i), mut node) in &mut done {
            let share = account.progress(&files.tanks[*i].shape.id).share();
            node.width = percent(100.0 * share.min(1.0));
        }
    }
    let changed = session.is_changed() || garage.is_changed();
    if !(new.is_added() || changed || typed.is_changed() || setups.is_changed()) {
        return;
    }
    let pick = picked(&session);
    let key = format!(
        "{:?}{:?}{:?}{pick:?}{}{:?}{:?}{:?}",
        garage.filter,
        garage.sort,
        garage.viewed,
        typed.search,
        lobby.map(|l| (l.rules.tiers(l.tier), l.rules.special)),
        garage.locked,
        files
            .tanks
            .iter()
            .map(|t| setups.favourite(&t.shape.id))
            .collect::<Vec<_>>(),
    );
    if *last == key && !new.is_added() {
        return;
    }
    *last = key;
    let misfits: Vec<_> = files
        .tanks
        .iter()
        .map(|t| match lobby {
            Some(l) => garage.misfit(t, l),
            None => garage.lock(t).map(|l| l.words()),
        })
        .collect();
    let mut shown = 0;
    for (_, Card(i), mut node, mut chosen) in &mut cards {
        let tank = &files.tanks[*i];
        let show = wanted(tank, &garage, &setups, &typed.search, misfits[*i].is_none());
        shown += usize::from(show);
        let display = if show { Display::Flex } else { Display::None };
        if node.display != display {
            node.display = display;
        }
        chosen.0 = garage.viewed.as_ref() == Some(&tank.shape.id);
    }
    for (Picture(i), mut image) in &mut pictures {
        image.color = Color::WHITE.with_alpha(if misfits[*i].is_some() { 0.35 } else { 1.0 });
    }
    for (Remark(i), mut text, mut color) in &mut remarks {
        let tank = &files.tanks[*i];
        let own = pick == Some(tank.shape.id.as_str());
        let fare = account.fare(&tank.shape.id);
        let (now, paint) = match &misfits[*i] {
            Some(why) => (why.clone(), garage.lock(tank).map_or(BAD, paint_of)),
            None if own => ("Your tank".into(), ACCENT),
            None if fare == Some(1) => ("1 token".into(), GOOD),
            None if let Some(n) = fare => (format!("{n} tokens"), GOOD),
            None if setups.favourite(&tank.shape.id) => ("Favourite".into(), QUIET),
            None => (String::new(), INK),
        };
        if text.0 != now {
            text.0 = now;
        }
        color.set_if_neq(TextColor(paint));
    }
    for mut text in &mut count {
        text.0 = format!("{shown} of {}", files.tanks.len());
    }
    let mut order: Vec<(Entity, usize)> = cards.iter().map(|c| (c.0, c.1.0)).collect();
    order.sort_by(|a, b| {
        let (s, t) = (&files.tanks[a.1], &files.tanks[b.1]);
        let most = |x: f32, y: f32| y.total_cmp(&x);
        match garage.sort {
            Sort::Tier => a.1.cmp(&b.1),
            Sort::Name => plain(&s.shape.name).cmp(&plain(&t.shape.name)),
            Sort::Health => most(s.stats.hp, t.stats.hp),
            Sort::Damage => most(damage(s).0, damage(t).0),
            Sort::Speed => most(s.stats.speed, t.stats.speed),
        }
        .then(a.1.cmp(&b.1))
    });
    let order: Vec<Entity> = order.into_iter().map(|c| c.0).collect();
    commands.entity(holder).replace_children(&order);
}

fn controls(
    session: Res<Session>,
    garage: Res<Garage>,
    mut last: Local<String>,
    place: Query<(Entity, Ref<Controls>)>,
    mut commands: Commands,
) {
    let (Ok((place, new)), Some(files)) = (place.single(), &session.files) else {
        return;
    };
    let matching = garage.bound(&session).is_some();
    let key = || format!("{:?}{:?}{}", garage.filter, garage.sort, !matching);
    if !new.is_added() && (!garage.is_changed() || *last == key()) {
        return;
    }
    *last = key();
    let f = &garage.filter;
    let tiers = (1..=10u8).filter(|t| files.tanks.iter().any(|tank| tank.shape.tier == *t));
    let tiers: Vec<Box<dyn Scene>> = tiers
        .map(|t| -> Box<dyn Scene> {
            Box::new(bsn! {
                @small(roman(t), Act::ByTier(t), f.tiers.contains(&t))
                Node { width: px(28), padding: UiRect::axes(px(0), px(3)) }
            })
        })
        .collect();
    let classes: Vec<Box<dyn Scene>> = CLASSES
        .into_iter()
        .map(|c| -> Box<dyn Scene> {
            let tip = about(c);
            Box::new(bsn! {
                @small(class(c), Act::ByClass(c), f.classes.contains(&c))
                tips::Tip(tip)
            })
        })
        .collect();
    let sort = match garage.sort {
        Sort::Tier => "By tier",
        Sort::Name => "By name",
        Sort::Health => "By health",
        Sort::Damage => "By damage",
        Sort::Speed => "By speed",
    };
    let fitting = when(
        matching,
        bsn_list! {
            @small("Fits", Act::OnlyFitting, f.fitting)
        },
    );
    let filtered = *f != Filter::all();
    let all = when(filtered, bsn_list! { @small("All", Act::ShowAll, false) });
    refill(
        &mut commands,
        place,
        bsn_list! {
            @small("Yours", Act::OnlyOwned, f.owned)
            --
            Node { width: px(4) }
            --
            {tiers}
            --
            Node { width: px(4) }
            --
            {classes}
            --
            Node { width: px(4) }
            --
            @small("Special", Act::OnlySpecial, f.special)
            tips::Tip(tips::SPECIAL)
            --
            @small("Favourites", Act::OnlyFavourites, f.favourites)
            --
            {fitting}
            --
            @small(sort, Act::Sort, false)
            --
            {all}
        },
    );
}

/// Goes on to the tank before or after the one on show, among those listed.
fn step(
    mut session: ResMut<Session>,
    mut garage: ResMut<Garage>,
    mut saved: ResMut<Saved>,
    holder: Query<&Children, With<Cards>>,
    cards: Query<(&Card, &Node)>,
) {
    if garage.step == 0 {
        return;
    }
    let by = std::mem::take(&mut garage.step);
    let (Ok(all), Some(files)) = (holder.single(), &session.files) else {
        return;
    };
    let listed: Vec<String> = all
        .iter()
        .filter_map(|e| cards.get(e).ok())
        .filter(|(_, node)| node.display != Display::None)
        .map(|(card, _)| files.tanks[card.0].shape.id.clone())
        .collect();
    if listed.is_empty() {
        return;
    }
    let now = listed
        .iter()
        .position(|id| Some(id) == garage.viewed.as_ref());
    let next = now.map_or(0, |i| {
        (i as i32 + by).rem_euclid(listed.len() as i32) as usize
    });
    garage.choose(&listed[next], session.bypass_change_detection(), &mut saved);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_are_found_without_their_accents() {
        assert_eq!(plain("Škoda Š-III"), "skoda s-iii");
        assert_eq!(plain("Akıncı"), "akinci");
    }
}
