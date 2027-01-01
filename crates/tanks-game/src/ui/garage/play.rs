//! The way into a battle: alone against bots, as a host or as a guest, and the
//! match one has joined, with its players, its chat and its rules.

use std::net::UdpSocket;

use bevy::prelude::*;
use tanks_core::{BotSkill, Rules};
use tanks_net::LobbyState;

use super::{Garage, Lock, Page, tiers};
use crate::{
    Screen,
    session::Session,
    ui::{Act, Field, Typed, rules::Rule, theme::*, tips},
};

type Scenes = Vec<Box<dyn Scene>>;

pub fn plugin(app: &mut App) {
    app.add_systems(
        Update,
        (refresh, status).run_if(not(in_state(Screen::Battle))),
    );
}

/// When the match starts. It changes every second, so it stands alone.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Status;

/// A part of the page that is made anew by itself, so that one can go on typing
/// beside it.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Part {
    #[default]
    Players,
    Rules,
}

#[derive(Component, Clone, Debug, Default)]
struct Shown(Option<String>);

/// Whether the player is ready, whether a match can start, and whether by itself.
pub fn standing(session: &Session, lobby: &LobbyState) -> (bool, bool, bool) {
    let own = lobby.players.iter().find(|p| p.name == session.name);
    (
        own.is_some_and(|p| p.ready),
        lobby.starts_in.is_some(),
        lobby.rules.lobby_time > 0,
    )
}

/// Under the details of a tank: the button that leads into the battle.
pub fn go(session: &Session, garage: &Garage, lock: Option<Lock>) -> Scenes {
    let wide = |button: Box<dyn Scene>| -> Box<dyn Scene> {
        let inside = vec![button];
        Box::new(bsn! {
            Node { flex_direction: FlexDirection::Column, align_items: AlignItems::Stretch }
            Children [ {inside} ]
        })
    };
    let Some(lobby) = garage.bound(session) else {
        if garage.quick.is_some() {
            return vec![Box::new(words("The battle begins...", 18.0, ACCENT))];
        }
        let line = format!(
            "Bots: {}. Map: {}.",
            format!("{:?}", garage.solo.bot_skill).to_lowercase(),
            match &garage.solo.maps[..] {
                [] => "all in turn".into(),
                [one] => capital(one),
                some => format!("{} in turn", some.len()),
            }
        );
        let button: Box<dyn Scene> = if lock.is_none() {
            wide(Box::new(main_button("Battle", Act::Battle)))
        } else {
            Box::new(words(
                "You cannot take this tank into battle yet.",
                15.0,
                QUIET,
            ))
        };
        return vec![
            Box::new(bsn! {
                Node { align_items: AlignItems::Center, justify_content: JustifyContent::SpaceBetween }
                Children [
                    @words(line, 14.0, QUIET)
                    --
                    @small("Change", Act::Page(Page::Play), false)
                ]
            }),
            button,
        ];
    };
    let (ready, open, _) = standing(session, lobby);
    let mut all: Scenes = vec![Box::new(bsn! {
        @words("", 14.0, INK)
        Status
    })];
    if ready {
        all.push(wide(Box::new(button(
            "Not ready after all",
            Act::Ready(false),
            true,
        ))));
    } else if open {
        all.push(wide(Box::new(main_button("I am ready", Act::Ready(true)))));
    }
    if session.admin && open {
        all.push(wide(Box::new(button("Start now", Act::StartNow, false))));
    }
    all
}

fn status(session: Res<Session>, garage: Res<Garage>, mut texts: Query<&mut Text, With<Status>>) {
    let Some(lobby) = garage.bound(&session) else {
        return;
    };
    let ready = lobby.players.iter().filter(|p| p.ready).count();
    let all = lobby.players.len();
    let next = format!("Next: {}, {}.", capital(&lobby.map), tiers(lobby));
    let now = match lobby.starts_in {
        None => format!("A match is being played. {next}"),
        Some(_) if lobby.rules.lobby_time == 0 => {
            format!("{next} The host starts it. {ready} of {all} are ready.")
        }
        Some(s) => format!("{next} Starts in {s} s, or when all are ready ({ready} of {all})."),
    };
    for mut text in &mut texts {
        if text.0 != now {
            text.0.clone_from(&now);
        }
    }
}

/// What the page is made from, but for its parts.
pub fn key(session: &Session, garage: &Garage) -> String {
    let lobby = garage.bound(session);
    format!("play{}{}", lobby.is_some(), session.hosting())
}

fn part(part: Part) -> impl Scene {
    bsn! {
        template(move |_| Ok(part))
        Shown(None)
        Node { flex_direction: FlexDirection::Column, row_gap: px(6), flex_shrink: 0.0 }
        Pickable::IGNORE
    }
}

fn column(contents: Scenes, width: f32) -> Box<dyn Scene> {
    Box::new(bsn! {
        Node { width: px(width), flex_direction: FlexDirection::Column, row_gap: px(10) }
        Pickable::IGNORE
        Children [ {contents} ]
    })
}

pub fn scenes(session: &Session, garage: &Garage, typed: &Typed) -> Scenes {
    let (players, rules) = (part(Part::Players), part(Part::Rules));
    let columns: Scenes = if garage.bound(session).is_some() {
        let address = when(
            session.hosting(),
            bsn_list! { @words(format!("Others join at {}", address()), 18.0, GOOD) },
        );
        let leave = if session.hosting() {
            "Leave and stop hosting"
        } else {
            "Leave the match"
        };
        let chat = typed.chat.clone();
        vec![
            column(
                vec![Box::new(panel(
                    &session.server,
                    bsn_list! {
                        {address}
                        --
                        @words("", 15.0, INK)
                        Status
                        --
                        {one(players)}
                        --
                        @row(bsn_list! {
                            @input(Field::Chat, chat, 440.0)
                            --
                            @button("Say", Act::Say, false)
                        })
                        --
                        @button(leave, Act::Leave, false)
                        Node { align_self: AlignSelf::FlexStart }
                    },
                ))],
                560.0,
            ),
            column(
                vec![Box::new(panel("Match rules", bsn_list! { {one(rules)} }))],
                430.0,
            ),
        ]
    } else {
        let field = |label: &'static str, field: Field, text: String| {
            bsn! {
                Node { align_items: AlignItems::Center, column_gap: px(10) }
                Children [
                    Node { width: px(130) }
                    Children [ @words(label, 16.0, QUIET) ]
                    --
                    @input(field, text, 250.0)
                ]
            }
        };
        let password = field("Password, if any", Field::Password, typed.password.clone());
        let address = field("Host's address", Field::Address, typed.address.clone());
        let others = bsn_list! {
            @words("One of you hosts on their computer. The others type the address that the host sees.", 15.0, QUIET)
            --
            {password}
            --
            @button("Host a game", Act::Host, false)
            Node { align_self: AlignSelf::FlexStart }
            --
            {address}
            --
            @button("Join", Act::Join, false)
            Node { align_self: AlignSelf::FlexStart }
        };
        vec![
            column(
                vec![
                    Box::new(panel("Against bots", bsn_list! { {one(rules)} })),
                    Box::new(main_button("Battle", Act::Battle)),
                ],
                460.0,
            ),
            column(vec![Box::new(panel("Play with others", others))], 460.0),
        ]
    };
    vec![Box::new(bsn! {
        Node { column_gap: px(20), justify_content: JustifyContent::Center, padding: UiRect::top(px(14)) }
        Pickable::IGNORE
        Children [ {columns} ]
    })]
}

fn refresh(
    session: Res<Session>,
    garage: Res<Garage>,
    mut parts: Query<(Entity, &Part, &mut Shown)>,
    mut commands: Commands,
) {
    let Some(files) = &session.files else { return };
    let lobby = garage.bound(&session);
    for (entity, part, mut shown) in &mut parts {
        let rules = lobby.map_or(&garage.solo, |l| &l.rules);
        let admin = session.admin || lobby.is_none();
        let key = match (part, lobby) {
            (Part::Players, Some(l)) => format!("{:?}{:?}", l.players, session.chat),
            (Part::Players, None) => String::new(),
            (Part::Rules, _) => {
                format!("{rules:?}{admin}{}{}", garage.more_rules, lobby.is_some())
            }
        };
        if shown.0.as_ref() == Some(&key) {
            continue;
        }
        shown.0 = Some(key);
        let scenes = match (part, lobby) {
            (Part::Players, Some(lobby)) => players(&session, lobby),
            (Part::Players, None) => Vec::new(),
            (Part::Rules, _) => self::rules(
                rules,
                &files.maps,
                admin,
                lobby.is_none(),
                garage.more_rules,
            ),
        };
        refill(&mut commands, entity, scenes);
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

fn players(session: &Session, lobby: &LobbyState) -> Scenes {
    let mut all: Scenes = Vec::new();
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
            Node { align_items: AlignItems::Center, column_gap: px(8) }
            Children [
                Node { width: px(220), overflow: Overflow::clip() }
                Children [ @words(name, 16.0, paint_name) ]
                --
                Node { flex_grow: 1.0 }
                Children [ @words(tank, 15.0, QUIET) ]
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

fn rules(rules: &Rules, maps: &[String], admin: bool, solo: bool, more: bool) -> Scenes {
    let mut all: Scenes = Vec::new();
    let about = match (admin, solo) {
        (_, true) => "You need to change nothing here. The bots' tier follows your tank.",
        (true, _) => {
            "You set the rules. The usual ones are fine to start with; point at a name to read what it does."
        }
        _ => "The host or an admin sets these.",
    };
    all.push(Box::new(words(about, 14.0, QUIET)));
    if solo {
        let mut bots: Scenes = vec![Box::new(words("Bots", 15.0, INK))];
        for skill in [BotSkill::Easy, BotSkill::Normal, BotSkill::Hard] {
            let chosen = rules.bot_skill == skill;
            bots.push(Box::new(button(
                format!("{skill:?}"),
                Act::Skill(skill),
                chosen,
            )));
        }
        all.push(Box::new(row(bots)));
    }
    let line = |rule: Rule| -> Box<dyn Scene> {
        let value = rule.value(rules);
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
    // Alone, the tank sets the tier and the button starts the battle.
    let fixed = [
        Rule::Tier,
        Rule::Skill,
        Rule::LobbyTime,
        Rule::Lowest,
        Rule::Highest,
    ];
    let counts = |r: &Rule| !(solo && fixed.contains(r));
    all.extend(Rule::FEW.into_iter().filter(counts).map(line));
    let mut names: Scenes = Vec::new();
    for map in maps {
        let on = rules.maps.is_empty() || rules.maps.contains(map);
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
        all.extend(Rule::MORE.into_iter().filter(counts).map(line));
    }
    if !admin {
        all.push(Box::new(words("Admin password", 14.0, QUIET)));
        all.push(Box::new(row(bsn_list! {
            @input(Field::Admin, String::new(), 190.0)
            --
            @button("Unlock", Act::BecomeAdmin, false)
        })));
    }
    all
}
