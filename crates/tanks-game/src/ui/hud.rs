//! The HUD's figures: gun, shells, health and modules, what the player has done,
//! clock and bases.

use bevy::prelude::*;
use tanks_core::{ModuleKind, tank::Tank};
use tanks_sim::vehicle::Shape;

use super::{strikes::Bases, theme::*};
use crate::{
    Screen, Step,
    aim::Aim,
    camera::Rig,
    session::{Battlefield, Session},
    tanks::{Tanks, modules},
};

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        (lines, bars, panels, parts, sums)
            .in_set(Step::Show)
            .run_if(in_state(Screen::Battle)),
    );
}

/// A text the projection writes.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Line {
    #[default]
    Name,
    Health,
    Speed,
    Reload,
    Range,
    Seen,
    Clock,
    /// Friends or enemies left.
    Count(bool),
    /// What one has to do to win.
    Goal,
    /// Who is taking whose base: we theirs, or they ours.
    Base(bool),
    /// What a hit has just cost us of theirs, or them of ours.
    Lost(bool),
    Burning,
    Countdown,
    Watching,
    Net,
}

#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Bar {
    #[default]
    Health,
    /// Behind that: what has just gone.
    Gone,
    Reload,
    /// Of the friendly and of the enemy team.
    Capture(bool),
}

/// The box of the own tank, gone with it.
#[derive(Component, Clone, Copy, Debug, Default)]
struct OwnBox;

/// The picture of a part of the tank, shown while it is not well.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Hurt(usize);

/// A running total of the own battle.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Sum {
    #[default]
    Damage,
    Blocked,
    Kills,
}

/// The box of the totals, and how long ago each of them last grew.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Totals;

#[derive(Component, Clone, Copy, Debug, Default)]
struct Grown(f32);

/// Seconds a total stands out after it has grown.
const GLOW: f32 = 1.2;

fn sum(which: Sum, name: &'static str) -> impl Scene {
    bsn! {
        Node {
            column_gap: px(6),
            align_items: AlignItems::Center,
            justify_content: JustifyContent::Center,
            flex_grow: 1.0,
            flex_basis: px(0),
        }
        Pickable::IGNORE
        Children [
            @icon(name, Vec2::splat(18.0), QUIET)
            --
            @words("0", 20.0, INK)
            template(move |_| Ok(which))
            Grown(GLOW)
        ]
    }
}

fn hurt(i: usize) -> impl Scene {
    bsn! {
        @icon("engine", Vec2::splat(22.0), INK)
        Node { display: Display::None }
        Hurt(i)
    }
}

fn line(which: Line, size: f32) -> impl Scene {
    bsn! {
        @words("", size, INK)
        Node { display: Display::None }
        template(move |_| Ok(which))
        template(|_| Ok(shadow()))
    }
}

/// A line in a box of its own, for what must not be missed.
fn pill(which: Line, size: f32) -> impl Scene {
    bsn! {
        @words("", size, INK)
        Node {
            display: Display::None,
            padding: UiRect::axes(px(12), px(2)),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(SHADE)
        template(move |_| Ok(which))
    }
}

/// The own health over what a hit has just taken.
fn health(width: f32, height: f32) -> impl Scene {
    let part = |which: Bar, color: Color| {
        bsn! {
            template(move |_| Ok(which))
            Node { position_type: PositionType::Absolute, width: percent(0), height: percent(100) }
            BackgroundColor(color)
            Pickable::IGNORE
        }
    };
    let (gone, left) = (part(Bar::Gone, INK), part(Bar::Health, GOOD));
    bsn! {
        Node {
            width: px(width),
            height: px(height),
            overflow: Overflow::clip(),
            border_radius: BorderRadius::all(px(3)),
        }
        BackgroundColor(HOLLOW)
        Pickable::IGNORE
        Children [ {gone} -- {left} ]
    }
}

fn bar(which: Bar, width: f32, height: f32) -> impl Scene {
    bsn! {
        Node { width: px(width), height: px(height) }
        BackgroundColor(SHADE)
        Pickable::IGNORE
        Children [
            template(move |_| Ok(which))
            Node { width: percent(0), height: percent(100) }
            BackgroundColor(GOOD)
            Pickable::IGNORE
        ]
    }
}

fn open(mut commands: Commands) {
    let hurt: Vec<Box<dyn Scene>> = (0..ModuleKind::ALL.len())
        .map(|i| Box::new(hurt(i)) as Box<dyn Scene>)
        .collect();
    commands.spawn_scene(bsn! {
        Node { width: percent(100), height: percent(100), position_type: PositionType::Absolute }
        Pickable::IGNORE
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            // Beside the cross, clear of the own tank under it.
            Node {
                position_type: PositionType::Absolute,
                right: percent(50),
                top: percent(50),
                margin: UiRect { right: px(64), top: px(-13) },
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::FlexEnd,
                row_gap: px(3),
            }
            Pickable::IGNORE
            Children [ @line(Line::Reload, 20.0) -- @bar(Bar::Reload, 90.0, 5.0) ]
            --
            Node {
                position_type: PositionType::Absolute,
                left: percent(50),
                top: percent(50),
                margin: UiRect { left: px(64), top: px(-13) },
            }
            Pickable::IGNORE
            Children [ @line(Line::Range, 20.0) ]
            --
            // The own tank, bottom left, with what it has done over it.
            Node {
                position_type: PositionType::Absolute,
                left: px(16),
                bottom: px(16),
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::FlexStart,
                row_gap: px(8),
            }
            Pickable::IGNORE
            Children [
                Totals
                Node {
                    width: px(230),
                    padding: UiRect::axes(px(6), px(4)),
                    border_radius: BorderRadius::all(px(4)),
                }
                BackgroundColor(SHADE)
                Pickable::IGNORE
                Children [
                    @sum(Sum::Damage, "damage")
                    --
                    @sum(Sum::Blocked, "blocked")
                    --
                    @sum(Sum::Kills, "kills")
                ]
                --
                OwnBox
                Node {
                    width: px(230),
                    padding: UiRect::all(px(10)),
                    flex_direction: FlexDirection::Column,
                    row_gap: px(4),
                    border_radius: BorderRadius::all(px(4)),
                }
                BackgroundColor(SHADE)
                Pickable::IGNORE
                Children [
                    Node { column_gap: px(4) }
                    Pickable::IGNORE
                    Children [ {hurt} ]
                    --
                    @line(Line::Name, 18.0)
                    --
                    @health(210.0, 10.0)
                    --
                    Node { justify_content: JustifyContent::SpaceBetween }
                    Pickable::IGNORE
                    Children [ @line(Line::Health, 18.0) -- @line(Line::Speed, 18.0) ]
                ]
            ]
            --
            // Guns and shells, bottom middle.
            Node {
                position_type: PositionType::Absolute,
                bottom: px(16),
                left: percent(50),
                width: px(780),
                margin: UiRect { left: px(-390) },
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(6),
            }
            Pickable::IGNORE
            Children [
                @line(Line::Watching, 20.0)
                --
                @super::ammo::row()
            ]
            --
            // The clock, the goal and the bases, top middle.
            Node {
                position_type: PositionType::Absolute,
                top: px(10),
                left: percent(50),
                width: px(520),
                margin: UiRect { left: px(-260) },
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(5),
            }
            Pickable::IGNORE
            Children [
                Node {
                    padding: UiRect::axes(px(14), px(2)),
                    column_gap: px(18),
                    align_items: AlignItems::Center,
                    border_radius: BorderRadius::all(px(4)),
                }
                BackgroundColor(SHADE)
                Pickable::IGNORE
                Children [
                    @line(Line::Count(true), 26.0)
                    --
                    @line(Line::Clock, 24.0)
                    --
                    @line(Line::Count(false), 26.0)
                ]
                --
                @pill(Line::Goal, 15.0)
                --
                @pill(Line::Base(true), 16.0)
                --
                @bar(Bar::Capture(true), 260.0, 8.0)
                --
                @pill(Line::Base(false), 16.0)
                --
                @bar(Bar::Capture(false), 260.0, 8.0)
                --
                @pill(Line::Lost(true), 16.0)
                --
                @pill(Line::Lost(false), 16.0)
                --
                @pill(Line::Burning, 20.0)
                --
                @pill(Line::Seen, 20.0)
                --
                @line(Line::Countdown, 44.0)
            ]
            --
            Node { position_type: PositionType::Absolute, right: px(8), bottom: px(4) }
            Pickable::IGNORE
            Children [ @line(Line::Net, 13.0) ]
        ]
    });
}

pub fn module(kind: ModuleKind, wheeled: bool) -> &'static str {
    match kind {
        ModuleKind::Engine => "Engine",
        ModuleKind::Ammo => "Ammo rack",
        ModuleKind::Fuel => "Fuel tank",
        ModuleKind::TurretRing => "Turret ring",
        ModuleKind::Gun => "Gun",
        ModuleKind::Optics => "Optics",
        ModuleKind::TrackL if wheeled => "Left wheels",
        ModuleKind::TrackR if wheeled => "Right wheels",
        ModuleKind::TrackL => "Left track",
        ModuleKind::TrackR => "Right track",
    }
}

pub fn wheels(tank: Option<&std::sync::Arc<Tank>>) -> bool {
    tank.is_some_and(|t| t.shape.tracks.wheeled())
}

/// Which icon shows a part, and whether as its mirror image.
fn picture(kind: ModuleKind, wheeled: bool) -> (&'static str, bool) {
    match kind {
        ModuleKind::Engine => ("engine", false),
        ModuleKind::Ammo => ("ammo", false),
        ModuleKind::Fuel => ("fuel", false),
        ModuleKind::TurretRing => ("turret-ring", false),
        ModuleKind::Gun => ("gun", false),
        ModuleKind::Optics => ("optics", false),
        ModuleKind::TrackL | ModuleKind::TrackR => {
            let name = if wheeled { "wheels" } else { "track" };
            (name, kind == ModuleKind::TrackR)
        }
    }
}

/// Shows the box of the own tank while there is one.
fn panels(field: Res<Battlefield>, tanks: Res<Tanks>, mut own: Query<&mut Node, With<OwnBox>>) {
    let you = field.you.filter(|i| alive(&tanks, *i));
    for mut node in &mut own {
        shown(&mut node, you.is_some());
    }
}

fn shown(node: &mut Mut<Node>, on: bool) {
    let display = if on { Display::Flex } else { Display::None };
    if node.display != display {
        node.display = display;
    }
}

/// Shows the parts that are damaged or broken: only those are worth the player's eyes.
fn parts(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    server: Res<AssetServer>,
    mut icons: Query<(&Hurt, &mut Node, &mut ImageNode)>,
) {
    let own = tanks.own.as_ref();
    let states = own.map(|o| modules(&field, o)).unwrap_or_default();
    let wheeled = wheels(own.map(|o| &field.tanks[o.tank as usize].0));
    for (Hurt(i), mut node, mut image) in &mut icons {
        let state = states.get(*i).filter(|(_, s)| *s != Shape::Whole);
        shown(&mut node, state.is_some());
        let Some((kind, shape)) = state else { continue };
        let (name, mirrored) = picture(*kind, wheeled);
        let file = server.load(icon_file(name));
        let paint = if *shape == Shape::Broken { BAD } else { ACCENT };
        if image.image != file || image.color != paint {
            image.image = file;
            image.flip_x = mirrored;
            image.color = paint;
        }
    }
}

#[allow(clippy::too_many_arguments)]
fn lines(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    aim: Res<Aim>,
    rig: Res<Rig>,
    wishes: Res<crate::controls::Wishes>,
    session: Res<Session>,
    bases: Res<Bases>,
    mut lines: Query<(&Line, &mut Text, &mut TextColor, &mut Node)>,
) {
    let own = tanks
        .own
        .as_ref()
        .filter(|o| tanks.list[o.tank as usize].hp > 0);
    let def = own.map(|o| &field.tanks[o.tank as usize].0);
    for (line, mut text, mut color, mut node) in &mut lines {
        let (now, paint) = match (*line, own, def) {
            (Line::Name, Some(_), Some(def)) => (def.shape.name.clone(), INK),
            (Line::Health, Some(own), Some(def)) => {
                let t = &tanks.list[own.tank as usize];
                (format!("{} / {:.0} HP", t.hp, def.stats.hp), INK)
            }
            (Line::Speed, Some(own), _) => (format!("{:.0} km/h", own.speed.abs() * 3.6), INK),
            (Line::Reload, Some(own), Some(def)) => super::ammo::main_state(own, def),
            (Line::Range, Some(own), Some(def)) if aim.blocked => {
                let from = tanks.list[own.tank as usize].places.guns[0];
                let from = from.transform_point3(def.shape.guns[0].muzzle);
                (format!("Blocked at {:.0} m", from.distance(aim.gun)), BAD)
            }
            (Line::Range, Some(_), _) => (format!("{:.0} m", aim.distance), INK),
            (Line::Seen, Some(own), _) if tanks.list[own.tank as usize].spotted => {
                ("SPOTTED: the enemy sees you".into(), BAD)
            }
            (Line::Clock, ..) => {
                let left = (field.start.rules.time_limit as f32 - field.time).max(0.0) as u32;
                (format!("{}:{:02}", left / 60, left % 60), INK)
            }
            (Line::Count(friend), ..) => {
                let on = |i: &usize| (field.seat(*i).team == field.team) == friend;
                let left = (0..tanks.list.len())
                    .filter(on)
                    .filter(|i| alive(&tanks, *i))
                    .count();
                (left.to_string(), if friend { GOOD } else { BAD })
            }
            (Line::Goal, ..) if field.countdown > 0.0 || field.time < 25.0 || wishes.details => (
                "Destroy all enemies, or take their base: the red ring on the map".into(),
                INK,
            ),
            (Line::Base(ours), ..) => {
                let team = if ours { field.team } else { 1 - field.team };
                let share = field.capture[team as usize];
                match (share > 0.0, ours) {
                    (true, true) => (
                        format!("Your team is taking the enemy base: {share:.0}%"),
                        GOOD,
                    ),
                    (true, false) => (format!("The enemy is taking your base: {share:.0}%"), BAD),
                    _ => default_line(),
                }
            }
            (Line::Lost(ours), ..) => {
                let team = if ours { field.team } else { 1 - field.team };
                match (bases.lost[team as usize], ours) {
                    (Some((n, _)), true) => (format!("Hit in the enemy base: {n:.0}% lost"), BAD),
                    (Some((n, _)), false) => {
                        (format!("Your base is safer: they lost {n:.0}%"), GOOD)
                    }
                    _ => default_line(),
                }
            }
            (Line::Burning, Some(own), _) if tanks.list[own.tank as usize].burning => {
                ("ON FIRE: you lose health".into(), BAD)
            }
            (Line::Countdown, ..) if field.countdown > 0.0 => {
                (format!("{:.0}", field.countdown.ceil()), ACCENT)
            }
            (Line::Watching, None, _) if field.over.is_none() => {
                let name = &field.seat(rig.watched.min(tanks.list.len() - 1)).name;
                (format!("Watching {name}. Click for the next one."), INK)
            }
            (Line::Net, ..) => (format!("{} ms", session.ping()), QUIET),
            _ => default_line(),
        };
        if text.0 != now {
            // An empty line takes no room, nor the gap after it.
            node.display = if now.is_empty() {
                Display::None
            } else {
                Display::Flex
            };
            text.0 = now;
        }
        color.set_if_neq(TextColor(paint));
    }
}

fn default_line() -> (String, Color) {
    (String::new(), INK)
}

/// Writes the totals. They stay when the tank is gone: its shells may still fly.
fn sums(
    time: Res<Time>,
    tanks: Res<Tanks>,
    mut boxes: Query<&mut Visibility, With<Totals>>,
    mut texts: Query<(&Sum, &mut Grown, &mut Text, &mut TextColor)>,
) {
    let own = tanks.own.as_ref();
    for mut visible in &mut boxes {
        visible.set_if_neq(match own {
            Some(_) => Visibility::Inherited,
            None => Visibility::Hidden,
        });
    }
    let Some(own) = own else { return };
    for (sum, mut grown, mut text, mut color) in &mut texts {
        grown.0 += time.delta_secs();
        let now = match sum {
            Sum::Damage => format!("{:.0}", own.sums.damage),
            Sum::Blocked => format!("{:.0}", own.sums.blocked),
            Sum::Kills => own.sums.kills.to_string(),
        };
        if text.0 != now {
            text.0 = now;
            grown.0 = 0.0;
        }
        let paint = if grown.0 < GLOW { ACCENT } else { INK };
        color.set_if_neq(TextColor(paint));
    }
}

/// Whether a tank still fights, as far as we know: one out of sight counts.
pub fn alive(tanks: &Tanks, i: usize) -> bool {
    tanks.list.get(i).is_some_and(|t| t.hp > 0)
}

fn bars(
    time: Res<Time>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    mut gone: Local<f32>,
    mut bars: Query<(&Bar, &mut Node, &mut BackgroundColor, &ChildOf)>,
    mut frames: Query<&mut Visibility>,
) {
    let own = tanks.own.as_ref();
    for (bar, mut node, mut color, frame) in &mut bars {
        let (share, paint) = match bar {
            Bar::Health => match own {
                Some(o) => {
                    let i = o.tank as usize;
                    let share = tanks.list[i].hp as f32 / field.tanks[i].0.stats.hp;
                    let paint = if share > 0.5 {
                        GOOD
                    } else if share > 0.25 {
                        ACCENT
                    } else {
                        BAD
                    };
                    (share, paint)
                }
                None => (0.0, GOOD),
            },
            Bar::Gone => {
                let share = own.map_or(0.0, |o| {
                    let i = o.tank as usize;
                    tanks.list[i].hp as f32 / field.tanks[i].0.stats.hp
                });
                let fall = (*gone - share) * (time.delta_secs() * 2.5).min(1.0);
                *gone = (*gone - fall).max(share);
                (*gone, INK)
            }
            Bar::Reload => own.map_or((0.0, ACCENT), |o| {
                super::ammo::main_gauge(o, &field.tanks[o.tank as usize].0)
            }),
            Bar::Capture(friend) => {
                let team = if *friend { field.team } else { 1 - field.team };
                (
                    field.capture[team as usize] / 100.0,
                    crate::world::team_color(*friend),
                )
            }
        };
        let share = share.clamp(0.0, 1.0);
        node.width = percent(share * 100.0);
        color.set_if_neq(BackgroundColor(paint));
        if let Ok(mut visible) = frames.get_mut(frame.parent()) {
            let show = share > 0.0 || matches!(bar, Bar::Reload) && own.is_some();
            visible.set_if_neq(if show {
                Visibility::Inherited
            } else {
                Visibility::Hidden
            });
        }
    }
}
