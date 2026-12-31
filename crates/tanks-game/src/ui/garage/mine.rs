//! The player's own garage: every tank, free to look at, paint and equip,
//! before any game and between matches. It takes the place of the menu's or
//! the lobby's panels, in front of the same tank.

pub mod loadout;
pub mod paint;

use bevy::{
    input_focus::{
        FocusCause, InputFocus,
        tab_navigation::{NavAction, TabGroup, TabIndex, TabNavigation, TabNavigationError},
    },
    prelude::*,
    ui::UiGlobalTransform,
};
use tanks_core::{Tank, setup::SLOTS};

use super::{Garage, Pad, Ratings, detail, list, offer};
use crate::{
    Screen,
    account::Account,
    args::Args,
    session::Session,
    setups::Setups,
    ui::{
        Act, Typed,
        lobby::{self, Status, roman},
        menu,
        saved::Saved,
        theme::*,
    },
};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Page {
    #[default]
    Tank,
    Paint,
    Upgrades,
}

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), |mut g: ResMut<Garage>| {
        g.mine = None
    })
    .add_systems(
        Update,
        (back, show, refresh, focus, ring)
            .chain()
            .run_if(not(in_state(Screen::Battle))),
    )
    .add_systems(OnEnter(Screen::Battle), clear)
    .add_plugins(paint::plugin);
}

/// Whether it is open.
pub fn open(garage: Res<Garage>) -> bool {
    garage.mine.is_some()
}

/// The menu's or lobby's panels, which make room while this is open.
#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Beneath;

#[derive(Component, Clone, Copy, Debug, Default)]
struct Root;

/// The list of tanks. It is hidden, not taken away, while another page is open.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Tanks;

/// What stands in its place then.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Instead;

/// A part that is made anew when what it shows has changed.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Section {
    #[default]
    Head,
    Title,
    Foot,
    Left,
    Right,
}

#[derive(Component, Clone, Debug, Default)]
struct Shown(Option<String>);

/// Esc leads from a page to the tanks, and from those out.
fn back(keys: Res<ButtonInput<KeyCode>>, mut garage: ResMut<Garage>) {
    let Some(page) = garage.mine else { return };
    if keys.just_pressed(KeyCode::Escape) {
        garage.mine = (page != Page::Tank).then_some(Page::Tank);
    }
    if keys.just_pressed(KeyCode::PageDown) {
        garage.step = 1;
    } else if keys.just_pressed(KeyCode::PageUp) {
        garage.step = -1;
    }
}

fn clear(roots: Query<Entity, With<Root>>, mut commands: Commands) {
    for root in &roots {
        commands.entity(root).despawn();
    }
}

#[allow(clippy::too_many_arguments)]
fn show(
    args: Res<Args>,
    screen: Res<State<Screen>>,
    session: Res<Session>,
    saved: Res<Saved>,
    typed: Res<Typed>,
    mut garage: ResMut<Garage>,
    roots: Query<Entity, With<Root>>,
    beneath: Query<Entity, With<Beneath>>,
    mut commands: Commands,
) {
    let Some(files) = &session.files else {
        garage.bypass_change_detection().mine = None;
        return;
    };
    if garage.mine.is_none() {
        if !roots.is_empty() {
            clear(roots, commands.reborrow());
            match screen.get() {
                Screen::Menu => commands.run_system_cached(menu::open),
                _ => commands.run_system_cached(lobby::open),
            }
        }
        return;
    }
    if !roots.is_empty() {
        return;
    }
    for panels in &beneath {
        commands.entity(panels).despawn();
    }
    if garage.viewed.is_none() {
        let known = |id: &String| files.tank(id).is_some();
        let last = Some(&saved.tank).filter(|id| known(id));
        let asked = args.tank.as_ref().filter(|id| known(id));
        let any = files.tanks.first().map(|t| &t.shape.id);
        garage.viewed = asked.or(last).or(any).cloned();
    }
    let part = |section: Section, align_items: AlignItems| {
        bsn! {
            template(move |_| Ok(section))
            Shown(None)
            Node {
                flex_direction: FlexDirection::Column,
                align_items,
                row_gap: px(7),
                flex_shrink: 0.0,
            }
            Pickable::IGNORE
        }
    };
    let (head, left, right) = (
        part(Section::Head, AlignItems::Stretch),
        part(Section::Left, AlignItems::Stretch),
        part(Section::Right, AlignItems::Stretch),
    );
    let title = part(Section::Title, AlignItems::Center);
    let foot = part(Section::Foot, AlignItems::Center);
    let tanks = list::panel(files, typed.search.clone());
    commands.spawn_scene(bsn! {
        Root
        template(|_| Ok(TabGroup::new(0)))
        Node { width: percent(100), height: percent(100) }
        Pickable::IGNORE
        Children [
            Pad
            Node { position_type: PositionType::Absolute, width: percent(100), height: percent(100) }
            --
            Node {
                width: percent(100),
                height: percent(100),
                padding: UiRect::all(px(12)),
                flex_direction: FlexDirection::Column,
                row_gap: px(10),
            }
            Pickable::IGNORE
            Children [
                {head}
                --
                Node { flex_grow: 1.0, flex_basis: px(0), min_height: px(0), column_gap: px(12) }
                Pickable::IGNORE
                Children [
                    Tanks
                    Node { flex_shrink: 0.0 }
                    Visibility::Inherited
                    Pickable::IGNORE
                    Children [ {tanks} ]
                    --
                    Instead
                    Node {
                        width: px(350),
                        flex_shrink: 0.0,
                        padding: UiRect::all(px(12)),
                        flex_direction: FlexDirection::Column,
                        border_radius: BorderRadius::all(px(4)),
                        display: Display::None,
                    }
                    BackgroundColor(PANEL)
                    Children [ @scrolls(bsn_list! { {left} }) ]
                    --
                    Node {
                        flex_grow: 1.0,
                        flex_basis: px(0),
                        flex_direction: FlexDirection::Column,
                        align_items: AlignItems::Center,
                        justify_content: JustifyContent::SpaceBetween,
                    }
                    Pickable::IGNORE
                    Children [ {title} -- {foot} ]
                    --
                    Node {
                        width: px(350),
                        flex_shrink: 0.0,
                        padding: UiRect::all(px(12)),
                        flex_direction: FlexDirection::Column,
                        border_radius: BorderRadius::all(px(4)),
                    }
                    BackgroundColor(PANEL)
                    Children [ @scrolls(bsn_list! { {right} }) ]
                ]
            ]
        ]
    });
}

#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn refresh(
    session: Res<Session>,
    garage: Res<Garage>,
    setups: Res<Setups>,
    ratings: Res<Ratings>,
    account: Res<Account>,
    screen: Res<State<Screen>>,
    mut rated: Local<bool>,
    mut sections: Query<(Entity, &Section, &mut Shown)>,
    mut tanks: Query<(&mut Node, &mut Visibility), With<Tanks>>,
    mut instead: Query<&mut Node, (With<Instead>, Without<Tanks>)>,
    mut commands: Commands,
) {
    let fresh = sections.iter().any(|s| s.2.0.is_none())
        || *rated != ratings.ready()
        || screen.is_changed();
    if !(fresh || garage.is_changed() || setups.is_changed() || account.is_changed()) {
        return;
    }
    *rated = ratings.ready();
    let (Some(page), Some(files)) = (garage.mine, &session.files) else {
        return;
    };
    let Some(tank) = garage.viewed.as_ref().and_then(|id| files.tank(id)) else {
        return;
    };
    let listed = page == Page::Tank;
    let display = |on: bool| if on { Display::Flex } else { Display::None };
    for (mut node, mut visible) in &mut tanks {
        node.display = display(listed);
        // The Tab key passes over what is hidden.
        *visible = if listed {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        };
    }
    for mut node in &mut instead {
        node.display = display(!listed);
    }
    let id = tank.shape.id.as_str();
    let setup = setups.of(id);
    let favourite = setups.favourite(id);
    let lobby = *screen.get() == Screen::Lobby;
    for (entity, section, mut shown) in &mut sections {
        let key = match section {
            Section::Head => format!("{page:?}{lobby}"),
            Section::Title => format!(
                "{id}{:?}{}{}",
                setup.upgrades,
                setup.look.is_some(),
                offer::purse(&account)
            ),
            Section::Foot => format!("{favourite}{lobby}"),
            Section::Left => match page {
                Page::Tank | Page::Paint => format!("{page:?}"),
                Page::Upgrades => format!("{page:?}{id}{:?}", setup.upgrades),
            },
            Section::Right => match page {
                Page::Tank => format!(
                    "{page:?}{id}{}{}{}{:?}",
                    garage.exact,
                    *rated,
                    offer::purse(&account),
                    garage.locked.get(id)
                ),
                Page::Paint => paint::key(id, &setup, &garage),
                Page::Upgrades => format!("{page:?}{id}{:?}", setup.upgrades),
            },
        };
        if shown.0.as_ref() == Some(&key) {
            continue;
        }
        shown.0 = Some(key);
        let scenes: Vec<Box<dyn Scene>> = match (section, page) {
            (Section::Head, _) => vec![head(page, lobby)],
            (Section::Title, _) => {
                let purse = offer::purse(&account);
                title(tank, purse, setup.look.is_some(), setup.upgrades.len())
            }
            (Section::Foot, _) => foot(favourite, lobby),
            (Section::Left, Page::Tank) => Vec::new(),
            (Section::Left, Page::Paint) => paint::ready_made(),
            (Section::Left, Page::Upgrades) => loadout::choice(files, tank, &setup),
            (Section::Right, Page::Tank) => {
                detail::scenes(tank, &session, &garage, &ratings, &account)
            }
            (Section::Right, Page::Paint) => {
                let name = |id: &str| {
                    files
                        .tank(id)
                        .map_or_else(String::new, |t| t.shape.name.clone())
                };
                paint::controls(id, &setup, &garage, name)
            }
            (Section::Right, Page::Upgrades) => loadout::carried(files, tank, &setup),
        };
        refill(&mut commands, entity, scenes);
    }
}

fn head(page: Page, lobby: bool) -> Box<dyn Scene> {
    let to = if lobby {
        "Back to the lobby"
    } else {
        "Back to the menu"
    };
    Box::new(bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(8), padding: UiRect::axes(px(12), px(6)) }
        BackgroundColor(PANEL)
        Children [
            @words("My garage", 24.0, ACCENT)
            Node { margin: UiRect::right(px(12)) }
            --
            @button("Tank", Act::Mine(Some(Page::Tank)), page == Page::Tank)
            --
            @button("Paint", Act::Mine(Some(Page::Paint)), page == Page::Paint)
            --
            @button("Upgrades", Act::Mine(Some(Page::Upgrades)), page == Page::Upgrades)
            --
            Node { flex_grow: 1.0 }
            --
            @words("Saved on this computer", 14.0, QUIET)
            Node { margin: UiRect::right(px(8)) }
            --
            @button(to, Act::Mine(None), false)
        ]
    })
}

fn title(tank: &Tank, purse: String, painted: bool, upgrades: usize) -> Vec<Box<dyn Scene>> {
    let kind = format!(
        "Tier {} · {}{}",
        roman(tank.shape.tier),
        list::class(tank.stats.class),
        if tank.special { " · Special" } else { "" }
    );
    let paint = if painted {
        "Your paint"
    } else {
        "Its own paint"
    };
    let made = format!("{paint} · {upgrades} of {SLOTS} upgrades");
    vec![
        Box::new(words(purse, 16.0, GOOD)),
        Box::new(words(tank.shape.name.clone(), 32.0, INK)),
        Box::new(words(kind, 17.0, ACCENT)),
        Box::new(words(made, 15.0, QUIET)),
    ]
}

fn foot(favourite: bool, lobby: bool) -> Vec<Box<dyn Scene>> {
    let star = if favourite {
        "Favourite"
    } else {
        "Add to favourites"
    };
    let status = when(
        lobby,
        bsn_list! {
            @words("", 16.0, INK)
            Status
            template(|_| Ok(TextLayout::justify(Justify::Center)))
            template(|_| Ok(shadow()))
        },
    );
    vec![Box::new(bsn! {
        Node { flex_direction: FlexDirection::Column, align_items: AlignItems::Center, row_gap: px(8) }
        Pickable::IGNORE
        Children [
            {status}
            --
            @row(bsn_list! {
                @button("Previous tank", Act::Step(-1), false)
                --
                @button(star, Act::Favourite, favourite)
                --
                @button("Next tank", Act::Step(1), false)
            })
            --
            @words("Drag to turn it, wheel to come closer. Page Up and Page Down change the tank.", 14.0, QUIET)
        ]
    })]
}

/// Moves on with the Tab key, and finds the button again that had the focus
/// when its part of the page was made anew.
#[allow(clippy::too_many_arguments)]
fn focus(
    garage: Res<Garage>,
    keys: Res<ButtonInput<KeyCode>>,
    mouse: Res<ButtonInput<MouseButton>>,
    nav: TabNavigation,
    acts: Query<(Entity, &Act)>,
    all: Query<(), With<TabIndex>>,
    mut last: Local<Option<Act>>,
    mut visible: ResMut<bevy::input_focus::InputFocusVisible>,
    mut focus: ResMut<InputFocus>,
) {
    if garage.mine.is_none() {
        *last = None;
        return;
    }
    if mouse.get_just_pressed().len() > 0 {
        visible.0 = false;
    }
    // The window itself may have the focus, too: then there is no last button.
    if focus.get().is_some_and(|f| !all.contains(f))
        && let Some(lost) = &*last
    {
        match acts.iter().find(|(_, act)| *act == lost) {
            Some((entity, _)) => focus.set(entity, FocusCause::Navigated),
            None => focus.clear(),
        }
    }
    if keys.just_pressed(KeyCode::Tab) {
        let back = keys.any_pressed([KeyCode::ShiftLeft, KeyCode::ShiftRight]);
        let way = if back {
            NavAction::Previous
        } else {
            NavAction::Next
        };
        // From outside, such as from the window itself, the way leads in here.
        let next = match nav.navigate(&focus, way) {
            Err(TabNavigationError::NoTabGroupForCurrentFocus { new_focus, .. }) => Some(new_focus),
            next => next.ok(),
        };
        if let Some(next) = next {
            focus.set(next, FocusCause::Navigated);
            visible.0 = true;
        }
    }
    *last = focus
        .get()
        .and_then(|f| acts.get(f).ok())
        .map(|a| a.1.clone());
}

/// A frame round what the keyboard is on, scrolled into sight.
#[allow(clippy::too_many_arguments)]
fn ring(
    garage: Res<Garage>,
    focus: Res<InputFocus>,
    visible: Res<bevy::input_focus::InputFocusVisible>,
    mut last: Local<Option<Entity>>,
    parents: Query<&ChildOf>,
    places: Query<(&ComputedNode, &UiGlobalTransform)>,
    mut rolls: Query<&mut ScrollPosition, With<Rolls>>,
    mut commands: Commands,
) {
    let now = focus.get().filter(|_| visible.0 && garage.mine.is_some());
    let now = now.filter(|f| parents.contains(*f));
    if *last == now {
        return;
    }
    if let Some(old) = *last
        && let Ok(mut old) = commands.get_entity(old)
    {
        old.try_remove::<Outline>();
    }
    *last = now;
    let Some(now) = now else { return };
    commands
        .entity(now)
        .try_insert(Outline::new(px(2), px(1), ACCENT));
    let Some(area) = parents.iter_ancestors(now).find(|a| rolls.contains(*a)) else {
        return;
    };
    let (Ok(own), Ok(room), Ok(mut roll)) =
        (places.get(now), places.get(area), rolls.get_mut(area))
    else {
        return;
    };
    let edge = |p: (&ComputedNode, &UiGlobalTransform), side: f32| {
        (p.1.translation.y + side * p.0.size().y / 2.0) * p.0.inverse_scale_factor
    };
    let above = edge(room, -1.0) + 4.0 - edge(own, -1.0);
    let below = edge(own, 1.0) + 4.0 - edge(room, 1.0);
    if above > 0.0 {
        roll.y = (roll.y - above).max(0.0);
    } else if below > 0.0 {
        roll.y += below;
    }
}
