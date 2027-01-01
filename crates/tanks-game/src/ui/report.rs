//! What the player learns about their own battle: a card when their tank is
//! destroyed, and at the end a page with what struck it and where.

use bevy::prelude::*;
use tanks_core::{ShellKind, TankShape};
use tanks_net::{Report, Score};
use tanks_sim::{Hit, record::Blow};

use super::theme::*;
use crate::{Screen, Step, session::Battlefield};

type Scenes = Vec<Box<dyn Scene>>;

/// Seconds the card stays.
const CARD: f32 = 14.0;
/// Pixels of the picture of the tank from above.
const PICTURE: Vec2 = Vec2::new(210.0, 300.0);
/// Attackers that the page names.
const NAMED: usize = 6;

pub fn plugin(app: &mut App) {
    app.add_systems(
        Update,
        card.in_set(Step::Show).run_if(in_state(Screen::Battle)),
    );
}

#[derive(Component, Clone, Copy, Debug, Default)]
struct Card(f32);

fn card(
    time: Res<Time>,
    field: Res<Battlefield>,
    mut shown: Local<bool>,
    mut cards: Query<(Entity, &mut Card)>,
    mut commands: Commands,
) {
    for (entity, mut card) in &mut cards {
        card.0 -= time.delta_secs();
        if card.0 <= 0.0 || field.over.is_some() {
            commands.entity(entity).despawn();
        }
    }
    let died = field.report.as_ref().filter(|r| r.died.is_some());
    let Some(report) = died.filter(|_| field.over.is_none()) else {
        *shown = false;
        return;
    };
    if std::mem::replace(&mut *shown, true) {
        return;
    }
    let count = report.blows.iter().filter(|b| b.damage > 0.0).count();
    let sum = format!(
        "You lost {:.0} health to {count} {}.",
        report.taken,
        if count == 1 { "hit" } else { "hits" }
    );
    let end = end(&field, report);
    commands.spawn_scene(bsn! {
        Card(CARD)
        Node {
            position_type: PositionType::Absolute,
            width: percent(100),
            top: percent(17),
            justify_content: JustifyContent::Center,
        }
        Pickable::IGNORE
        GlobalZIndex(5)
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            Node {
                padding: UiRect::axes(px(18), px(10)),
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(3),
                max_width: px(620),
                border_radius: BorderRadius::all(px(4)),
            }
            BackgroundColor(SHADE)
            Pickable::IGNORE
            Children [
                @words("Your tank is destroyed", 24.0, BAD)
                --
                @words(end, 17.0, INK)
                --
                @words(sum, 15.0, QUIET)
            ]
        ]
    });
}

fn shell(kind: ShellKind) -> &'static str {
    match kind {
        ShellKind::Ap => "AP",
        ShellKind::Apcr => "APCR",
        ShellKind::Heat => "HEAT",
        ShellKind::He => "HE",
        ShellKind::Flame => "flame",
        ShellKind::Aphe => "APHE",
        ShellKind::Hesh => "HESH",
        #[allow(unreachable_patterns)]
        _ => "shell",
    }
}

/// The part of the tank a shell came upon, by the way it flew.
fn side(shape: &TankShape, blow: &Blow) -> String {
    let ring = shape.turrets.iter().find(|t| t.parent < 0);
    let part = if ring.is_some_and(|t| blow.at.y > t.pos.y + 0.05) {
        "turret"
    } else {
        "hull"
    };
    let way = blow.way.normalize_or_zero();
    let side = match () {
        _ if way.y < -0.8 => "roof",
        _ if way.z > 0.75 => "front",
        _ if way.z < -0.75 => "rear",
        _ if way.x > 0.0 => "left side",
        _ => "right side",
    };
    format!("{side} of the {part}")
}

fn who(field: &Battlefield, i: u8) -> String {
    let i = i as usize;
    format!("{} ({})", field.tanks[i].0.shape.name, field.seat(i).name)
}

/// How it was destroyed, in one sentence.
fn end(field: &Battlefield, report: &Report) -> String {
    let Some(you) = field.you else {
        return String::new();
    };
    let shape = &field.tanks[you].0.shape;
    match (report.blows.iter().rfind(|b| b.fatal), report.killer) {
        (Some(b), _) if b.kind == ShellKind::Flame => {
            format!("Burnt down by {}, from {:.0} m.", who(field, b.by), b.far)
        }
        (Some(b), _) => format!(
            "Destroyed by {}: {:.0} mm {} into the {}, from {:.0} m.",
            who(field, b.by),
            b.caliber,
            shell(b.kind),
            side(shape, b),
            b.far
        ),
        (None, Some(by)) if by as usize != you => {
            format!(
                "Lost to a fire or a collision that {} caused.",
                who(field, by)
            )
        }
        _ => "Lost without an enemy's doing.".into(),
    }
}

/// The page about the player's own battle.
pub fn page(field: &Battlefield, scores: &[Score]) -> Scenes {
    let (Some(you), Some(report)) = (field.you, &field.report) else {
        return vec![Box::new(words("You only watched.", 17.0, INK))];
    };
    let shape = &field.tanks[you].0.shape;
    let own = &scores[you];
    let share = |part: u32, of: u32| match of {
        0 => String::new(),
        _ => format!(" ({:.0}%)", 100.0 * part as f32 / of as f32),
    };
    let rows = [
        ("Damage done", format!("{:.0}", own.damage)),
        ("Destroyed", own.kills.to_string()),
        ("Shots", report.shots.to_string()),
        (
            "Hits",
            format!("{}{}", report.hits, share(report.hits, report.shots)),
        ),
        (
            "Went through",
            format!("{}{}", report.pierced, share(report.pierced, report.hits)),
        ),
        ("Damage by your spotting", format!("{:.0}", own.spotted)),
        ("Blocked by your armour", format!("{:.0}", own.blocked)),
        ("Health lost", format!("{:.0}", report.taken)),
    ];
    let mut numbers: Scenes = vec![Box::new(words("In numbers", 20.0, ACCENT))];
    for (name, value) in rows {
        numbers.push(Box::new(bsn! {
            Node { column_gap: px(8) }
            Children [
                Node { width: px(170), flex_shrink: 0.0 }
                Children [ @words(name, 15.0, QUIET) ]
                --
                @words(value, 15.0, INK)
            ]
        }));
    }
    let mut foes: Scenes = vec![Box::new(words("Who hit you", 20.0, ACCENT))];
    let mut by: Vec<(u8, u32, u32, f32)> = Vec::new();
    for b in &report.blows {
        let at = by.iter().position(|e| e.0 == b.by).unwrap_or_else(|| {
            by.push((b.by, 0, 0, 0.0));
            by.len() - 1
        });
        let sum = &mut by[at];
        sum.1 += 1;
        sum.2 += u32::from(b.hit == Hit::Pierced);
        sum.3 += b.damage;
    }
    by.sort_by(|a, b| b.3.total_cmp(&a.3));
    if by.is_empty() {
        foes.push(Box::new(words("Nobody.", 15.0, INK)));
    }
    for (i, count, through, damage) in by.into_iter().take(NAMED) {
        foes.push(Box::new(words(who(field, i), 15.0, INK)));
        let hits = if count == 1 { "hit" } else { "hits" };
        let line = format!("{count} {hits}, {through} through, {damage:.0} damage");
        foes.push(Box::new(words(line, 14.0, QUIET)));
    }
    let picture = vec![picture(shape, report)];
    let column = || Node {
        flex_direction: FlexDirection::Column,
        row_gap: px(3),
        width: px(270),
        ..default()
    };
    let mut all: Scenes = Vec::new();
    if report.died.is_some() {
        all.push(Box::new(words(end(field, report), 16.0, INK)));
    }
    all.push(Box::new(bsn! {
        Node { column_gap: px(26) }
        Pickable::IGNORE
        Children [
            Node { flex_direction: FlexDirection::Column, align_items: AlignItems::Center, row_gap: px(4) }
            Children [
                {picture}
                --
                Node { column_gap: px(12) }
                Children [
                    @words("went through", 14.0, BAD)
                    --
                    @words("stopped", 14.0, GOOD)
                    --
                    @words("the last", 14.0, ACCENT)
                ]
            ]
            --
            template(move |_| Ok(column()))
            Children [ {foes} ]
            --
            template(move |_| Ok(column()))
            Children [ {numbers} ]
        ]
    }));
    all
}

/// The tank from above, its front up, with where each shell came from and struck.
fn picture(shape: &TankShape, report: &Report) -> Box<dyn Scene> {
    let (long, wide) = (
        shape.tracks.length.max(2.0) * 1.12,
        shape.tracks.gauge + shape.tracks.width,
    );
    // Shells strike beyond the hull, too: at the gun and at what sticks out.
    let scale = ((PICTURE.y - 90.0) / long).min((PICTURE.x - 90.0) / wide);
    let middle = (shape.bounds.max.z + shape.bounds.min.z.max(-long)) / 2.0;
    let place = |x: f32, z: f32| PICTURE / 2.0 + Vec2::new(x, z - middle) * scale;
    let block = |at: Vec2, size: Vec2, color: Color, round: f32| -> Box<dyn Scene> {
        Box::new(bsn! {
            Node {
                position_type: PositionType::Absolute,
                left: px(at.x - size.x / 2.0),
                top: px(at.y - size.y / 2.0),
                width: px(size.x),
                height: px(size.y),
                border_radius: BorderRadius::all(px(round)),
            }
            BackgroundColor(color)
            Pickable::IGNORE
        })
    };
    let center = place(0.0, middle);
    let belt = Vec2::new(shape.tracks.width, long) * scale;
    let off = Vec2::X * shape.tracks.gauge / 2.0 * scale;
    let steel = Color::srgb(0.3, 0.32, 0.27);
    let mut all: Scenes = vec![
        block(center - off, belt, Color::srgb(0.17, 0.175, 0.16), 3.0),
        block(center + off, belt, Color::srgb(0.17, 0.175, 0.16), 3.0),
        block(
            center,
            Vec2::new((wide - shape.tracks.width) * scale, long * scale * 0.96),
            steel,
            4.0,
        ),
    ];
    for turret in shape.turrets.iter().filter(|t| t.parent < 0) {
        let at = place(turret.pos.x, turret.pos.z);
        let size = Vec2::splat(wide * 0.52 * scale);
        all.push(block(at, size, Color::srgb(0.41, 0.43, 0.36), size.x / 2.0));
        let gun = Vec2::new(4.0, size.y * 0.8);
        all.push(block(
            at - Vec2::Y * size.y * 0.8,
            gun,
            Color::srgb(0.41, 0.43, 0.36),
            1.0,
        ));
    }
    for b in &report.blows {
        let at = place(b.at.x, b.at.z).clamp(Vec2::splat(6.0), PICTURE - 6.0);
        let way = Vec2::new(b.way.x, b.way.z).normalize_or(Vec2::Y);
        let color = match (b.fatal, b.hit) {
            (true, _) => ACCENT,
            (_, Hit::Pierced) => BAD,
            _ => GOOD,
        };
        let (reach, dot) = if b.fatal {
            (40.0, 12.0)
        } else if b.caliber < 20.0 {
            (0.0, 5.0)
        } else {
            (26.0, 8.0)
        };
        // Turned about its middle.
        let mid = at - way * reach / 2.0;
        let turn = way.to_angle();
        let pale = color.with_alpha(0.6);
        all.push(Box::new(bsn! {
            Node {
                position_type: PositionType::Absolute,
                left: px(mid.x - reach / 2.0),
                top: px(mid.y - 1.0),
                width: px(reach),
                height: px(2),
            }
            template(move |_| Ok(UiTransform::from_rotation(Rot2::radians(turn))))
            BackgroundColor(pale)
            Pickable::IGNORE
        }));
        all.push(block(at, Vec2::splat(dot), color, dot / 2.0));
    }
    let size = PICTURE;
    Box::new(bsn! {
        Node {
            width: px(size.x),
            height: px(size.y),
            border_radius: BorderRadius::all(px(4)),
            overflow: Overflow::clip(),
        }
        BackgroundColor(HOLLOW)
        Children [ {all} ]
    })
}
