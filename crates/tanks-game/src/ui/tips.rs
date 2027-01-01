//! Notes that come up beside the pointer, and what the game's words mean.

use bevy::{picking::hover::Hovered, prelude::*, window::PrimaryWindow};

use super::theme::*;

pub const MARKS: &str = "For the damage in your last 20 battles with this tank, against its own health. Three marks are hard to get.";
pub const SILVER: &str = "Silver: battles bring it, for damage, kills, spotting, blocked shells and victory. It buys tanks.";
pub const TOKENS: &str =
    "Experimental tokens: hard medals bring them. Each battle in a special tank costs some.";
pub const TRIAL: &str =
    "10 against 10 with hard bots, in this tank as it was built. It costs and earns nothing.";
pub const HEALTH: &str = "Health (HP): how much damage the tank takes before it is destroyed.";
pub const ARMOUR: &str = "Armour in front, in millimetres of steel as a shell from straight ahead meets it. \
    A slanted plate counts as thicker.";
pub const FIREPOWER: &str = "Firepower: damage in one shot and damage per minute, taken together.";
pub const SPEED: &str = "Top speed on firm, level ground.";
pub const VIEW: &str = "View range: how far this tank discovers enemies in the open. Your whole team \
    sees what one of you sees.";
pub const HIDING: &str = "Hiding: how much closer than its view range an enemy must come to discover this tank \
    standing in the open. Driving and above all firing make it easier to see.";
pub const PIERCE: &str = "Penetration: the thickness of armour the shell goes through, at 100 m. It falls \
    with distance and varies by up to 20% from shot to shot.";
pub const AP: &str = "AP, armour piercing: the usual shell. Turns a little towards sloped plates.";
pub const APCR: &str = "APCR: a hard core. Faster and pierces more, but does less damage and is worse \
    against slopes.";
pub const HEAT: &str = "HEAT, a shaped charge: pierces much, and just as much far away. Skirts and tracks \
    set it off too early.";
pub const HE: &str = "HE, high explosive: hardly pierces, but bursts on whatever it hits and hurts what is \
    near. Armour it cannot pierce still lets part of the damage through, however thick.";
pub const APHE: &str = "APHE, armour piercing with a filling: pierces less than AP and is worse against slopes, but \
    does more damage. Where it does not get through it bursts outside, like HE.";
pub const HESH: &str = "HESH, a squash head: pierces more than HE, skirts hardly hinder it, and it hurts most of all \
    where it does not get through. Once through, it does less than HE.";
pub const FLAME: &str = "Flame: reaches only 75 m. Slopes do not matter to it, thick armour lets little \
    through, and it can set a tank on fire.";
pub const TIER: &str =
    "Tier, I to X: how advanced a tank is. Tanks meet others of about the same tier.";
pub const SPECIAL: &str = "Special tanks: weird and unbelievable ones. Each battle in one costs experimental \
    tokens, and a match with others takes them only where its rules allow.";
pub const LIGHT: &str = "Light tank: fast, sees far, thin armour.";
pub const MEDIUM: &str = "Medium tank: a bit of everything.";
pub const HEAVY: &str = "Heavy tank: thick armour, slow.";
pub const TD: &str = "Tank destroyer: a strong gun, often without a turret.";
pub const SPG: &str = "Self-propelled gun (artillery): large, slow shells that burst.";

/// A note for whoever points here. The entity needs [`Hovered`] as well.
#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Tip(pub &'static str);

/// Words with a note behind them, marked by a question mark.
pub fn term(text: impl Into<String>, size: f32, color: Color, tip: &'static str) -> impl Scene {
    let text: String = text.into();
    bsn! {
        Tip(tip)
        Hovered(false)
        Node { column_gap: px(4), align_items: AlignItems::Center }
        Children [
            @words(text, size, color)
            --
            @words("?", size - 3.0, ACCENT.with_alpha(0.8))
        ]
    }
}

pub fn plugin(app: &mut App) {
    app.add_systems(Update, show);
}

/// Shown as if the pointer were there, for tests.
#[derive(Component)]
pub struct Pinned;

#[derive(Component)]
struct Note;

const WIDTH: f32 = 270.0;

/// Only when the pointer comes or goes is there anything to do.
#[allow(clippy::type_complexity, clippy::too_many_arguments)]
fn show(
    changed: Query<(), (With<Tip>, Or<(Changed<Hovered>, Added<Pinned>)>)>,
    mut gone: RemovedComponents<Tip>,
    tips: Query<(
        &Tip,
        &Hovered,
        Has<Pinned>,
        &bevy::ui::UiGlobalTransform,
        &ComputedNode,
    )>,
    notes: Query<Entity, With<Note>>,
    window: Query<&Window, With<PrimaryWindow>>,
    scale: Res<UiScale>,
    server: Res<AssetServer>,
    mut commands: Commands,
) {
    if changed.is_empty() && gone.read().count() == 0 {
        return;
    }
    for note in &notes {
        commands.entity(note).despawn();
    }
    let Some((tip, _, _, place, node)) = tips.iter().find(|(_, h, pinned, ..)| h.0 || *pinned)
    else {
        return;
    };
    let Ok(window) = window.single() else { return };
    // Under what it explains, or above it near the lower edge.
    let shrink = node.inverse_scale_factor;
    let (middle, half) = (place.translation * shrink, node.size() * shrink / 2.0);
    let size = window.size() / scale.0;
    let left = (middle.x - half.x).min(size.x - WIDTH - 8.0).max(8.0);
    let below = middle.y + half.y + 5.0;
    let (top, bottom) = if below < size.y - 110.0 {
        (px(below), auto())
    } else {
        (auto(), px(size.y - middle.y + half.y + 5.0))
    };
    commands.spawn((
        Note,
        Node {
            position_type: PositionType::Absolute,
            left: px(left),
            top,
            bottom,
            width: px(WIDTH),
            padding: UiRect::all(px(9)),
            border: UiRect::all(px(1)),
            border_radius: BorderRadius::all(px(4)),
            ..default()
        },
        BackgroundColor(Color::srgb(0.05, 0.055, 0.045)),
        BorderColor::all(ACCENT.with_alpha(0.6)),
        GlobalZIndex(100),
        Pickable::IGNORE,
        children![(
            Text::new(tip.0.to_string()),
            font(&server, 15.0),
            TextColor(INK),
            Pickable::IGNORE,
        )],
    ));
}
