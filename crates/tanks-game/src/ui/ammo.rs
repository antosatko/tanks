//! The guns and shells of the own tank, bottom middle, in icons: the guns of the
//! first trigger, the shells to choose from, and each kind of gun of the second.

use bevy::prelude::*;
use tanks_core::{
    GunKind, ShellKind,
    tank::{GunStats, Tank},
};
use tanks_net::{Own, OwnGun};

use super::{hud::alive, theme::*};
use crate::{
    Screen, Step,
    controls::Wishes,
    session::{Battlefield, Session},
    tanks::Tanks,
};

/// Seconds between shots from which a gun loads each one, as an autoloader does.
const SLOW: f32 = 1.0;
/// A bar under a gun: its height, and its least width.
const BAR: Vec2 = Vec2::new(16.0, 4.0);

pub fn plugin(app: &mut App) {
    app.add_systems(
        Update,
        (make, show)
            .chain()
            .in_set(Step::Show)
            .run_if(in_state(Screen::Battle).and_then(resource_exists::<Session>)),
    );
}

/// The row, and the tank it was made for.
#[derive(Component, Clone, Debug, Default)]
pub struct Row(String);

/// What changes in it. Groups count guns that fire together, the main ones first.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Part {
    #[default]
    None,
    /// The picture of a group of guns.
    Gun(usize),
    /// The shell a group of the second trigger has in.
    Loaded(usize),
    Rounds(usize),
    /// How far one gun is with loading.
    Bar(usize),
    /// The box, picture and penetration of a shell to choose.
    Slot(usize),
    Shell(usize),
    Pen(usize),
}

pub fn row() -> impl Scene {
    bsn! {
        Node { column_gap: px(6), align_items: AlignItems::Stretch }
        template(|_| Ok(Row::default()))
        Pickable::IGNORE
    }
}

pub fn shell_icon(kind: ShellKind) -> &'static str {
    match kind {
        ShellKind::Ap => "ap",
        ShellKind::Apcr => "apcr",
        ShellKind::Heat => "heat",
        ShellKind::He => "he",
        ShellKind::Flame => "flame",
        ShellKind::Aphe => "aphe",
        ShellKind::Hesh => "hesh",
    }
}

/// The picture of a gun and how wide it is: heavier machine guns are larger.
fn gun_icon(kind: GunKind, main: bool) -> (&'static str, f32) {
    match kind {
        GunKind::Cannon => ("gun-cannon", if main { 50.0 } else { 38.0 }),
        GunKind::Rocket => ("gun-rocket", 46.0),
        GunKind::Flame => ("gun-flame", 46.0),
        GunKind::Hmg => ("gun-mg", 48.0),
        GunKind::Lmg | GunKind::Mmg => ("gun-mg", 34.0),
    }
}

/// The guns by what fires together: the main ones, then each kind of the second
/// trigger, those that matter most first.
fn groups(tank: &Tank) -> Vec<Vec<usize>> {
    let guns = &tank.shape.guns;
    let (main, others): (Vec<_>, Vec<_>) = (0..guns.len()).partition(|i| tank.is_main(*i));
    let mut kinds: Vec<Vec<usize>> = Vec::new();
    for i in others {
        let same = |k: &&mut Vec<usize>| {
            let first = &guns[k[0]];
            first.kind == guns[i].kind && first.caliber == guns[i].caliber
        };
        match kinds.iter_mut().find(same) {
            Some(kind) => kind.push(i),
            None => kinds.push(vec![i]),
        }
    }
    let rank = |kind| match kind {
        GunKind::Rocket => 0,
        GunKind::Cannon => 1,
        GunKind::Flame => 2,
        _ => 3,
    };
    kinds.sort_by(|a, b| {
        let (a, b) = (&guns[a[0]], &guns[b[0]]);
        rank(a.kind)
            .cmp(&rank(b.kind))
            .then(b.caliber.total_cmp(&a.caliber))
    });
    kinds.insert(0, main);
    kinds
}

fn part(part: Part) -> impl Scene {
    bsn! { template(move |_| Ok(part)) }
}

/// A group of guns: picture, rounds left if they are few, and a bar for each gun.
fn guns(tank: &Tank, group: usize, guns: &[usize]) -> impl Scene + use<> {
    let kind = tank.shape.guns[guns[0]].kind;
    let (name, wide) = gun_icon(kind, group == 0);
    // Machine guns have more than anyone counts.
    let few = group == 0 || matches!(kind, GunKind::Cannon | GunKind::Rocket);
    let choice = group > 0 && tank.stats.guns[guns[0]].shells.len() > 1;
    let choice = when(
        choice,
        bsn_list! { @icon("ap", Vec2::splat(16.0), INK) @part(Part::Loaded(group)) },
    );
    let rounds = when(
        few,
        bsn_list! { @words("", 18.0, INK) @part(Part::Rounds(group)) },
    );
    let bars: Vec<Box<dyn Scene>> = guns
        .iter()
        .map(|&gun| {
            Box::new(bsn! {
                Node { flex_grow: 1.0, min_width: px(BAR.x), height: px(BAR.y) }
                BackgroundColor(HOLLOW)
                Pickable::IGNORE
                Children [
                    Node { width: percent(0), height: percent(100) }
                    BackgroundColor(GOOD)
                    @part(Part::Bar(gun))
                    Pickable::IGNORE
                ]
            }) as Box<dyn Scene>
        })
        .collect();
    bsn! {
        Node {
            flex_direction: FlexDirection::Column,
            justify_content: JustifyContent::SpaceBetween,
            row_gap: px(4),
            padding: UiRect::axes(px(8), px(5)),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(SHADE)
        Pickable::IGNORE
        Children [
            Node {
                column_gap: px(6),
                flex_grow: 1.0,
                align_items: AlignItems::Center,
                justify_content: JustifyContent::Center,
            }
            Pickable::IGNORE
            Children [
                @icon(name, Vec2::new(wide, wide * 22.0 / 64.0), INK) @part(Part::Gun(group))
                --
                {choice}
                --
                {rounds}
            ]
            --
            Node { column_gap: px(3) }
            Pickable::IGNORE
            Children [ {bars} ]
        ]
    }
}

/// A shell to choose: its key, its picture and its penetration.
fn slot(i: usize, kind: ShellKind) -> impl Scene {
    bsn! {
        Node {
            column_gap: px(5),
            align_items: AlignItems::Center,
            padding: UiRect::axes(px(8), px(4)),
            border: UiRect::all(px(2)),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(SHADE)
        BorderColor::all(Color::NONE)
        @part(Part::Slot(i))
        Pickable::IGNORE
        Children [
            @words((i + 1).to_string(), 12.0, QUIET)
            --
            @icon(shell_icon(kind), Vec2::splat(24.0), INK) @part(Part::Shell(i))
            --
            @words("", 18.0, INK) @part(Part::Pen(i))
        ]
    }
}

/// Which key fires the guns that follow.
fn key(name: &'static str) -> impl Scene {
    bsn! {
        Node { align_items: AlignItems::Center, margin: UiRect::left(px(4)) }
        Pickable::IGNORE
        Children [ @icon(name, Vec2::splat(18.0), INK) ]
    }
}

/// Makes the row anew for another tank, and empties it without one.
fn make(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    mut rows: Query<(Entity, &mut Row)>,
    mut commands: Commands,
) {
    let you = field.you.filter(|i| alive(&tanks, *i));
    let tank = you.map(|i| &field.tanks[i].0);
    let id = tank.map_or("", |t| t.shape.id.as_str());
    for (entity, mut row) in &mut rows {
        if row.0 == id {
            continue;
        }
        row.0 = id.into();
        let mut parts: Vec<Box<dyn Scene>> = Vec::new();
        if let Some(tank) = tank {
            for (i, group) in groups(tank).iter().enumerate() {
                match i {
                    0 => parts.push(Box::new(key("mouse"))),
                    1 => parts.push(Box::new(key("space"))),
                    _ => {}
                }
                parts.push(Box::new(guns(tank, i, group)));
                if i == 0 {
                    for (i, s) in tank.stats.guns[0].shells.iter().enumerate() {
                        parts.push(Box::new(slot(i, s.kind)));
                    }
                }
            }
        }
        refill(&mut commands, entity, parts);
    }
}

type Shown<'a> = (
    &'a Part,
    Option<&'a mut Text>,
    Option<&'a mut TextColor>,
    Option<&'a mut ImageNode>,
    Option<&'a mut Node>,
    Option<&'a mut BackgroundColor>,
    Option<&'a mut BorderColor>,
);

fn show(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    wishes: Res<Wishes>,
    server: Res<AssetServer>,
    mut parts: Query<Shown>,
) {
    let Some(own) = &tanks.own else { return };
    let tank = &field.tanks[own.tank as usize].0;
    let groups = groups(tank);
    let chosen = wishes.input.shell as usize;
    let left = |group: usize| -> u32 {
        let guns = groups.get(group).into_iter().flatten();
        guns.filter_map(|g| own.guns.get(*g))
            .map(|g| g.ammo as u32)
            .sum()
    };
    let write = |text: Option<Mut<Text>>, now: String| {
        if let Some(mut text) = text {
            text.set_if_neq(Text(now));
        }
    };
    let tint = |image: Option<Mut<ImageNode>>, paint: Color| {
        if let Some(mut image) = image.filter(|i| i.color != paint) {
            image.color = paint;
        }
    };
    for (part, text, color, image, node, back, border) in &mut parts {
        match *part {
            Part::None => {}
            Part::Gun(group) => tint(image, if left(group) > 0 { INK } else { BAD }),
            Part::Rounds(group) => {
                let n = left(group);
                write(text, n.to_string());
                if let Some(mut color) = color {
                    color.set_if_neq(TextColor(if n > 0 { INK } else { BAD }));
                }
            }
            Part::Loaded(group) => {
                let gun = groups.get(group).and_then(|g| g.first());
                let kind = gun.and_then(|&g| {
                    let shells = &tank.stats.guns[g].shells;
                    shells.get(own.guns.get(g)?.shell as usize)
                });
                let (Some(kind), Some(mut image)) = (kind, image) else {
                    continue;
                };
                let now = server.load(icon_file(shell_icon(kind.kind)));
                if image.image != now {
                    image.image = now;
                }
            }
            Part::Bar(gun) => {
                let (Some(g), Some(stats)) = (own.guns.get(gun), tank.stats.guns.get(gun)) else {
                    continue;
                };
                let (share, paint) = gauge(g, stats);
                if let Some(mut node) = node {
                    let width = percent(share * 100.0);
                    if node.width != width {
                        node.width = width;
                    }
                }
                if let Some(mut back) = back {
                    back.set_if_neq(BackgroundColor(paint));
                }
            }
            Part::Slot(i) => {
                if let Some(mut border) = border {
                    let paint = if i == chosen { ACCENT } else { Color::NONE };
                    border.set_if_neq(BorderColor::all(paint));
                }
            }
            Part::Shell(i) => tint(image, if i == chosen { ACCENT } else { INK }),
            Part::Pen(i) => {
                if let Some(s) = tank.stats.guns[0].shells.get(i) {
                    write(text, format!("{:.0}", s.pen[0]));
                }
                if let Some(mut color) = color {
                    color.set_if_neq(TextColor(if i == chosen { ACCENT } else { INK }));
                }
            }
        }
    }
}

/// What a gun still waits for before its next shot, and the whole of that wait.
/// None if it can fire, or is in a quick burst, where there is nothing to wait for.
fn wait(gun: &OwnGun, stats: &GunStats) -> Option<(f32, f32)> {
    let gap = stats.burst_gap;
    let slow = gap >= SLOW;
    if gun.reload <= if slow { 0.05 } else { gap + 0.05 } {
        return None;
    }
    let whole = match slow {
        true if (gun.belt as u32) < stats.burst => gap,
        true => stats.reload - gap * (stats.burst - 1) as f32,
        false => stats.reload,
    };
    Some((gun.reload, whole.max(0.1)))
}

/// How full the bar of a gun is, and its colour: loading, what is left of the
/// belt, or no rounds at all.
pub fn gauge(gun: &OwnGun, stats: &GunStats) -> (f32, Color) {
    if gun.ammo == 0 {
        return (1.0, BAD);
    }
    match wait(gun, stats) {
        Some((left, whole)) => ((1.0 - left / whole).clamp(0.0, 1.0), ACCENT),
        None if stats.burst > 1 => ((gun.belt as f32 / stats.burst as f32).min(1.0), GOOD),
        None => (1.0, GOOD),
    }
}

type Gun<'a> = (&'a OwnGun, &'a GunStats);

/// The guns of the first trigger.
fn main_guns<'a>(own: &'a Own, tank: &'a Tank) -> Vec<Gun<'a>> {
    let all = own.guns.iter().zip(&tank.stats.guns).enumerate();
    all.filter(|(i, _)| tank.is_main(*i))
        .map(|(_, g)| g)
        .collect()
}

/// Of guns that take turns, the one that fires next.
fn next<'a>(guns: &[Gun<'a>]) -> Option<Gun<'a>> {
    let with = guns.iter().filter(|(g, _)| g.ammo > 0);
    with.min_by(|a, b| a.0.reload.total_cmp(&b.0.reload))
        .copied()
}

/// The bar beside the cross.
pub fn main_gauge(own: &Own, tank: &Tank) -> (f32, Color) {
    next(&main_guns(own, tank)).map_or((1.0, BAD), |(g, s)| gauge(g, s))
}

/// The words beside the cross: how long until the next shot, or how many there are
/// before the next wait. Nothing for a gun that is simply loaded.
pub fn main_state(own: &Own, tank: &Tank) -> (String, Color) {
    state(&main_guns(own, tank))
}

fn state(guns: &[Gun]) -> (String, Color) {
    let Some((gun, stats)) = next(guns) else {
        return ("No ammunition".into(), BAD);
    };
    if let Some((left, _)) = wait(gun, stats) {
        return (format!("{left:.1} s"), ACCENT);
    }
    let ready = guns
        .iter()
        .filter(|(g, s)| g.ammo > 0 && wait(g, s).is_none());
    let now: u32 = ready
        .map(|(g, s)| if s.burst > 1 { g.belt as u32 } else { 1 })
        .sum();
    let all: u32 = guns.iter().map(|(_, s)| s.burst.max(1)).sum();
    let text = if all > 1 {
        format!("{now} / {all}")
    } else {
        String::new()
    };
    (text, GOOD)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tanks_core::Assets;

    fn assets() -> Assets {
        Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap()
    }

    #[test]
    fn every_gun_is_shown_once_with_its_own_kind() {
        let assets = assets();
        for tank in &assets.tanks {
            let groups = groups(tank);
            let mut all: Vec<usize> = groups.concat();
            all.sort();
            let guns = &tank.shape.guns;
            assert_eq!(
                all,
                (0..guns.len()).collect::<Vec<_>>(),
                "{}",
                tank.shape.id
            );
            assert!(groups.len() <= 4, "{}", tank.shape.id);
            for group in groups {
                assert!(group.iter().all(|g| guns[*g].kind == guns[group[0]].kind));
            }
        }
        let shown = |id: &str| -> Vec<(GunKind, usize)> {
            let tank = assets.tank(id).unwrap();
            let kind = |g: &Vec<usize>| (tank.shape.guns[g[0]].kind, g.len());
            groups(tank).iter().map(kind).collect()
        };
        use GunKind::*;
        assert_eq!(shown("t9-bvp-78"), [(Cannon, 1), (Rocket, 1), (Lmg, 1)]);
        assert_eq!(shown("t7-holub-2x75"), [(Cannon, 2), (Rocket, 1)]);
        assert_eq!(
            shown("t4-tatra-tt-vz-35"),
            [(Cannon, 1), (Cannon, 1), (Mmg, 2)]
        );
        assert_eq!(shown("t8-cotswold"), [(Cannon, 1), (Hmg, 1), (Lmg, 2)]);
    }

    fn gun(reload: f32, ammo: u16, belt: u16) -> OwnGun {
        OwnGun {
            yaw: 0.0,
            pitch: 0.0,
            bloom: 1.0,
            reload,
            ammo,
            belt,
            shell: 0,
            spread: 0.3,
        }
    }

    #[test]
    fn twin_guns_are_told_together() {
        let assets = assets();
        let tank = assets.tank("t9-tr-23").unwrap();
        let told =
            |a: OwnGun, b: OwnGun| state(&[(&a, &tank.stats.guns[0]), (&b, &tank.stats.guns[1])]).0;
        assert_eq!(told(gun(0.0, 9, 1), gun(0.0, 9, 1)), "2 / 2");
        assert_eq!(told(gun(3.0, 9, 1), gun(0.0, 9, 1)), "1 / 2");
        assert_eq!(told(gun(3.0, 9, 1), gun(2.0, 9, 1)), "2.0 s");
        assert_eq!(told(gun(0.0, 0, 1), gun(2.0, 9, 1)), "2.0 s");
        assert_eq!(told(gun(0.0, 0, 1), gun(0.0, 0, 1)), "No ammunition");
    }

    #[test]
    fn a_bar_tells_loading_from_the_belt_and_from_empty() {
        let assets = assets();
        let single = &assets.tank("t7-skoda-t-40").unwrap().stats.guns[0];
        assert_eq!(gauge(&gun(0.0, 9, 1), single), (1.0, GOOD));
        let half = gauge(&gun(single.reload / 2.0, 9, 1), single);
        assert!((half.0 - 0.5).abs() < 0.01 && half.1 == ACCENT);
        assert_eq!(gauge(&gun(0.0, 0, 0), single), (1.0, BAD));
        let belt = &assets.tank("t7-skoda-t-40").unwrap().stats.guns[1];
        let left = gauge(&gun(0.0, 900, belt.burst as u16 / 2), belt);
        assert_eq!(left, (0.5, GOOD));
    }

    #[test]
    fn the_row_is_built_for_every_tank() {
        let mut app = App::new();
        app.add_plugins((
            MinimalPlugins,
            bevy::asset::AssetPlugin::default(),
            bevy::scene::ScenePlugin,
        ))
        .init_asset::<Image>()
        .init_asset::<Font>();
        let world = app.world_mut();
        for tank in &assets().tanks {
            let mut parts: Vec<Box<dyn Scene>> = Vec::new();
            for (i, group) in groups(tank).iter().enumerate() {
                parts.push(Box::new(guns(tank, i, group)));
            }
            let shells = &tank.stats.guns[0].shells;
            for (i, s) in shells.iter().enumerate() {
                parts.push(Box::new(slot(i, s.kind)));
            }
            world.spawn_scene_list(parts).unwrap();
            let all: Vec<Part> = world.query::<&Part>().iter(world).copied().collect();
            let count = |f: fn(&Part) -> bool| all.iter().filter(|p| f(p)).count();
            let id = &tank.shape.id;
            assert_eq!(
                count(|p| matches!(p, Part::Bar(_))),
                tank.shape.guns.len(),
                "{id}"
            );
            assert_eq!(count(|p| matches!(p, Part::Slot(_))), shells.len(), "{id}");
            assert_eq!(count(|p| matches!(p, Part::Pen(_))), shells.len(), "{id}");
            let mut pictures = world.query::<(&Part, &ImageNode, &Node)>();
            for (part, image, node) in pictures.iter(world) {
                assert!(image.image.path().is_some(), "{id} {part:?}");
                assert!(node.width != Val::Auto, "{id} {part:?}");
            }
            let made: Vec<Entity> = world
                .query_filtered::<Entity, With<Node>>()
                .iter(world)
                .collect();
            for entity in made {
                world.despawn(entity);
            }
        }
    }
}
