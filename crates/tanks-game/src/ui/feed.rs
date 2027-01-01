//! News during a battle: what the player's shells did, on the right of the cross;
//! what was done to the player, on the left; and who destroyed whom, at the top.

use bevy::prelude::*;
use tanks_core::{ShellKind, tank::ShellStats};
use tanks_sim::{Event, Hit, Reason, armor, vehicle::Shape};

use super::{
    garage::detail::shell,
    hud::{module, wheels},
    strikes::{Bases, How, Shot, Strike, Strikes},
    theme::*,
};
use crate::{
    Screen, Step,
    session::{Battlefield, Confirmed, Happened},
    sounds::Cue,
    tanks::{Tanks, modules},
};

/// Seconds a kill stays, and how many at a time.
const KEEP: f32 = 7.0;
const KILLS: usize = 5;
/// The columns beside the cross: how far from it, and how wide.
const CLEAR: f32 = 190.0;
const WIDE: f32 = 200.0;

pub fn plugin(app: &mut App) {
    app.init_resource::<Strikes>()
        .init_resource::<Bases>()
        .init_resource::<Kills>()
        .add_systems(OnEnter(Screen::Battle), open)
        .add_systems(
            Update,
            (note, crew, cards, kills)
                .chain()
                .in_set(Step::Show)
                .run_if(in_state(Screen::Battle)),
        );
}

/// Who destroyed whom: the words, their colour and their age.
#[derive(Resource, Default)]
pub struct Kills(Vec<(String, Color, f32)>);

#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Place {
    #[default]
    Kills,
    /// Blows by the player.
    Dealt,
    /// Blows against them.
    Got,
}

/// What a place was last made from.
#[derive(Component, Clone, Debug, Default)]
struct Shown(String);

fn place(place: Place, node: Node) -> impl Scene {
    bsn! {
        template(move |_| Ok(place))
        Shown("")
        template(move |_| Ok(Node {
            position_type: PositionType::Absolute,
            flex_direction: FlexDirection::Column,
            row_gap: px(4),
            ..node.clone()
        }))
        Pickable::IGNORE
    }
}

fn open(
    mut strikes: ResMut<Strikes>,
    mut bases: ResMut<Bases>,
    mut kills: ResMut<Kills>,
    mut commands: Commands,
) {
    (*strikes, *bases, *kills) = default();
    let dealt = Node {
        left: percent(50),
        top: percent(55),
        width: px(WIDE),
        margin: UiRect::left(px(CLEAR)),
        ..default()
    };
    let got = Node {
        right: percent(50),
        top: percent(55),
        width: px(WIDE),
        margin: UiRect::right(px(CLEAR)),
        ..default()
    };
    // Beside the list of enemies.
    let kills = Node {
        right: px(256),
        top: px(12),
        align_items: AlignItems::FlexEnd,
        ..default()
    };
    commands.spawn_scene(bsn! {
        Node { width: percent(100), height: percent(100), position_type: PositionType::Absolute }
        Pickable::IGNORE
        GlobalZIndex(4)
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            @place(Place::Dealt, dealt)
            --
            @place(Place::Got, got)
            --
            @place(Place::Kills, kills)
        ]
    });
}

/// Why a shell did no harm, from the armour where it struck.
fn reason(
    field: &Battlefield,
    tanks: &Tanks,
    shot: &Shot,
    pos: Vec3,
    tank: usize,
    hit: Hit,
) -> String {
    let Shot {
        gun,
        kind,
        caliber,
        pos: from,
        vel,
        ..
    } = *shot;
    let Some(you) = field.you else {
        return String::new();
    };
    let guns = &field.tanks[you].0.stats.guns;
    let Some(gun) = guns.get(gun as usize) else {
        return String::new();
    };
    let own: Option<&ShellStats> = gun.shells.iter().find(|s| s.kind == kind);
    let away = from.distance(pos);
    let pen = own.map_or(0.0, |s| armor::pen_at(s, away));
    // The way it came down: it has dropped since it left the gun.
    let fall = 9.81 * away / vel.length().max(1.0);
    let dir = (vel - Vec3::Y * fall).normalize_or(Vec3::NEG_Z);
    let met = field.tanks[tank]
        .1
        .trace(&tanks.list[tank].places, pos - dir * 1.5, dir, 4.0);
    let out = armor::resolve(&met, dir, kind, caliber, pen);
    let need = out.armor;
    let slant = (-dir.dot(out.normal)).clamp(0.0, 1.0).acos().to_degrees();
    match hit {
        Hit::Bounced if slant > 60.0 => {
            format!("It struck at a slant of {slant:.0}°. Hit it more squarely.")
        }
        Hit::Bounced => "It struck at too much of a slant. Hit it more squarely.".into(),
        _ if matches!(kind, ShellKind::He | ShellKind::Hesh) => {
            "It burst outside and did part of its damage. It does all of it on thin armour.".into()
        }
        _ if out.verdict == armor::Verdict::Bounced => {
            format!("It struck at a slant of {slant:.0}° and burst outside. Hit it more squarely.")
        }
        _ if need > pen => {
            format!(
                "{need:.0} mm of armour, your {} goes through {pen:.0}. Aim at a thinner place.",
                shell(kind)
            )
        }
        _ => "The armour is too thick there. Aim at the side or the rear.".into(),
    }
}

/// Follows the battle's events.
#[allow(clippy::too_many_arguments)]
pub fn note(
    time: Res<Time>,
    mut events: MessageReader<Happened>,
    mut confirmed: MessageReader<Confirmed>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    mut strikes: ResMut<Strikes>,
    mut bases: ResMut<Bases>,
    mut kills: ResMut<Kills>,
    mut cues: MessageWriter<Cue>,
) {
    let dt = time.delta_secs();
    strikes.tick(dt);
    bases.watch(field.capture, dt);
    kills.0.iter_mut().for_each(|k| k.2 += dt);
    kills.0.retain(|k| k.2 < KEEP);
    for shot in confirmed.read() {
        strikes.confirm(shot.shown, shot.shell);
    }
    let you = field.you.map(|i| i as u8);
    for Happened(event) in events.read() {
        if let Some(you) = you {
            strikes.take(event, you);
        }
        match *event {
            Event::Impact {
                hit: hit @ (Hit::Bounced | Hit::Stopped),
                tank: Some(tank),
                pos,
                shell,
                ..
            } if Some(tank) != you => {
                let its = |s: &&mut Strike| s.age == 0.0 && s.other == tank;
                let blow = strikes.dealt.last_mut().filter(its);
                let Some((blow, shot)) = blow.and_then(|b| b.shot.map(|s| (b, s))) else {
                    continue;
                };
                if !shot.is(shell) || field.seat(tank as usize).team == field.team {
                    continue;
                }
                blow.why = match blow.small() {
                    true if blow.flame() || blow.harmed() => String::new(),
                    true => "Use the main gun on it.".into(),
                    false => reason(&field, &tanks, &shot, pos, tank as usize, hit),
                };
            }
            Event::Damage {
                tank,
                by,
                reason: Reason::Ram,
                ..
            } if Some(tank) == you => {
                // It came from where the other one is.
                if let Some(blow) = strikes.got.last_mut() {
                    blow.from = tanks.list.get(by as usize).map(|t| t.pose.body.pos);
                }
            }
            Event::Killed { tank, by, reason } => {
                let name = |i: u8| match Some(i) == you {
                    true => "You",
                    false => field.seat(i as usize).name.as_str(),
                };
                let whom = if Some(tank) == you { "you" } else { name(tank) };
                let text = match reason {
                    _ if by == tank && reason == Reason::Water => format!("{} drowned", name(tank)),
                    _ if by == tank && Some(tank) == you => "You are out".into(),
                    _ if by == tank => format!("{} is out", name(tank)),
                    Reason::Fire => format!("{} burnt {whom}", name(by)),
                    Reason::Ammo => format!("{} blew up {whom}", name(by)),
                    Reason::Ram => format!("{} rammed {whom}", name(by)),
                    _ => format!("{} destroyed {whom}", name(by)),
                };
                let friend = field.seat(tank as usize).team == field.team;
                // The player's own stand out, else it is good or bad news.
                let color = match friend {
                    _ if Some(by) == you && !friend => ACCENT,
                    true => BAD,
                    false => GOOD,
                };
                kills.0.push((text, color, 0.0));
                if Some(by) == you && !friend {
                    cues.write(Cue::Kill);
                }
            }
            _ => {}
        }
    }
    let extra = kills.0.len().saturating_sub(KILLS);
    kills.0.drain(..extra);
    strikes.trim();
}

/// Tells when a part of the own tank breaks or works again.
fn crew(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    mut strikes: ResMut<Strikes>,
    mut before: Local<Vec<Shape>>,
    mut cues: MessageWriter<Cue>,
) {
    let own = tanks.own.as_ref();
    let own = own.filter(|o| tanks.list[o.tank as usize].hp > 0);
    let Some(own) = own else {
        before.clear();
        return;
    };
    for ((kind, now), old) in modules(&field, own).into_iter().zip(&*before) {
        match (*old == Shape::Broken, now == Shape::Broken) {
            (true, false) => {
                strikes.mended(own.tank, kind);
                cues.write(Cue::Mended);
            }
            (false, true) => {
                cues.write(Cue::Broken);
            }
            _ => {}
        }
    }
    before.clone_from(&own.modules);
}

/// The headline of a card and its colour: a figure if there is one, and what happened.
fn headline(blow: &Strike, mine: bool, friend: bool) -> (String, &'static str, Color) {
    let (small, flame) = (blow.small(), blow.flame());
    let figure = |x: f32| format!("{:.0}", x.ceil());
    let lost = blow.damage > 0.0;
    let what = match blow.how {
        How::Mended => "Mended",
        How::Burnt => "by fire",
        How::Rammed => "rammed",
        How::Near => "burst beside",
        _ if flame => "by flames",
        _ if small && lost => "machine gun",
        How::Stopped if lost => "burst outside",
        How::Pierced if lost => "pierced",
        How::Pierced => "Pierced",
        How::Bounced => "Bounced off",
        How::Stopped => "Did not pierce",
    };
    match (mine, lost) {
        _ if blow.how == How::Mended => (String::new(), what, GOOD),
        (true, _) if friend => (String::new(), "You hit a friend", BAD),
        (true, true) if blow.killed => (figure(blow.damage), "destroyed", GOOD),
        (true, true) => (figure(blow.damage), what, GOOD),
        (true, false) if blow.how == How::Pierced => (String::new(), what, GOOD),
        (true, false) => (String::new(), what, ACCENT),
        (false, true) => (format!("-{}", figure(blow.damage)), what, BAD),
        (false, false) if blow.blocked > 0.0 => {
            let what = if blow.how == How::Bounced {
                "bounced off"
            } else {
                "blocked"
            };
            (figure(blow.blocked), what, GOOD)
        }
        (false, false) => (String::new(), what, INK),
    }
}

/// Whom it was about, what broke, and whether it burns.
fn details(blow: &Strike, field: &Battlefield, mine: bool) -> String {
    let hurt = match (mine, field.you) {
        (true, _) => blow.other as usize,
        (false, Some(you)) => you,
        _ => return String::new(),
    };
    let wheeled = wheels(Some(&field.tanks[hurt].0));
    let mut parts = Vec::new();
    if blow.how != How::Mended {
        parts.push(field.tanks[blow.other as usize].0.shape.name.clone());
    }
    for (kind, shape) in &blow.modules {
        let name = module(*kind, wheeled);
        parts.push(match shape {
            _ if blow.how == How::Mended => name.into(),
            Shape::Broken => format!("{} broken", name.to_lowercase()),
            _ => format!("{} damaged", name.to_lowercase()),
        });
    }
    if blow.fire {
        parts.push("on fire".into());
    }
    if !mine && blow.damage > 0.0 && blow.blocked >= 1.0 {
        parts.push(format!("{:.0} blocked", blow.blocked));
    }
    parts.join(", ")
}

/// A card with a strip of its colour along the side.
fn card(head: (String, &'static str, Color), details: String, why: String) -> impl Scene {
    let (figure, what, color) = head;
    let figure = when(
        !figure.is_empty(),
        bsn_list! { @words(figure, 22.0, color) },
    );
    let details = when(
        !details.is_empty(),
        bsn_list! { @words(details, 14.0, INK) },
    );
    let why = when(!why.is_empty(), bsn_list! { @words(why, 14.0, QUIET) });
    bsn! {
        Node { border_radius: BorderRadius::all(px(4)), overflow: Overflow::clip() }
        BackgroundColor(SHADE)
        Pickable::IGNORE
        Children [
            Node { width: px(4), flex_shrink: 0.0 }
            BackgroundColor(color)
            Pickable::IGNORE
            --
            Node {
                flex_direction: FlexDirection::Column,
                flex_shrink: 1.0,
                min_width: px(0),
                padding: UiRect { left: px(8), right: px(8), top: px(2), bottom: px(4) },
            }
            Pickable::IGNORE
            Children [
                Node { column_gap: px(6), align_items: AlignItems::Baseline }
                Pickable::IGNORE
                Children [ {figure} -- @words(what, 17.0, color) ]
                --
                {details}
                --
                {why}
            ]
        ]
    }
}

/// The newest on top, nearest to where the player looks.
fn cards(
    field: Res<Battlefield>,
    strikes: Res<Strikes>,
    mut places: Query<(Entity, &Place, &mut Shown)>,
    mut commands: Commands,
) {
    for (entity, place, mut shown) in &mut places {
        let (list, mine) = match place {
            Place::Dealt => (&strikes.dealt, true),
            Place::Got => (&strikes.got, false),
            Place::Kills => continue,
        };
        let told = list.iter().rev().enumerate().map(|(i, blow)| {
            let friend = mine && field.seat(blow.other as usize).team == field.team;
            // One explanation at a time is enough to read.
            let why = match i == 0 && blow.modules.is_empty() && !blow.killed {
                true => blow.why.clone(),
                false => String::new(),
            };
            let head = headline(blow, mine, friend);
            (head, details(blow, &field, mine), why)
        });
        let told: Vec<_> = told.collect();
        let key = format!("{told:?}");
        if shown.0 == key {
            continue;
        }
        shown.0 = key;
        let cards = told.into_iter();
        let cards = cards.map(|(h, d, w)| Box::new(card(h, d, w)) as Box<dyn Scene>);
        refill(&mut commands, entity, cards.collect::<Vec<_>>());
    }
}

fn kills(
    kills: Res<Kills>,
    mut places: Query<(Entity, &Place, &mut Shown)>,
    mut commands: Commands,
) {
    for (entity, place, mut shown) in &mut places {
        if *place != Place::Kills {
            continue;
        }
        let key: Vec<&str> = kills.0.iter().map(|k| k.0.as_str()).collect();
        let key = key.join("|");
        if shown.0 == key {
            continue;
        }
        shown.0 = key;
        let lines = kills.0.iter().map(|(text, color, _)| {
            let (text, color) = (text.clone(), *color);
            Box::new(bsn! {
                Node { padding: UiRect::axes(px(8), px(1)), border_radius: BorderRadius::all(px(4)) }
                BackgroundColor(SHADE)
                Pickable::IGNORE
                Children [ @words(text, 15.0, color) ]
            }) as Box<dyn Scene>
        });
        refill(&mut commands, entity, lines.collect::<Vec<_>>());
    }
}
