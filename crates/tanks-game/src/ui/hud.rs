//! The HUD's figures: gun, shells, health and modules, what the player has done,
//! clock and bases.

use bevy::prelude::*;
use tanks_core::{
    GunKind, ModuleKind, ShellKind,
    tank::{GunStats, Tank},
};
use tanks_net::OwnGun;
use tanks_sim::vehicle::Shape;

use super::{garage::detail::shell, strikes::Bases, theme::*};
use crate::{
    Screen, Step,
    aim::Aim,
    camera::Rig,
    session::{Battlefield, Session},
    tanks::{Tanks, modules},
};

/// Rounds of the main gun a tank can choose from, at most.
const SHELLS: usize = 3;

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        (lines, bars, panels, sums)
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
    Second,
    Shell(usize),
    /// What a shell is good for.
    Use(usize),
    Module(usize),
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
struct Own;

/// The box of a shell to choose.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Slot(usize);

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
        Node { flex_direction: FlexDirection::Column, align_items: AlignItems::Center, flex_grow: 1.0, flex_basis: px(0) }
        Pickable::IGNORE
        Children [
            @words("0", 24.0, INK)
            template(move |_| Ok(which))
            Grown(GLOW)
            --
            @words(name, 13.0, QUIET)
        ]
    }
}

fn slot(i: usize) -> impl Scene {
    bsn! {
        Slot(i)
        Node {
            width: px(158),
            padding: UiRect::axes(px(9), px(4)),
            flex_direction: FlexDirection::Column,
            border: UiRect::all(px(2)),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(SHADE)
        BorderColor::all(Color::NONE)
        Pickable::IGNORE
        Children [ @line(Line::Shell(i), 18.0) -- @line(Line::Use(i), 13.0) ]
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
    let shells: Vec<Box<dyn Scene>> = (0..SHELLS)
        .map(|i| Box::new(slot(i)) as Box<dyn Scene>)
        .collect();
    let modules: Vec<Box<dyn Scene>> = (0..ModuleKind::ALL.len())
        .map(|i| Box::new(line(Line::Module(i), 15.0)) as Box<dyn Scene>)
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
                Own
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
                    {modules}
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
            // Shells, bottom middle.
            Node {
                position_type: PositionType::Absolute,
                bottom: px(16),
                left: percent(50),
                width: px(500),
                margin: UiRect { left: px(-250) },
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(6),
            }
            Pickable::IGNORE
            Children [
                @line(Line::Watching, 20.0)
                --
                Node { column_gap: px(8) }
                Pickable::IGNORE
                Children [ {shells} ]
                --
                @line(Line::Second, 16.0)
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

/// What the tank cannot do without a part.
fn lost(kind: ModuleKind, wheeled: bool) -> &'static str {
    match kind {
        ModuleKind::TrackL | ModuleKind::TrackR if wheeled => ": you crawl",
        ModuleKind::Engine | ModuleKind::TrackL | ModuleKind::TrackR => ": cannot drive",
        ModuleKind::TurretRing => ": turret stuck",
        ModuleKind::Gun => ": cannot fire",
        ModuleKind::Optics => ": you see half as far",
        ModuleKind::Ammo | ModuleKind::Fuel => "",
    }
}

fn good_for(kind: ShellKind) -> &'static str {
    match kind {
        ShellKind::Ap => "the usual shell",
        ShellKind::Apcr => "pierces more, hurts less",
        ShellKind::Heat => "pierces most, not skirts",
        ShellKind::He => "for thin armour",
        ShellKind::Flame => "75 m, sets on fire",
    }
}

/// Shows the boxes that have something in them, and which shell is chosen.
#[allow(clippy::type_complexity)]
fn panels(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    wishes: Res<crate::controls::Wishes>,
    mut own: Query<&mut Node, (With<Own>, Without<Slot>)>,
    mut slots: Query<(&Slot, &mut Node, &mut BorderColor)>,
) {
    let you = field.you.filter(|i| alive(&tanks, *i));
    let shells = you.map_or(0, |i| field.tanks[i].0.stats.guns[0].shells.len());
    let show = |node: &mut Mut<Node>, on: bool| {
        let display = if on { Display::Flex } else { Display::None };
        if node.display != display {
            node.display = display;
        }
    };
    for mut node in &mut own {
        show(&mut node, you.is_some());
    }
    for (Slot(i), mut node, mut border) in &mut slots {
        show(&mut node, *i < shells);
        let chosen = wishes.input.shell as usize == *i;
        border.set_if_neq(BorderColor::all(if chosen { ACCENT } else { Color::NONE }));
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
    let states = own.map(|o| modules(&field, o)).unwrap_or_default();
    for (line, mut text, mut color, mut node) in &mut lines {
        let (now, paint) = match (*line, own, def) {
            (Line::Name, Some(_), Some(def)) => (def.shape.name.clone(), INK),
            (Line::Health, Some(own), Some(def)) => {
                let t = &tanks.list[own.tank as usize];
                (format!("{} / {:.0} HP", t.hp, def.stats.hp), INK)
            }
            (Line::Speed, Some(own), _) => (format!("{:.0} km/h", own.speed.abs() * 3.6), INK),
            (Line::Reload, Some(own), _) => match own.guns.first() {
                Some(g) if g.ammo == 0 => ("No ammunition".into(), BAD),
                Some(g) => load(g, def.map(|d| &d.stats.guns[0])),
                None => default_line(),
            },
            (Line::Second, Some(own), Some(def)) if own.guns.len() > 1 => {
                // Guns of the main one's calibre fire along with it.
                let main = def.shape.guns[0].caliber;
                let others = || {
                    def.shape
                        .guns
                        .iter()
                        .zip(&own.guns)
                        .filter(|(g, _)| g.caliber != main)
                };
                let rounds: u32 = others().map(|(_, g)| g.ammo as u32).sum();
                let biggest = others().map(|(g, _)| g.caliber).fold(0.0, f32::max);
                let rockets = others().any(|(g, _)| g.kind == GunKind::Rocket);
                // Which shell it has in, if there is a choice.
                let guns = def.shape.guns.iter().zip(&own.guns).zip(&def.stats.guns);
                let kind = guns
                    .filter(|((g, _), s)| g.caliber == biggest && s.shells.len() > 1)
                    .find_map(|((_, own), s)| s.shells.get(own.shell as usize))
                    .map_or(String::new(), |s| format!(" {}", shell(s.kind)));
                let what = if rockets {
                    "rockets".into()
                } else {
                    format!("{biggest:.0} mm{kind}")
                };
                if biggest > 0.0 {
                    // The one that will fire first speaks for all.
                    let guns = def.stats.guns.iter().zip(&own.guns).zip(&def.shape.guns);
                    let first = guns
                        .filter(|((_, g), shape)| shape.caliber != main && g.ammo > 0)
                        .min_by(|a, b| a.0.1.reload.total_cmp(&b.0.1.reload));
                    let (state, paint) = first.map_or(("empty".into(), BAD), |((stats, g), _)| {
                        load(g, Some(stats))
                    });
                    (format!("Space: {what}  {state}  ({rounds} left)"), paint)
                } else {
                    default_line()
                }
            }
            (Line::Shell(i), Some(own), Some(def)) => match def.stats.guns[0].shells.get(i) {
                Some(s) => {
                    let chosen = wishes.input.shell as usize == i;
                    let ammo = own.guns.first().map_or(0, |g| g.ammo);
                    let left = if chosen {
                        format!("  x{ammo}")
                    } else {
                        String::new()
                    };
                    let text = format!("{}  {} {:.0} mm{left}", i + 1, shell(s.kind), s.pen[0]);
                    (text, if chosen { ACCENT } else { INK })
                }
                None => default_line(),
            },
            (Line::Use(i), Some(_), Some(def)) => match def.stats.guns[0].shells.get(i) {
                Some(s) => (good_for(s.kind).into(), QUIET),
                None => default_line(),
            },
            // Only what is not well is worth the player's eyes.
            (Line::Module(i), Some(_), def) => match states.get(i) {
                Some((kind, Shape::Damaged)) => {
                    (format!("{} damaged", module(*kind, wheels(def))), ACCENT)
                }
                Some((kind, Shape::Broken)) => (
                    format!(
                        "{} broken{}",
                        module(*kind, wheels(def)),
                        lost(*kind, wheels(def))
                    ),
                    BAD,
                ),
                _ => default_line(),
            },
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

/// Seconds between shots from which a gun loads each one, as an autoloader does.
const SLOW: f32 = 1.0;

/// Whether a gun is loaded, how much of its belt is left, or how long it takes.
fn load(gun: &OwnGun, stats: Option<&GunStats>) -> (String, Color) {
    let (burst, gap) = stats.map_or((1, 0.0), |s| (s.burst, s.burst_gap));
    if gap >= SLOW && gun.reload > 0.05 && gun.belt < burst as u16 {
        (
            format!("{} / {burst}, next in {:.1} s", gun.belt, gun.reload),
            ACCENT,
        )
    } else if gun.reload > gap + 0.05 || gap >= SLOW && gun.reload > 0.05 {
        (format!("loading {:.1} s", gun.reload), ACCENT)
    } else if burst > 1 {
        (format!("{} / {burst}", gun.belt), GOOD)
    } else {
        ("Loaded".into(), GOOD)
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
            Bar::Reload => match own.and_then(|o| Some((o.tank, o.guns.first()?))) {
                Some((i, g)) => {
                    let stats = &field.tanks[i as usize].0.stats.guns[0];
                    let gap = stats.burst_gap;
                    let left = (g.belt as u32) < stats.burst;
                    let (wait, whole) = match gap >= SLOW {
                        true if left => (g.reload, gap),
                        true => (g.reload, stats.reload - gap * (stats.burst - 1) as f32),
                        // In a quick burst there is nothing to wait for.
                        false if g.reload <= gap + 0.05 => (0.0, stats.reload),
                        false => (g.reload, stats.reload),
                    };
                    (1.0 - wait / whole.max(0.1), ACCENT)
                }
                None => (0.0, ACCENT),
            },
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
