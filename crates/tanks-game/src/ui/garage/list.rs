//! The list of all tanks as cards with pictures, with its filters.

use bevy::{
    input_focus::tab_navigation::TabIndex, picking::hover::Hovered, prelude::*, ui_widgets::Button,
};
use tanks_core::{Assets as Files, Class, Tank};

use super::{Garage, Sort, UNLOCKS, picked, ratings::damage};
use crate::{
    Screen,
    session::Session,
    setups::Setups,
    ui::{Act, Field, Typed, lobby::roman, saved::Saved, theme::*, tips},
};

pub fn plugin(app: &mut App) {
    app.add_systems(
        Update,
        (arrange, controls, step).run_if(not(in_state(Screen::Battle))),
    );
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

/// The whole left side.
pub fn panel(files: &Files, search: String) -> impl SceneList + use<> {
    let cards: Vec<Box<dyn Scene>> = files
        .tanks
        .iter()
        .enumerate()
        .map(|(i, t)| card(i, t))
        .collect();
    bsn_list! {
        Node {
            width: px(394),
            flex_shrink: 0.0,
            padding: UiRect::all(px(10)),
            flex_direction: FlexDirection::Column,
            row_gap: px(7),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(PANEL)
        Children [
            Controls
            Node { flex_direction: FlexDirection::Column, row_gap: px(6) }
            Pickable::IGNORE
            --
            @row(bsn_list! {
                @words("Search", 15.0, QUIET)
                --
                @input(Field::Search, search, 170.0)
                --
                @words("", 14.0, QUIET)
                Count
            })
            --
            @scrolls(bsn_list! {
                Cards
                Node { flex_wrap: FlexWrap::Wrap, column_gap: px(5), row_gap: px(5) }
                Pickable::IGNORE
                Children [ {cards} ]
            })
        ]
    }
}

fn card(i: usize, tank: &Tank) -> Box<dyn Scene> {
    let id = tank.shape.id.clone();
    let file = format!("tanks/thumbs/{id}.webp");
    let there = Files::folder().join(&file).is_file();
    let kind = format!("{}  {}", roman(tank.shape.tier), class(tank.stats.class));
    let name = tank.shape.name.clone();
    let picture: Box<dyn SceneList> = if there {
        Box::new(bsn_list! {
            Picture(i)
            Node { width: px(108), height: px(67) }
            template(move |ctx| Ok(ImageNode::new(ctx.resource::<AssetServer>().load(file.clone()))))
            Pickable::IGNORE
        })
    } else {
        // No picture yet: `tools/sprocket/thumbs.py` makes them.
        Box::new(bsn_list! {
            Node {
                width: px(108),
                height: px(67),
                align_items: AlignItems::Center,
                justify_content: JustifyContent::Center,
            }
            Pickable::IGNORE
            Children [ @words(roman(tank.shape.tier), 34.0, {QUIET.with_alpha(0.4)}) ]
        })
    };
    Box::new(bsn! {
        Card(i)
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(false)
        Weight::Usual
        template(move |_| Ok(Act::View(id.clone())))
        Node {
            width: px(116),
            height: px(136),
            padding: UiRect::all(px(4)),
            flex_direction: FlexDirection::Column,
            border_radius: BorderRadius::all(px(3)),
            overflow: Overflow::clip(),
        }
        BackgroundColor(PANEL)
        Children [
            {picture}
            --
            @words(kind, 13.0, QUIET)
            --
            Node { height: px(30), overflow: Overflow::clip() }
            Pickable::IGNORE
            Children [
                @words(name, 13.0, INK)
                template(|_| Ok(bevy::text::LineHeight::Px(15.0)))
            ]
            --
            @words("", 13.0, ACCENT)
            Remark(i)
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
    mut last: Local<String>,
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
    let changed = session.is_changed() || garage.is_changed();
    if !(new.is_added() || changed || typed.is_changed() || setups.is_changed()) {
        return;
    }
    let pick = picked(&session);
    let key = format!(
        "{:?}{:?}{:?}{pick:?}{}{:?}{}{:?}{:?}",
        garage.filter,
        garage.sort,
        garage.viewed,
        typed.search,
        lobby.map(|l| (l.rules.tiers(l.tier), l.rules.special)),
        garage.solo,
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
        .map(|t| lobby.map_or_else(|| garage.lock(t), |l| garage.misfit(t, l)))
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
        let own = pick == Some(files.tanks[*i].shape.id.as_str());
        let (now, paint) = match misfits[*i] {
            Some(UNLOCKS) => (UNLOCKS, GOOD),
            Some(why) => (why, BAD),
            None if own => ("Your tank", ACCENT),
            None if setups.favourite(&files.tanks[*i].shape.id) => ("Favourite", QUIET),
            None => ("", INK),
        };
        if text.0 != now {
            text.0 = now.into();
        }
        color.set_if_neq(TextColor(paint));
    }
    for mut text in &mut count {
        text.0 = format!("{shown} of {} tanks", files.tanks.len());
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
    let matching = !garage.solo && garage.bound(&session).is_some();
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
                Node { width: px(33), padding: UiRect::axes(px(0), px(3)) }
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
        Sort::Tier => "Sorted by tier",
        Sort::Name => "Sorted by name",
        Sort::Health => "Most health first",
        Sort::Damage => "Most damage first",
        Sort::Speed => "Fastest first",
    };
    let fitting = when(
        matching,
        bsn_list! {
            @small("Fits the match", Act::OnlyFitting, f.fitting)
        },
    );
    let filtered = *f != default();
    let all = when(
        filtered,
        bsn_list! { @small("Show all", Act::ShowAll, false) },
    );
    refill(
        &mut commands,
        place,
        bsn_list! {
            Node { justify_content: JustifyContent::SpaceBetween }
            Pickable::IGNORE
            Children [ {tiers} ]
            --
            Node { column_gap: px(5) }
            Pickable::IGNORE
            Children [ {classes} ]
            --
            Node { column_gap: px(5), row_gap: px(5), flex_wrap: FlexWrap::Wrap }
            Pickable::IGNORE
            Children [
                @small(sort, Act::Sort, false)
                --
                @small("Special", Act::OnlySpecial, f.special)
                tips::Tip(tips::SPECIAL)
                --
                @small("Yours", Act::OnlyOwned, f.owned)
                --
                @small("Favourites", Act::OnlyFavourites, f.favourites)
                --
                {fitting}
                --
                {all}
            ]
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
