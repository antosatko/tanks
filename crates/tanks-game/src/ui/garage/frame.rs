//! The frame of the garage: what the account has and the way to every page on top,
//! the page under it, and along the bottom the tanks. It stays while one connects.

use bevy::{
    input_focus::{
        FocusCause, InputFocus,
        tab_navigation::{NavAction, TabGroup, TabIndex, TabNavigation, TabNavigationError},
    },
    prelude::*,
    ui::UiGlobalTransform,
};
use tanks_core::{
    Tank,
    economy::{MILESTONES, Opens},
};

use super::{
    Garage, Lock, Made, Pad, Page, Ratings, accounts, battles, detail, list, loadout, medals,
    offer, paint, play, views,
};
use crate::{
    Screen,
    account::Account,
    history::History,
    session::Session,
    setups::Setups,
    ui::{Act, Typed, help::Help, settings::SettingsMenu, theme::*},
};

/// Height of the bar on top with the gap under it.
pub const HEAD: f32 = 58.0;
/// The same of the tanks along the bottom.
const FOOT: f32 = 184.0;
/// The panels beside the tank, and the gap between parts.
const SIDE: f32 = 340.0;
const NARROW: f32 = 184.0;
const GAP: f32 = 10.0;

pub fn plugin(app: &mut App) {
    app.add_systems(
        Update,
        (
            back,
            show,
            refresh.in_set(Made),
            strike,
            notice,
            focus,
            ring,
        )
            .chain()
            .run_if(not(in_state(Screen::Battle))),
    )
    .add_systems(OnEnter(Screen::Battle), clear);
}

#[derive(Component, Clone, Copy, Debug, Default)]
struct Root;

/// The tanks along the bottom. They are hidden, not taken away, on other pages.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Tanks;

/// The panel on the left, and what it holds.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Left;

/// The panels beside the tank; they give way to a sheet.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Middle;

/// Covers all under the top bar, for pages without a tank.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Sheet;

#[derive(Component, Clone, Copy, Debug, Default)]
struct Notice;

/// A part that is made anew when what it shows has changed.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Section {
    #[default]
    Head,
    Left,
    Title,
    Right,
    Go,
    Sheet,
}

#[derive(Component, Clone, Debug, Default)]
struct Shown(Option<String>);

/// Whether a page shows no tank.
fn flat(garage: &Garage) -> bool {
    match garage.page {
        Page::Tank | Page::Upgrades | Page::Paint => false,
        Page::Battles => !garage.review.shots,
        Page::Tree | Page::Medals | Page::Play | Page::Account => true,
    }
}

/// Esc leads from a page to the tanks.
fn back(
    keys: Res<ButtonInput<KeyCode>>,
    help: Res<Help>,
    settings: Res<SettingsMenu>,
    mut garage: ResMut<Garage>,
) {
    if keys.just_pressed(KeyCode::Escape) && !help.0 && !settings.open {
        garage.page = Page::Tank;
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

fn show(
    session: Res<Session>,
    typed: Res<Typed>,
    roots: Query<Entity, With<Root>>,
    mut commands: Commands,
) {
    if !roots.is_empty() {
        return;
    }
    let part = |section: Section| {
        bsn! {
            template(move |_| Ok(section))
            Shown(None)
            Node {
                flex_direction: FlexDirection::Column,
                row_gap: px(7),
                flex_shrink: 0.0,
            }
            Pickable::IGNORE
        }
    };
    let (head, left, title) = (
        part(Section::Head),
        part(Section::Left),
        part(Section::Title),
    );
    let (right, go, sheet) = (
        part(Section::Right),
        part(Section::Go),
        part(Section::Sheet),
    );
    let tanks: Vec<Box<dyn Scene>> = match &session.files {
        Some(files) => vec![list::panel(files, typed.search.clone())],
        None => Vec::new(),
    };
    let views = views::bar();
    commands.spawn_scene(bsn! {
        Root
        template(|_| Ok(TabGroup::new(0)))
        // Absolute, so that the long row of tanks does not stretch it.
        Node { position_type: PositionType::Absolute, width: percent(100), height: percent(100) }
        Pickable::IGNORE
        Children [
            // Behind the panels: here the pointer turns the tank.
            Pad
            Node { position_type: PositionType::Absolute, width: percent(100), height: percent(100) }
            --
            Node {
                width: percent(100),
                min_width: px(0),
                height: percent(100),
                padding: UiRect::all(px(GAP)),
                flex_direction: FlexDirection::Column,
                row_gap: px(GAP),
            }
            Pickable::IGNORE
            Children [
                {head}
                --
                Middle
                Node { flex_grow: 1.0, flex_basis: px(0), min_height: px(0), column_gap: px(GAP) }
                Pickable::IGNORE
                Children [
                    Left
                    Node {
                        width: px(NARROW),
                        flex_shrink: 0.0,
                        padding: UiRect::all(px(10)),
                        flex_direction: FlexDirection::Column,
                        border_radius: BorderRadius::all(px(4)),
                    }
                    BackgroundColor(PANEL)
                    Children [ @scrolls(bsn_list! { {left} }) ]
                    --
                    Node {
                        flex_grow: 1.0,
                        flex_basis: px(0),
                        flex_direction: FlexDirection::Column,
                        align_items: AlignItems::Center,
                        justify_content: JustifyContent::FlexEnd,
                    }
                    Pickable::IGNORE
                    Children [ {one(views)} ]
                    --
                    Node {
                        width: px(SIDE),
                        flex_shrink: 0.0,
                        padding: UiRect::all(px(12)),
                        flex_direction: FlexDirection::Column,
                        row_gap: px(8),
                        border_radius: BorderRadius::all(px(4)),
                    }
                    BackgroundColor(PANEL)
                    Children [ {title} -- @scrolls(bsn_list! { {right} }) -- {go} ]
                ]
                --
                Tanks
                Node { width: percent(100), flex_shrink: 0.0 }
                Visibility::Inherited
                Pickable::IGNORE
                Children [ {tanks} ]
            ]
            --
            Sheet
            Node {
                position_type: PositionType::Absolute,
                top: px(HEAD),
                bottom: px(0),
                left: px(0),
                right: px(0),
                padding: UiRect::axes(px(GAP), px(6)),
                flex_direction: FlexDirection::Column,
                display: Display::None,
            }
            BackgroundColor(BACK)
            Children [ @scrolls(bsn_list! { {sheet} }) ]
            --
            Node {
                position_type: PositionType::Absolute,
                top: px(HEAD + 4.0),
                width: percent(100),
                justify_content: JustifyContent::Center,
            }
            GlobalZIndex(7)
            Pickable::IGNORE
            Children [
                @words("", 17.0, BAD)
                Notice
                Node { max_width: px(560), padding: UiRect::axes(px(12), px(5)), display: Display::None }
                BackgroundColor(SHADE)
            ]
        ]
    });
}

/// Why the last connection ended, or that a battle is being made ready.
fn notice(
    session: Res<Session>,
    garage: Res<Garage>,
    mut texts: Query<(&mut Text, &mut TextColor, &mut Node), With<Notice>>,
) {
    for (mut text, mut color, mut node) in &mut texts {
        let (now, paint) = match &session.notice {
            _ if garage.quick.is_some() => ("The battle is being made ready...", INK),
            Some(why) => (why.as_str(), BAD),
            None => ("", BAD),
        };
        if text.0 != now {
            text.0 = now.to_string();
        }
        color.set_if_neq(TextColor(paint));
        let display = if now.is_empty() {
            Display::None
        } else {
            Display::Flex
        };
        if node.display != display {
            node.display = display;
        }
    }
}

/// Puts the tank that the chosen shot struck on show, and takes it away again.
fn strike(
    garage: Res<Garage>,
    account: Res<Account>,
    history: Res<History>,
    mut stage: ResMut<views::Stage>,
    mut last: Local<Option<views::Struck>>,
) {
    let review = &garage.review;
    let struck = (history.of(&account.name).get(review.battle))
        .filter(|_| garage.page == Page::Battles && review.shots)
        .and_then(|p| battles::struck(p, review.shot?));
    if *last != struck {
        last.clone_from(&struck);
        stage.struck = struck;
    }
}

#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn refresh(
    session: Res<Session>,
    garage: Res<Garage>,
    setups: Res<Setups>,
    ratings: Res<Ratings>,
    account: Res<Account>,
    history: Res<History>,
    typed: Res<Typed>,
    mut stage: ResMut<views::Stage>,
    mut rated: Local<bool>,
    mut sections: Query<(Entity, &Section, &mut Shown)>,
    mut tanks: Query<(&mut Node, &mut Visibility), With<Tanks>>,
    mut sheets: Query<&mut Node, (With<Sheet>, Without<Tanks>, Without<Left>)>,
    mut lefts: Query<&mut Node, (With<Left>, Without<Tanks>, Without<Sheet>)>,
    mut middles: Query<&mut Visibility, (With<Middle>, Without<Tanks>)>,
    mut commands: Commands,
) {
    let fresh = sections.iter().any(|s| s.2.0.is_none()) || *rated != ratings.ready();
    if !(fresh
        || garage.is_changed()
        || session.is_changed()
        || setups.is_changed()
        || account.is_changed()
        || history.is_changed())
    {
        return;
    }
    *rated = ratings.ready();
    let Some(files) = &session.files else { return };
    let Some(tank) = garage.viewed.as_ref().and_then(|id| files.tank(id)) else {
        return;
    };
    let (page, flat) = (garage.page, flat(&garage));
    let listed = page == Page::Tank;
    let display = |on: bool| if on { Display::Flex } else { Display::None };
    // The Tab key passes over what is hidden.
    let seen = |on: bool| {
        if on {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        }
    };
    for (mut node, mut visible) in &mut tanks {
        node.display = display(listed);
        *visible = seen(listed);
    }
    for mut node in &mut sheets {
        node.display = display(flat && page != Page::Tree);
    }
    for mut visible in &mut middles {
        *visible = seen(!flat);
    }
    let wide = match page {
        Page::Tank => NARROW,
        Page::Battles => 430.0,
        _ => SIDE,
    };
    for mut node in &mut lefts {
        node.width = px(wide);
    }
    // The tank stands in the middle of what the panels leave.
    let (left, right) = (wide + GAP * 2.0, SIDE + GAP * 2.0);
    stage.free = (1280.0 - left - right) / 1280.0;
    let low = if listed { FOOT } else { 0.0 } + 90.0;
    stage.tall = (720.0 - HEAD - low) / 720.0;
    stage.middle = Vec2::new((left - right) / 1280.0, (low - HEAD) / 720.0);
    let past = history.of(&account.name).get(garage.review.battle);

    let id = tank.shape.id.as_str();
    let setup = setups.of(id);
    let progress = account.progress(id);
    let slots = account.slots(id);
    let lobby = garage.bound(&session);
    let money = format!("{}/{}/{}", account.silver(), account.tokens(), account.name);
    let battles = history.of(&account.name);
    for (entity, section, mut shown) in &mut sections {
        let key = match section {
            Section::Head => format!("{page:?}{money}{}", lobby.map_or(0, |l| l.players.len())),
            Section::Left => match page {
                Page::Tank => format!(
                    "{slots}{:?}{}{}",
                    setup,
                    setups.favourite(id),
                    battles.len()
                ),
                Page::Paint => format!("{page:?}{}", account.paints(id)),
                Page::Upgrades => format!("{page:?}{id}{slots}{:?}", setup.upgrades),
                Page::Battles => format!("{:?}{}", garage.review, battles.len()),
                _ => String::new(),
            },
            Section::Title => match page {
                Page::Battles => format!("{page:?}"),
                _ => format!(
                    "{id}{money}{progress:?}{:?}{}",
                    garage.lock(tank),
                    garage.free(&session)
                ),
            },
            Section::Right => match page {
                Page::Tank => format!(
                    "{id}{}{}{:?}{:?}{}{}",
                    garage.exact,
                    *rated,
                    lobby.map(|l| (l.tier, l.rules.clone())),
                    garage.lock(tank),
                    session.admin,
                    account.deed(id).map_or(0, |d| d.battles)
                ),
                Page::Paint => format!("{}{}", paint::key(id, &setup, &garage), account.paints(id)),
                Page::Upgrades => format!("{page:?}{id}{slots}{:?}", setup.upgrades),
                Page::Battles => format!("{:?}{}", garage.review, battles.len()),
                _ => String::new(),
            },
            Section::Go => format!(
                "{page:?}{:?}{:?}{}{:?}{:?}",
                garage.lock(tank),
                lobby.map(|l| play::standing(&session, l)),
                garage.quick.is_some(),
                garage.solo,
                session.admin,
            ),
            Section::Sheet => match page {
                Page::Medals => format!("{page:?}{money}{}", battles.len()),
                Page::Account => format!("{page:?}{money}{:?}", account.others()),
                Page::Battles => format!("{:?}{}", garage.review, battles.len()),
                Page::Play => play::key(&session, &garage),
                _ => String::new(),
            },
        };
        let key = format!("{key}{}", account.name);
        if shown.0.as_ref() == Some(&key) {
            continue;
        }
        shown.0 = Some(key);
        let scenes: Vec<Box<dyn Scene>> = match (section, page) {
            (Section::Head, _) => vec![head(page, &account, lobby.map(|l| l.players.len()))],
            (Section::Left, Page::Tank) => {
                let paints = account.paints(id);
                side(
                    slots,
                    setup.upgrades.len(),
                    paints,
                    setups.favourite(id),
                    battles.len(),
                )
            }
            (Section::Left, Page::Paint) if account.paints(id) => paint::ready_made(),
            (Section::Left, Page::Paint) => {
                let text = "A tank can be painted once it has half of its whole experience.";
                vec![Box::new(words(text, 15.0, QUIET))]
            }
            (Section::Left, Page::Upgrades) => loadout::choice(files, tank, &setup, slots),
            (Section::Left, Page::Battles) => past
                .map(|p| battles::list(p, files, garage.review, battles.len()))
                .unwrap_or_default(),
            (Section::Title, Page::Battles) => Vec::new(),
            (Section::Title, _) => {
                let mut all = title(tank);
                all.extend(offer::standing(progress));
                if account.owns(id) {
                    let next = account.next(id).filter_map(|n| files.tank(n));
                    let next: Vec<&str> = next.map(|n| n.shape.name.as_str()).collect();
                    if !next.is_empty() {
                        let text = format!("Leads to {}", next.join(" and "));
                        all.push(Box::new(words(text, 14.0, QUIET)));
                    }
                } else {
                    all.extend(offer::scenes(tank, files, &account, garage.free(&session)));
                }
                all
            }
            (Section::Right, Page::Tank) => {
                detail::scenes(tank, &session, &garage, &ratings, &account)
            }
            (Section::Right, Page::Paint) if account.paints(id) => {
                let name = |id: &str| {
                    files
                        .tank(id)
                        .map_or_else(String::new, |t| t.shape.name.clone())
                };
                paint::controls(id, &setup, &garage, name)
            }
            (Section::Right, Page::Paint) => vec![Box::new(words(
                "Paint is still closed for this tank. Fight with it to open it.",
                15.0,
                ACCENT,
            ))],
            (Section::Right, Page::Upgrades) => {
                let opens = MILESTONES.iter().filter(|m| m.1 == Opens::Slot);
                let opens: Vec<u32> = opens.map(|m| progress.at(m.0)).collect();
                loadout::carried(files, tank, &setup, slots, &opens)
            }
            (Section::Right, Page::Battles) => past
                .map(|p| battles::detail(p, files, garage.review))
                .unwrap_or_default(),
            (Section::Go, Page::Tank) => play::go(&session, &garage, garage.lock(tank)),
            (Section::Sheet, Page::Medals) => medals::scenes(&account),
            (Section::Sheet, Page::Account) => accounts::scenes(&account),
            (Section::Sheet, Page::Battles) => match past {
                Some(p) => battles::summary(p, files, garage.review, battles.len()),
                None => battles::none(),
            },
            (Section::Sheet, Page::Play) => play::scenes(&session, &garage, &typed),
            _ => Vec::new(),
        };
        refill(&mut commands, entity, scenes);
    }
}

fn head(page: Page, account: &Account, players: Option<usize>) -> Box<dyn Scene> {
    let play = match players {
        Some(n) => format!("Match ({n})"),
        None => "Play".into(),
    };
    let tab = |name, text: &str, to: Page| {
        let chosen = page == to || to == Page::Tank && matches!(page, Page::Upgrades | Page::Paint);
        Box::new(icon_button(name, text, Act::Page(to), chosen)) as Box<dyn Scene>
    };
    let tabs: Vec<Box<dyn Scene>> = vec![
        tab("garage", "Garage", Page::Tank),
        tab("tree", "Tech tree", Page::Tree),
        tab("medal", "Medals", Page::Medals),
        tab("battles", "Battles", Page::Battles),
        tab("players", &play, Page::Play),
    ];
    let purse = offer::purse(account);
    let name = account.name.clone();
    Box::new(bsn! {
        Node {
            height: px(HEAD - GAP * 2.0 + 6.0),
            align_items: AlignItems::Center,
            column_gap: px(6),
            padding: UiRect::axes(px(12), px(4)),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(PANEL)
        Children [
            @words("TANKS", 26.0, ACCENT)
            Node { margin: UiRect::right(px(10)) }
            --
            {tabs}
            --
            Node { flex_grow: 1.0 }
            --
            {one(purse)}
            --
            Node { width: px(6) }
            --
            @button(name, Act::Page(Page::Account), page == Page::Account)
            --
            @button("Help", Act::Help(true), false)
            --
            @button("Settings", Act::Settings(true), false)
            --
            @button("Quit", Act::Quit, false)
        ]
    })
}

/// What can be done with the tank on show.
fn side(
    slots: usize,
    upgrades: usize,
    paints: bool,
    favourite: bool,
    battles: usize,
) -> Vec<Box<dyn Scene>> {
    let entry = |name, text: String, act: Act, chosen: bool| -> Box<dyn Scene> {
        Box::new(icon_button(name, text, act, chosen))
    };
    let carried = format!("Upgrades {}/{slots}", upgrades.min(slots));
    let mut all = vec![
        entry(
            if slots > 0 { "upgrade" } else { "lock" },
            carried,
            Act::Page(Page::Upgrades),
            false,
        ),
        entry(
            if paints { "paint" } else { "lock" },
            "Paint".into(),
            Act::Page(Page::Paint),
            false,
        ),
        entry("heart", "Favourite".into(), Act::Favourite, favourite),
    ];
    if battles > 0 {
        all.push(entry("shot", "Last battle".into(), Act::Past(0), false));
    }
    all.push(Box::new(words(
        "Drag to turn the tank, wheel to come closer. Page Up and Page Down change it.",
        13.0,
        QUIET,
    )));
    all
}

fn title(tank: &Tank) -> Vec<Box<dyn Scene>> {
    let kind = format!(
        "Tier {} · {}{}",
        roman(tank.shape.tier),
        list::class(tank.stats.class),
        if tank.special { " · Special" } else { "" }
    );
    vec![
        Box::new(bsn! {
            Node { align_items: AlignItems::Center, column_gap: px(5) }
            Children [
                Node { flex_grow: 1.0, flex_basis: px(0) }
                Children [ @words(tank.shape.name.clone(), 24.0, INK) ]
                --
                @small("<", Act::Step(-1), false)
                --
                @small(">", Act::Step(1), false)
            ]
        }),
        Box::new(words(kind, 15.0, ACCENT)),
    ]
}

/// The colour that goes with why a tank cannot be played.
pub fn paint_of(lock: Lock) -> Color {
    match lock {
        Lock::Sale => GOOD,
        Lock::Silver(_) => ACCENT,
        Lock::Research | Lock::Tokens(_) => QUIET,
    }
}

/// Moves on with the Tab key, and finds the button again that had the focus
/// when its part of the page was made anew.
#[allow(clippy::too_many_arguments)]
fn focus(
    keys: Res<ButtonInput<KeyCode>>,
    mouse: Res<ButtonInput<MouseButton>>,
    nav: TabNavigation,
    acts: Query<(Entity, &Act)>,
    all: Query<(), With<TabIndex>>,
    mut last: Local<Option<Act>>,
    mut visible: ResMut<bevy::input_focus::InputFocusVisible>,
    mut focus: ResMut<InputFocus>,
) {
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
    focus: Res<InputFocus>,
    visible: Res<bevy::input_focus::InputFocusVisible>,
    mut last: Local<Option<Entity>>,
    parents: Query<&ChildOf>,
    places: Query<(&ComputedNode, &UiGlobalTransform)>,
    mut rolls: Query<&mut ScrollPosition, With<Rolls>>,
    mut commands: Commands,
) {
    let now = focus.get().filter(|_| visible.0);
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
