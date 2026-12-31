//! Between matches: all tanks on the left, the chosen one in the middle, and
//! on the right its details, the players or the rules.

use std::net::UdpSocket;

use bevy::prelude::*;
use tanks_core::{BotSkill, Tank};
use tanks_net::LobbyState;

use super::{
    Act, Field, Typed,
    garage::{
        Garage, Pad, Ratings, Tab, detail, list,
        mine::{self, Beneath, Page},
        offer, picked, tiers,
    },
    rules::Rule,
    theme::*,
    tips,
};
use crate::{Screen, account::Account, session::Session};

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Lobby), open.run_if(not(mine::open)))
        .add_systems(Update, (refresh, status).run_if(in_state(Screen::Lobby)));
}

/// A part of the screen that is made anew when what it shows has changed.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Section {
    #[default]
    Head,
    Title,
    Action,
    Tabs,
    Side,
}

/// What a section was last made from.
#[derive(Component, Clone, Debug, Default)]
struct Shown(Option<String>);

/// When the match starts. It changes every second, so it stands alone.
#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Status;

/// The line to write in, which must outlast new messages.
#[derive(Component, Clone, Copy, Debug, Default)]
struct ChatLine;

pub fn open(session: Res<Session>, typed: Res<Typed>, mut commands: Commands) {
    let Some(files) = &session.files else { return };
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
    let wide = AlignItems::Stretch;
    let (head, tabs, side) = (
        part(Section::Head, wide),
        part(Section::Tabs, wide),
        part(Section::Side, wide),
    );
    let title = part(Section::Title, AlignItems::Center);
    let action = part(Section::Action, AlignItems::Center);
    let tanks = list::panel(files, typed.search.clone());
    commands.spawn_scene(bsn! {
        Beneath
        Node { width: percent(100), height: percent(100) }
        Pickable::IGNORE
        DespawnOnExit::<Screen>(Screen::Lobby)
        Children [
            // Behind the panels: here the pointer turns the tank.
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
                    {tanks}
                    --
                    Node {
                        flex_grow: 1.0,
                        flex_basis: px(0),
                        flex_direction: FlexDirection::Column,
                        align_items: AlignItems::Center,
                        justify_content: JustifyContent::SpaceBetween,
                    }
                    Pickable::IGNORE
                    Children [
                        {title}
                        --
                        Node {
                            flex_direction: FlexDirection::Column,
                            align_items: AlignItems::Center,
                            row_gap: px(8),
                        }
                        Pickable::IGNORE
                        Children [
                            @words("", 16.0, INK)
                            Status
                            template(|_| Ok(TextLayout::justify(Justify::Center)))
                            template(|_| Ok(shadow()))
                            --
                            {action}
                        ]
                    ]
                    --
                    Node {
                        width: px(330),
                        flex_shrink: 0.0,
                        padding: UiRect::all(px(12)),
                        flex_direction: FlexDirection::Column,
                        row_gap: px(10),
                        border_radius: BorderRadius::all(px(4)),
                    }
                    BackgroundColor(PANEL)
                    Children [
                        {tabs}
                        --
                        @scrolls(bsn_list! { {side} })
                        --
                        ChatLine
                        Node { column_gap: px(8), display: Display::None }
                        Children [
                            @input(Field::Chat, String::new(), 235.0)
                            --
                            @button("Say", Act::Say, false)
                        ]
                    ]
                ]
            ]
        ]
    });
}

#[allow(clippy::type_complexity)]
fn refresh(
    session: Res<Session>,
    garage: Res<Garage>,
    ratings: Res<Ratings>,
    account: Res<Account>,
    mut rated: Local<bool>,
    mut sections: Query<(Entity, &Section, &mut Shown)>,
    mut chat: Query<&mut Node, With<ChatLine>>,
    mut commands: Commands,
) {
    let fresh = sections.iter().any(|s| s.2.0.is_none()) || *rated != ratings.ready();
    if !(fresh || session.is_changed() || garage.is_changed() || account.is_changed()) {
        return;
    }
    *rated = ratings.ready();
    let (Some(lobby), Some(files)) = (&session.lobby, &session.files) else {
        return;
    };
    let ready = lobby
        .players
        .iter()
        .any(|p| p.name == session.name && p.ready);
    let (admin, solo, tab) = (session.admin, garage.solo, garage.tab);
    let viewed = garage.viewed.as_ref().and_then(|id| files.tank(id));
    for mut node in &mut chat {
        let display = if tab == Tab::Players {
            Display::Flex
        } else {
            Display::None
        };
        if node.display != display {
            node.display = display;
        }
    }
    for (entity, section, mut shown) in &mut sections {
        let fits = lobby.rules.tiers(lobby.tier);
        let key = match section {
            Section::Head => format!("{}{fits:?}{solo}", lobby.map),
            Section::Title => {
                let odd = lobby.rules.special;
                let (purse, lock) = (offer::purse(&account), viewed.map(|t| garage.lock(t)));
                let own = picked(&session);
                format!("{:?}{own:?}{fits:?}{odd}{purse}{lock:?}", garage.viewed)
            }
            Section::Action => {
                format!(
                    "{ready}{admin}{:?}{:?}{}",
                    lobby.rules.maps,
                    lobby.rules.bot_skill,
                    lobby.starts_in.is_some()
                )
            }
            Section::Tabs => format!("{tab:?}{}", lobby.players.len()),
            Section::Side => match tab {
                Tab::Tank => format!(
                    "{:?}{fits:?}{}{admin}{}{}{}{:?}",
                    garage.viewed,
                    garage.exact,
                    *rated,
                    lobby.rules.special,
                    offer::purse(&account),
                    viewed.map(|t| garage.lock(t))
                ),
                Tab::Players => format!("{:?}{:?}", lobby.players, session.chat),
                Tab::Rules => format!("{:?}{admin}{}", lobby.rules, garage.more_rules),
            },
        };
        if shown.0.as_ref() == Some(&key) {
            continue;
        }
        shown.0 = Some(key);
        let scenes: Vec<Box<dyn Scene>> = match section {
            Section::Head => vec![Box::new(head(&session, lobby, solo))],
            Section::Title => {
                let mut all: Vec<Box<dyn Scene>> =
                    vec![Box::new(words(offer::purse(&account), 16.0, GOOD))];
                all.extend(title(&session, &garage, lobby, viewed.map(|t| &**t)));
                all
            }
            Section::Action => action(lobby, &files.maps, admin, solo, ready),
            Section::Tabs => vec![Box::new(tabs(lobby, tab, solo))],
            Section::Side => match (tab, viewed) {
                (Tab::Tank, Some(tank)) => {
                    detail::scenes(tank, &session, &garage, &ratings, &account)
                }
                (Tab::Tank, None) => vec![Box::new(words("Choose a tank on the left.", 16.0, INK))],
                (Tab::Players, _) => players(&session, lobby),
                (Tab::Rules, _) => rules(lobby, &files.maps, admin, solo, garage.more_rules),
            },
        };
        refill(&mut commands, entity, scenes);
    }
}

fn status(session: Res<Session>, garage: Res<Garage>, mut texts: Query<&mut Text, With<Status>>) {
    let (Ok(mut text), Some(lobby)) = (texts.single_mut(), &session.lobby) else {
        return;
    };
    let ready = lobby.players.iter().filter(|p| p.ready).count();
    let all = lobby.players.len();
    let now = match lobby.starts_in {
        None => "A match is being played. You can choose a tank for the next one.".to_string(),
        Some(_) if garage.solo => String::new(),
        Some(_) if lobby.rules.lobby_time == 0 => {
            format!("The host starts the battle. {ready} of {all} are ready.")
        }
        Some(s) => format!("Starts in {s} s, or at once when all are ready ({ready} of {all})"),
    };
    if text.0 != now {
        text.0 = now;
    }
}

fn head(session: &Session, lobby: &LobbyState, solo: bool) -> impl Scene + use<> {
    let name = if solo {
        "Against bots".to_string()
    } else {
        session.server.clone()
    };
    let next = format!("Next match: {}, {}", capital(&lobby.map), tiers(lobby));
    let address = when(
        session.hosting() && !solo,
        bsn_list! {
            @words(format!("Others join at {}", address()), 17.0, GOOD)
        },
    );
    bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(18), padding: UiRect::axes(px(12), px(6)) }
        BackgroundColor(PANEL)
        Children [
            @words(name, 24.0, ACCENT)
            --
            @words(next, 17.0, INK)
            --
            {address}
            --
            Node { flex_grow: 1.0 }
            --
            @button("My garage", Act::Mine(Some(Page::Tank)), false)
            --
            @button("Tech tree", Act::Tree(true), false)
            --
            @button("How to play", Act::Help(true), false)
            --
            @button("Leave", Act::Leave, false)
        ]
    }
}

/// This computer's address in its own network. Nothing is sent: the system
/// only tells which way a packet would go.
fn address() -> String {
    let find = || {
        let socket = UdpSocket::bind("0.0.0.0:0").ok()?;
        socket.connect("10.254.254.254:9").ok()?;
        Some(socket.local_addr().ok()?.ip().to_string())
    };
    find().unwrap_or_else(|| "no network found".into())
}

fn title(
    session: &Session,
    garage: &Garage,
    lobby: &LobbyState,
    viewed: Option<&Tank>,
) -> Vec<Box<dyn Scene>> {
    let Some(tank) = viewed else {
        return Vec::new();
    };
    let kind = format!(
        "Tier {} · {}{}",
        roman(tank.shape.tier),
        list::class(tank.stats.class),
        if tank.special { " · Special" } else { "" }
    );
    let files = session.files.as_ref();
    let own = picked(session).and_then(|id| files?.tank(id));
    let own = own.filter(|t| garage.misfit(t, lobby).is_none());
    let why = match garage.misfit(tank, lobby) {
        Some(_) if garage.lock(tank).is_some() => Some("Not yours yet".to_string()),
        Some(why) => Some(format!("{why} for this match")),
        None => None,
    };
    let (line, color) = match (why, own) {
        (Some(why), Some(own)) => (format!("{why}. You will play {}.", own.shape.name), BAD),
        (Some(why), None) => (
            format!("{why}. Without a choice, you get a tank at random."),
            BAD,
        ),
        _ => ("Drag to turn it, wheel to come closer".to_string(), QUIET),
    };
    vec![
        Box::new(words(tank.shape.name.clone(), 32.0, INK)),
        Box::new(words(kind, 17.0, ACCENT)),
        Box::new(words(line, 15.0, color)),
    ]
}

/// The way into the battle, and for one alone the two choices that matter.
fn action(
    lobby: &LobbyState,
    maps: &[String],
    admin: bool,
    solo: bool,
    ready: bool,
) -> Vec<Box<dyn Scene>> {
    let line = |contents: Vec<Box<dyn Scene>>| -> Box<dyn Scene> {
        Box::new(bsn! {
            Node {
                max_width: px(480),
                flex_wrap: FlexWrap::Wrap,
                column_gap: px(5),
                row_gap: px(5),
                align_items: AlignItems::Center,
                justify_content: JustifyContent::Center,
                padding: UiRect::axes(px(10), px(6)),
                border_radius: BorderRadius::all(px(4)),
            }
            BackgroundColor(PANEL)
            Children [ {contents} ]
        })
    };
    if solo {
        let mut bots: Vec<Box<dyn Scene>> = vec![Box::new(words("Bots", 15.0, QUIET))];
        for (text, skill) in [
            ("Easy", BotSkill::Easy),
            ("Normal", BotSkill::Normal),
            ("Hard", BotSkill::Hard),
        ] {
            bots.push(Box::new(small(
                text,
                Act::Skill(skill),
                lobby.rules.bot_skill == skill,
            )));
        }
        let mut places: Vec<Box<dyn Scene>> = vec![Box::new(words("Map", 15.0, QUIET))];
        let any = lobby.rules.maps.is_empty();
        places.push(Box::new(small("In turn", Act::OnlyMap(None), any)));
        for map in maps {
            let only = lobby.rules.maps.len() == 1 && lobby.rules.maps[0] == *map;
            places.push(Box::new(small(
                capital(map),
                Act::OnlyMap(Some(map.clone())),
                only,
            )));
        }
        return vec![
            line(places),
            line(bots),
            Box::new(main_button("Start the battle", Act::StartNow)),
        ];
    }
    let mut row: Vec<Box<dyn Scene>> = Vec::new();
    if ready {
        row.push(Box::new(button(
            "Not ready after all",
            Act::Ready(false),
            true,
        )));
    } else if lobby.starts_in.is_some() {
        row.push(Box::new(main_button("I am ready", Act::Ready(true))));
    }
    if admin && lobby.starts_in.is_some() {
        row.push(Box::new(button("Start now", Act::StartNow, false)));
    }
    vec![line(row)]
}

fn tabs(lobby: &LobbyState, now: Tab, solo: bool) -> impl Scene + use<> {
    let count = format!("Players ({})", lobby.players.len());
    let players = when(
        !solo,
        bsn_list! {
            @button(count, Act::Show(Tab::Players), now == Tab::Players)
        },
    );
    bsn! {
        Node { column_gap: px(6) }
        Children [
            @button("Tank", Act::Show(Tab::Tank), now == Tab::Tank)
            --
            {players}
            --
            @button("Match rules", Act::Show(Tab::Rules), now == Tab::Rules)
        ]
    }
}

fn players(session: &Session, lobby: &LobbyState) -> Vec<Box<dyn Scene>> {
    let mut all: Vec<Box<dyn Scene>> = Vec::new();
    for p in &lobby.players {
        let own = p.name == session.name;
        let tank = p
            .tank
            .as_ref()
            .and_then(|id| session.files.as_ref()?.tank(id));
        let tank = tank.map_or("no tank yet".to_string(), |t| t.shape.name.clone());
        let name = if p.admin {
            format!("{} (sets the rules)", p.name)
        } else {
            p.name.clone()
        };
        let paint_name = if own { ACCENT } else { INK };
        let (state, paint) = if p.ready {
            ("ready", GOOD)
        } else {
            ("choosing", QUIET)
        };
        all.push(Box::new(bsn! {
            Node { justify_content: JustifyContent::SpaceBetween, align_items: AlignItems::Center, column_gap: px(8) }
            Children [
                Node { flex_direction: FlexDirection::Column }
                Children [
                    @words(name, 16.0, paint_name)
                    --
                    @words(tank, 14.0, QUIET)
                ]
                --
                @words(state, 15.0, paint)
            ]
        }));
    }
    if lobby.rules.bots {
        let bots = (lobby.rules.team_size as usize * 2).saturating_sub(lobby.players.len());
        all.push(Box::new(words(format!("and {bots} bots"), 15.0, QUIET)));
    }
    all.push(Box::new(words("Chat", 15.0, ACCENT)));
    let from = session.chat.len().saturating_sub(10);
    for (name, text) in &session.chat[from..] {
        let (line, color) = match name.is_empty() {
            true => (text.clone(), QUIET),
            false => (format!("{name}: {text}"), INK),
        };
        all.push(Box::new(words(line, 15.0, color)));
    }
    all
}

fn rules(
    lobby: &LobbyState,
    maps: &[String],
    admin: bool,
    solo: bool,
    more: bool,
) -> Vec<Box<dyn Scene>> {
    let mut all: Vec<Box<dyn Scene>> = Vec::new();
    let about = match (admin, solo) {
        (_, true) => "You need to change nothing here. The match tier follows the tank you pick.",
        (true, _) => {
            "You set the rules. The usual ones are fine to start with; point at a name to read what it does."
        }
        _ => "The host or an admin sets these.",
    };
    all.push(Box::new(words(about, 14.0, QUIET)));
    let row = |rule: Rule| -> Box<dyn Scene> {
        let value = rule.value(&lobby.rules);
        let steps = when(
            admin,
            bsn_list! {
                @small("-", Act::Change(rule, -1), false)
                --
                @small("+", Act::Change(rule, 1), false)
            },
        );
        Box::new(bsn! {
            Node { align_items: AlignItems::Center, column_gap: px(6), min_height: px(24) }
            Children [
                Node { flex_grow: 1.0 }
                Children [ @tips::term(rule.label(), 15.0, INK, rule.about()) ]
                --
                Node { width: px(72) }
                Children [ @words(value, 15.0, ACCENT) ]
                --
                {steps}
            ]
        })
    };
    all.extend(Rule::FEW.into_iter().map(row));
    let mut names: Vec<Box<dyn Scene>> = Vec::new();
    for map in maps {
        let on = lobby.rules.maps.is_empty() || lobby.rules.maps.contains(map);
        let name = capital(map);
        if admin {
            names.push(Box::new(small(name, Act::ToggleMap(map.clone()), on)));
        } else if on {
            names.push(Box::new(words(name, 15.0, ACCENT)));
        }
    }
    all.push(Box::new(words("Maps, played in turn", 15.0, INK)));
    all.push(Box::new(bsn! {
        Node { column_gap: px(6), row_gap: px(6), flex_wrap: FlexWrap::Wrap }
        Children [ {names} ]
    }));
    let text = if more { "Fewer rules" } else { "More rules" };
    all.push(Box::new(bsn! {
        @small(text, Act::MoreRules, more)
        Node { align_self: AlignSelf::FlexStart }
    }));
    if more {
        all.extend(Rule::MORE.into_iter().map(row));
    }
    if !admin {
        all.push(Box::new(words("Admin password", 14.0, QUIET)));
        all.push(Box::new(row_of_unlock()));
    }
    all
}

fn row_of_unlock() -> impl Scene {
    row(bsn_list! {
        @input(Field::Admin, String::new(), 190.0)
        --
        @button("Unlock", Act::BecomeAdmin, false)
    })
}

pub fn roman(tier: u8) -> &'static str {
    const NAMES: [&str; 10] = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"];
    NAMES[(tier.clamp(1, 10) - 1) as usize]
}

pub fn capital(id: &str) -> String {
    let mut letters = id.chars();
    letters
        .next()
        .map(|c| c.to_uppercase().chain(letters).collect())
        .unwrap_or_default()
}
