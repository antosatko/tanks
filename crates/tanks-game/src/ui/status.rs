//! What happens: the player's hits and why they failed, the kills, the two
//! teams, and the hints of the first battle.

use bevy::prelude::*;
use tanks_core::{ShellKind, tank::ShellStats};
use tanks_sim::{Event, Hit, Reason, armor};

use super::{garage::detail::shell, help, hud::alive, lobby::roman, saved::Saved, theme::*};
use crate::{
    Screen, Step,
    controls::{Paused, Wishes},
    session::{Battlefield, Confirmed, Happened},
    tanks::Tanks,
};

const KEEP: f32 = 7.0;

pub fn plugin(app: &mut App) {
    app.init_resource::<Feed>()
        .add_systems(OnEnter(Screen::Battle), open)
        .add_systems(
            Update,
            (note, show_feed, lists, hints)
                .chain()
                .in_set(Step::Show)
                .run_if(in_state(Screen::Battle)),
        );
}

/// A piece of news: what, why, its colour and its age.
#[derive(Clone, Debug, PartialEq)]
struct News {
    what: String,
    why: String,
    color: Color,
    age: f32,
}

/// A shell of the player's on its way.
#[derive(Clone, Copy)]
struct Shot {
    id: u32,
    /// The gun and where it stood, unless another's word is all there is.
    from: Option<(u8, ShellKind, f32, Vec3, Vec3)>,
}

/// The latest news. Kills and own hits are kept apart.
#[derive(Resource, Default)]
struct Feed {
    kills: Vec<News>,
    hits: Vec<News>,
    shots: Vec<Shot>,
    /// The own damage in this battle.
    damage: f32,
    /// Of the last line, while hits still add to it.
    sum: f32,
}

#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Place {
    #[default]
    Kills,
    Hits,
    Friends,
    Enemies,
    Hints,
}

/// What a place was last made from.
#[derive(Component, Clone, Debug, Default)]
struct Shown(String);

fn place(place: Place, back: Color, node: Node) -> impl SceneList {
    bsn_list! {
        template(move |_| Ok(place))
        Shown("")
        template(move |_| Ok(Node { flex_direction: FlexDirection::Column, ..node.clone() }))
        BackgroundColor(back)
        Pickable::IGNORE
    }
}

/// Who destroyed whom, for the HUD to put somewhere.
pub fn kills() -> impl SceneList {
    place(
        Place::Kills,
        Color::NONE,
        Node {
            row_gap: px(2),
            ..default()
        },
    )
}

fn open(mut feed: ResMut<Feed>, mut commands: Commands) {
    *feed = default();
    let absolute = Node {
        position_type: PositionType::Absolute,
        ..default()
    };
    let hits = place(
        Place::Hits,
        Color::NONE,
        Node {
            left: percent(61),
            top: percent(54),
            width: px(232),
            row_gap: px(2),
            ..absolute.clone()
        },
    );
    let list = Node {
        width: px(230),
        padding: UiRect::axes(px(9), px(6)),
        row_gap: px(1),
        border_radius: BorderRadius::all(px(4)),
        ..default()
    };
    let friends = place(Place::Friends, SHADE, list.clone());
    let hints = place(
        Place::Hints,
        SHADE,
        Node {
            display: Display::None,
            ..list.clone()
        },
    );
    let enemies = place(
        Place::Enemies,
        SHADE,
        Node {
            position_type: PositionType::Absolute,
            right: px(16),
            top: px(12),
            ..list
        },
    );
    commands.spawn_scene(bsn! {
        Node { width: percent(100), height: percent(100), position_type: PositionType::Absolute }
        Pickable::IGNORE
        GlobalZIndex(5)
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            {hits}
            --
            Node {
                position_type: PositionType::Absolute,
                left: px(16),
                top: px(12),
                flex_direction: FlexDirection::Column,
                row_gap: px(8),
            }
            Pickable::IGNORE
            Children [
                {friends}
                --
                {hints}
            ]
            --
            {enemies}
        ]
    });
}

/// Adds a line, or freshens the last if it says the same.
fn tell(list: &mut Vec<News>, what: impl Into<String>, why: String, color: Color) {
    let news = News {
        what: what.into(),
        why,
        color,
        age: 0.0,
    };
    if list
        .last()
        .is_some_and(|l| l.what == news.what && l.why == news.why && l.age < 3.0)
    {
        list.pop();
    }
    list.push(news);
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
    let Some((gun, kind, caliber, from, vel)) = shot.from else {
        return String::new();
    };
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
        _ if kind == ShellKind::He => "High explosive burst outside. Use it on thin armour.".into(),
        _ if need > pen => {
            format!(
                "{need:.0} mm of armour, your {} goes through {pen:.0}. Aim at a thinner place.",
                shell(kind)
            )
        }
        _ => "The armour is too thick there. Aim at the side or the rear.".into(),
    }
}

fn note(
    time: Res<Time>,
    mut events: MessageReader<Happened>,
    mut confirmed: MessageReader<Confirmed>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    mut feed: ResMut<Feed>,
) {
    let dt = time.delta_secs();
    let feed = &mut *feed;
    for list in [&mut feed.kills, &mut feed.hits] {
        list.iter_mut().for_each(|n| n.age += dt);
        list.retain(|n| n.age < KEEP);
    }
    let you = field.you.map(|i| i as u8);
    let name = |i: u8| &field.seat(i as usize).name;
    for shot in confirmed.read() {
        let from = feed
            .shots
            .iter()
            .rev()
            .find(|s| s.id == shot.shown)
            .and_then(|s| s.from);
        feed.shots.push(Shot {
            id: shot.shell,
            from,
        });
    }
    for Happened(event) in events.read() {
        match *event {
            Event::Fired {
                tank,
                shell,
                gun,
                kind,
                caliber,
                pos,
                vel,
                ..
            } if Some(tank) == you => {
                feed.shots.push(Shot {
                    id: shell,
                    from: Some((gun, kind, caliber, pos, vel)),
                });
            }
            Event::Impact {
                shell,
                hit: hit @ (Hit::Bounced | Hit::Stopped),
                tank: Some(tank),
                pos,
                ..
            } => {
                let Some(shot) = feed.shots.iter().rev().find(|s| s.id == shell).copied() else {
                    continue;
                };
                if shot.from.is_some_and(|(_, _, caliber, ..)| caliber < 20.0) {
                    let why = "Use the main gun on it.".to_string();
                    tell(&mut feed.hits, "Machine gun: too weak here", why, ACCENT);
                    continue;
                }
                if shot
                    .from
                    .is_some_and(|(_, kind, ..)| kind == ShellKind::Flame)
                {
                    continue; // It did harm all the same.
                }
                let what = if hit == Hit::Bounced {
                    "Bounced off"
                } else {
                    "Did not pierce"
                };
                let why = reason(&field, &tanks, &shot, pos, tank as usize, hit);
                tell(&mut feed.hits, what, why, BAD);
            }
            Event::Damage {
                tank,
                by,
                amount,
                reason,
            } if Some(by) == you && by != tank => {
                feed.damage += amount;
                let what = match reason {
                    Reason::Fire => "burnt",
                    Reason::Ram => "rammed",
                    _ => "damage",
                };
                // Fire and machine guns add to the last line, not one each.
                let more = amount < 40.0
                    && feed
                        .hits
                        .last()
                        .is_some_and(|l| l.what.ends_with(what) && l.age < 1.5);
                if more {
                    feed.hits.pop();
                }
                feed.sum = if more { feed.sum + amount } else { amount };
                let text = format!("{:.0} {what}", feed.sum);
                feed.hits.push(News {
                    what: text,
                    why: String::new(),
                    color: GOOD,
                    age: 0.0,
                });
            }
            Event::Module {
                tank,
                by,
                kind,
                shape,
            } if Some(by) == you && by != tank => {
                let shape = format!("{shape:?}").to_lowercase();
                let kind = format!("{kind:?}").to_lowercase();
                let kind = match kind.as_str() {
                    "turretring" => "turret ring",
                    "trackl" | "trackr" => "track",
                    other => other,
                };
                if shape != "whole" {
                    tell(
                        &mut feed.hits,
                        format!("Its {kind} is {shape}"),
                        String::new(),
                        ACCENT,
                    );
                }
            }
            Event::Killed { tank, by, reason } => {
                let friend = field.seat(tank as usize).team == field.team;
                let text = match reason {
                    _ if by == tank && reason == Reason::Water => {
                        format!("{} drowned", name(tank))
                    }
                    _ if by == tank => format!("{} is out", name(tank)),
                    Reason::Fire => format!("{} burnt {}", name(by), name(tank)),
                    Reason::Ammo => format!("{} blew up {}", name(by), name(tank)),
                    Reason::Ram => format!("{} rammed {}", name(by), name(tank)),
                    _ => format!("{} destroyed {}", name(by), name(tank)),
                };
                // Good or bad news.
                tell(
                    &mut feed.kills,
                    text,
                    String::new(),
                    if friend { BAD } else { GOOD },
                );
            }
            _ => {}
        }
    }
    let old = feed.shots.len().saturating_sub(80);
    feed.shots.drain(..old);
    for (list, most) in [(&mut feed.kills, 5), (&mut feed.hits, 4)] {
        let extra = list.len().saturating_sub(most);
        list.drain(..extra);
    }
}

fn dark(text: impl Into<String>, size: f32, color: Color) -> impl Scene {
    bsn! {
        @words(text, size, color)
        template(|_| Ok(shadow()))
    }
}

fn show_feed(
    feed: Res<Feed>,
    mut places: Query<(Entity, &Place, &mut Shown)>,
    mut commands: Commands,
) {
    for (entity, place, mut shown) in &mut places {
        let (list, size) = match place {
            Place::Kills => (&feed.kills, 16.0),
            Place::Hits => (&feed.hits, 19.0),
            _ => continue,
        };
        let key: String = list
            .iter()
            .flat_map(|n| [n.what.as_str(), n.why.as_str(), "|"])
            .collect();
        if shown.0 == key {
            continue;
        }
        shown.0 = key;
        let mut lines: Vec<Box<dyn Scene>> = Vec::new();
        for (i, n) in list.iter().enumerate() {
            lines.push(Box::new(dark(n.what.clone(), size, n.color)));
            // One explanation at a time is enough to read.
            if !n.why.is_empty() && i + 1 == list.len() {
                lines.push(Box::new(dark(n.why.clone(), 15.0, INK)));
            }
        }
        if *place == Place::Hits && !lines.is_empty() && feed.damage > 0.0 {
            lines.push(Box::new(dark(
                format!("{:.0} damage in all", feed.damage),
                15.0,
                INK,
            )));
        }
        refill(&mut commands, entity, lines);
    }
}

fn lists(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    wishes: Res<Wishes>,
    mut places: Query<(Entity, &Place, &mut Shown)>,
    mut commands: Commands,
) {
    let more = wishes.details;
    for (entity, place, mut shown) in &mut places {
        let friends = match place {
            Place::Friends => true,
            Place::Enemies => false,
            _ => continue,
        };
        let all = field.start.roster.iter().enumerate();
        let seats: Vec<usize> = all
            .filter(|(_, s)| (s.team == field.team) == friends)
            .map(|(i, _)| i)
            .collect();
        let mut key = format!("{more}");
        for &i in &seats {
            let hp = tanks.list.get(i).map_or(0, |t| t.hp);
            // The exact health matters only while it is shown.
            key += &format!(" {}", if more { hp } else { hp.min(1) });
        }
        if shown.0 == key {
            continue;
        }
        shown.0 = key;
        let title = if friends { "Your team" } else { "Enemies" };
        let mut lines: Vec<Box<dyn Scene>> = vec![Box::new(words(
            title,
            15.0,
            if friends { GOOD } else { BAD },
        ))];
        for i in seats {
            let shape = &field.tanks[i].0.shape;
            let color = match (alive(&tanks, i), Some(i) == field.you) {
                (false, _) => QUIET.with_alpha(0.5),
                (_, true) => ACCENT,
                _ => INK,
            };
            let right = if more {
                format!("{}  {} HP", roman(shape.tier), tanks.list[i].hp)
            } else {
                field.seat(i).name.clone()
            };
            let tank = shape.name.clone();
            lines.push(Box::new(bsn! {
                Node { justify_content: JustifyContent::SpaceBetween, column_gap: px(8), height: px(20) }
                Pickable::IGNORE
                Children [
                    Node { overflow: Overflow::clip(), flex_shrink: 1.0, min_width: px(0) }
                    Pickable::IGNORE
                    Children [ @words(tank, 15.0, color) template(|_| Ok(TextLayout::no_wrap())) ]
                    --
                    Node { flex_shrink: 0.0 }
                    Pickable::IGNORE
                    Children [ @words(right, 13.0, {QUIET.with_alpha(color.alpha())}) ]
                ]
            }));
        }
        refill(&mut commands, entity, lines);
    }
}

/// The most needed keys, until the player puts them away with `H`.
fn hints(
    keys: Res<ButtonInput<KeyCode>>,
    paused: Res<Paused>,
    mut saved: ResMut<Saved>,
    mut places: Query<(Entity, &Place, &mut Shown, &mut Node)>,
    mut commands: Commands,
) {
    if keys.just_pressed(KeyCode::KeyH) && !paused.0 {
        saved.hinted = !saved.hinted;
    }
    for (entity, place, mut shown, mut node) in &mut places {
        let now = if saved.hinted { "off" } else { "on" };
        if *place != Place::Hints || shown.0 == now {
            continue;
        }
        shown.0 = now.into();
        node.display = if saved.hinted {
            Display::None
        } else {
            Display::Flex
        };
        let mut lines = help::keys(14.0, 88.0);
        lines.truncate(7);
        lines.push(Box::new(words("H hides this", 14.0, QUIET)));
        refill(&mut commands, entity, lines);
    }
}
