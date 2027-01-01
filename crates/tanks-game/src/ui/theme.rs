//! Colours, sizes, and the few pieces every screen is made of.

use bevy::{
    input_focus::tab_navigation::TabIndex,
    picking::hover::Hovered,
    prelude::*,
    text::{EditableText, TextCursorStyle},
    ui::Pressed,
    ui_widgets::{Button, ControlOrientation, ScrollArea, Scrollbar, ScrollbarThumb, TextInput},
    window::PrimaryWindow,
};

use super::{Act, Field};

pub const INK: Color = Color::srgb(0.92, 0.91, 0.86);
pub const QUIET: Color = Color::srgb(0.7, 0.7, 0.64);
pub const ACCENT: Color = Color::srgb(0.93, 0.69, 0.25);
pub const GOOD: Color = Color::srgb(0.45, 0.82, 0.42);
pub const BAD: Color = Color::srgb(0.98, 0.45, 0.36);
pub const BACK: Color = Color::srgb(0.075, 0.08, 0.07);
pub const PANEL: Color = Color::srgba(0.12, 0.125, 0.11, 0.94);
/// Behind words in a battle: dark enough for them to stand out from any land.
pub const SHADE: Color = Color::srgba(0.03, 0.035, 0.03, 0.78);
/// Behind a bar, and in fields to type in.
pub const HOLLOW: Color = Color::srgb(0.045, 0.05, 0.042);
const RAISED: Color = Color::srgb(0.2, 0.21, 0.18);
const HOVERED: Color = Color::srgb(0.29, 0.3, 0.25);
const PRESSED: Color = Color::srgb(0.15, 0.155, 0.135);
const CHOSEN: Color = Color::srgb(0.36, 0.3, 0.14);
const DARK: Color = Color::srgb(0.1, 0.08, 0.03);

const HEAVY: &str = "fonts/SairaSemiCondensed-SemiBold.ttf";
const LIGHT: &str = "fonts/SairaSemiCondensed-Medium.ttf";

pub fn plugin(app: &mut App) {
    app.add_systems(
        Startup,
        |server: Res<AssetServer>, mut commands: Commands| {
            // Kept, so that no screen comes up without its letters.
            commands.insert_resource(Fonts([server.load(HEAVY), server.load(LIGHT)]));
            commands.insert_resource(Icons(ICONS.map(|name| server.load(icon_file(name)))));
        },
    )
    .add_systems(PreUpdate, fit)
    .add_systems(Update, (tint, bars, hide));
}

/// All sizes are made for a window of 1280 x 720. Larger ones get larger
/// letters, but not in full measure: there is more room then, too.
fn fit(window: Query<&Window, With<PrimaryWindow>>, mut scale: ResMut<UiScale>) {
    let Ok(window) = window.single() else { return };
    let share = (window.width() / 1280.0).min(window.height() / 720.0);
    let wanted = if share > 1.0 {
        share.powf(0.75)
    } else {
        share.max(0.5)
    };
    if (scale.0 - wanted).abs() > 0.004 {
        scale.0 = wanted;
    }
}

#[derive(Resource)]
#[allow(dead_code)]
struct Fonts([Handle<Font>; 2]);

#[derive(Resource)]
#[allow(dead_code)]
struct Icons([Handle<Image>; ICONS.len()]);

pub fn font(server: &AssetServer, size: f32) -> TextFont {
    let path = if size >= 20.0 { HEAVY } else { LIGHT };
    TextFont {
        font: server.load(path).into(),
        font_size: FontSize::Px(size),
        ..default()
    }
}

/// Words that the pointer passes through.
pub fn words(text: impl Into<String>, size: f32, color: Color) -> impl Scene {
    let text: String = text.into();
    bsn! {
        template(move |_| Ok(Text::new(text.clone())))
        template(move |ctx| Ok(font(ctx.resource::<AssetServer>(), size)))
        TextColor(color)
        Pickable::IGNORE
    }
}

/// The icons, drawn by `tools/icons.py`.
pub const ICONS: [&str; 45] = [
    "ammo",
    "ap",
    "apcr",
    "aphe",
    "blocked",
    "damage",
    "engine",
    "flame",
    "fuel",
    "gun",
    "gun-cannon",
    "gun-flame",
    "gun-mg",
    "gun-rocket",
    "he",
    "heat",
    "hesh",
    "kills",
    "mouse",
    "optics",
    "space",
    "track",
    "turret-ring",
    "wheels",
    "silver",
    "token",
    "experience",
    "medal",
    "victory",
    "defeat",
    "garage",
    "tree",
    "lock",
    "paint",
    "upgrade",
    "battles",
    "play",
    "players",
    "settings",
    "shot",
    "heart",
    "view-classic",
    "view-armour",
    "view-effective",
    "view-modules",
];

pub fn icon_file(name: &str) -> String {
    format!("icons/{name}.png")
}

/// One of the icons, which are white, in a colour.
pub fn icon(name: &'static str, size: Vec2, color: Color) -> impl Scene {
    bsn! {
        Node { width: px(size.x), height: px(size.y), flex_shrink: 0.0 }
        template(move |ctx| {
            let image = ctx.resource::<AssetServer>().load(icon_file(name));
            Ok(ImageNode::new(image).with_color(color))
        })
        Pickable::IGNORE
    }
}

/// Letters with a dark edge, for words straight on the battle.
pub fn shadow() -> TextShadow {
    TextShadow {
        offset: Vec2::splat(1.5),
        color: Color::BLACK.with_alpha(0.9),
    }
}

/// Whether a button shows the choice made.
#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Chosen(pub bool);

/// How much a button calls for attention.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Weight {
    #[default]
    Usual,
    /// The one thing most players come to a screen for.
    Main,
}

pub fn button(text: impl Into<String>, act: Act, chosen: bool) -> impl Scene {
    sized(text, act, chosen, 16.0, Vec2::new(12.0, 5.0))
}

/// A button for rows of many.
pub fn small(text: impl Into<String>, act: Act, chosen: bool) -> impl Scene {
    sized(text, act, chosen, 14.0, Vec2::new(8.0, 3.0))
}

fn sized(text: impl Into<String>, act: Act, chosen: bool, size: f32, room: Vec2) -> impl Scene {
    let text: String = text.into();
    bsn! {
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(chosen)
        Weight::Usual
        template(move |_| Ok(act.clone()))
        Node {
            padding: {UiRect::axes(px(room.x), px(room.y))},
            justify_content: JustifyContent::Center,
            align_items: AlignItems::Center,
            border_radius: BorderRadius::all(px(3)),
            flex_shrink: 0.0,
        }
        BackgroundColor(RAISED)
        Children [ @words(text, size, INK) ]
    }
}

/// The button that leads on.
pub fn main_button(text: impl Into<String>, act: Act) -> impl Scene {
    let text: String = text.into();
    bsn! {
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(false)
        Weight::Main
        template(move |_| Ok(act.clone()))
        Node {
            padding: UiRect::axes(px(28), px(9)),
            justify_content: JustifyContent::Center,
            align_items: AlignItems::Center,
            border_radius: BorderRadius::all(px(4)),
            flex_shrink: 0.0,
        }
        BackgroundColor(ACCENT)
        Children [ @words(text, 24.0, DARK) ]
    }
}

#[allow(clippy::type_complexity)]
fn tint(
    mut buttons: Query<
        (
            &Hovered,
            Has<Pressed>,
            &Chosen,
            &Weight,
            &mut BackgroundColor,
        ),
        With<Button>,
    >,
) {
    for (hovered, pressed, chosen, weight, mut back) in &mut buttons {
        let color = match (weight, pressed, hovered.0, chosen.0) {
            (Weight::Main, true, ..) => ACCENT.darker(0.12),
            (Weight::Main, _, true, _) => ACCENT.lighter(0.08),
            (Weight::Main, ..) => ACCENT,
            (_, true, ..) => PRESSED,
            (_, _, _, true) => CHOSEN,
            (_, _, true, _) => HOVERED,
            _ => RAISED,
        };
        back.set_if_neq(BackgroundColor(color));
    }
}

/// Contents that scroll with the wheel or by the bar beside them. The room
/// comes from the parent, which has to be a column.
#[derive(Component, Clone, Copy, Debug, Default)]
pub struct Rolls;

pub fn scrolls(contents: impl SceneList) -> impl Scene {
    bsn! {
        Node { flex_grow: 1.0, flex_basis: px(0), min_height: px(0) }
        Pickable::IGNORE
        Children [
            Rolls
            ScrollArea
            // Absolute, so that long contents do not stretch the panel.
            Node {
                position_type: PositionType::Absolute,
                left: px(0),
                right: px(12),
                top: px(0),
                bottom: px(0),
                flex_direction: FlexDirection::Column,
                row_gap: px(6),
                overflow: Overflow::scroll_y(),
            }
            Children [ {contents} ]
        ]
    }
}

/// Gives every scrolling part its bar.
fn bars(rolls: Query<(Entity, &ChildOf), Added<Rolls>>, mut commands: Commands) {
    for (target, parent) in &rolls {
        let bar = commands
            .spawn((
                Node {
                    position_type: PositionType::Absolute,
                    right: px(0),
                    top: px(0),
                    bottom: px(0),
                    width: px(7),
                    ..default()
                },
                Scrollbar::new(target, ControlOrientation::Vertical, 24.0),
                children![(
                    Hovered::default(),
                    BackgroundColor(HOVERED),
                    ScrollbarThumb {
                        border_radius: BorderRadius::all(px(3)),
                        border: UiRect::ZERO,
                    },
                )],
            ))
            .id();
        commands.entity(parent.parent()).add_child(bar);
    }
}

/// Hides the bars of what has nothing to scroll.
fn hide(mut bars: Query<(&Scrollbar, &mut Visibility)>, parts: Query<&ComputedNode>) {
    for (bar, mut seen) in &mut bars {
        let Ok(part) = parts.get(bar.target) else {
            continue;
        };
        let over = part.content_size() - part.size();
        let over = match bar.orientation {
            ControlOrientation::Horizontal => over.x,
            ControlOrientation::Vertical => over.y,
        };
        seen.set_if_neq(if over > 1.0 {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        });
    }
}

/// A line to type in, with what stood there before.
pub fn input(field: Field, text: String, width: f32) -> impl Scene {
    bsn! {
        TextInput
        TabIndex(0)
        template(move |_| Ok(field))
        template(move |_| {
            let mut edit = EditableText::new(&text);
            edit.max_characters = Some(120);
            edit.cursor_width = 0.1;
            Ok(edit)
        })
        template(|ctx| Ok(font(ctx.resource::<AssetServer>(), 16.0)))
        template(|_| Ok(TextCursorStyle { color: ACCENT, ..default() }))
        TextColor(INK)
        Node {
            width: px(width),
            padding: UiRect::axes(px(8), px(5)),
            border_radius: BorderRadius::all(px(3)),
        }
        BackgroundColor(HOLLOW)
    }
}

/// A titled box whose contents stand under each other.
pub fn panel(title: &str, contents: impl SceneList) -> impl Scene {
    let title = title.to_uppercase();
    bsn! {
        Node {
            flex_direction: FlexDirection::Column,
            row_gap: px(6),
            padding: UiRect::all(px(12)),
            border_radius: BorderRadius::all(px(4)),
        }
        BackgroundColor(PANEL)
        Children [ @words(title, 14.0, ACCENT) -- {contents} ]
    }
}

pub fn row(contents: impl SceneList) -> impl Scene {
    bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(8) }
        Children [ {contents} ]
    }
}

/// Puts new contents into a part of a screen, at once: queued scenes may come
/// up only after the screen has gone, and then stay.
pub fn refill(commands: &mut Commands, part: Entity, contents: impl SceneList) {
    commands.queue(move |world: &mut World| -> Result {
        if world.get_entity(part).is_err() {
            return Ok(());
        }
        world.entity_mut(part).despawn_related::<Children>();
        let made: Vec<Entity> = world
            .spawn_scene_list(contents)?
            .into_iter()
            .map(|e| e.entity())
            .collect();
        world.entity_mut(part).add_children(&made);
        Ok(())
    });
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

/// An icon and words beside it.
pub fn figure(name: &'static str, text: impl Into<String>, size: f32, color: Color) -> impl Scene {
    let text: String = text.into();
    bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(5), flex_shrink: 0.0 }
        Pickable::IGNORE
        Children [ @icon(name, Vec2::splat(size * 1.15), color) -- @words(text, size, color) ]
    }
}

/// A button with an icon before its words.
pub fn icon_button(
    name: &'static str,
    text: impl Into<String>,
    act: Act,
    chosen: bool,
) -> impl Scene {
    let text: String = text.into();
    bsn! {
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(chosen)
        Weight::Usual
        template(move |_| Ok(act.clone()))
        Node {
            padding: UiRect::axes(px(10), px(6)),
            column_gap: px(7),
            align_items: AlignItems::Center,
            border_radius: BorderRadius::all(px(3)),
            flex_shrink: 0.0,
        }
        BackgroundColor(RAISED)
        Children [ @icon(name, Vec2::splat(18.0), INK) -- @words(text, 16.0, INK) ]
    }
}

/// A scene made elsewhere, as it goes among the children of another.
pub fn one(scene: impl Scene) -> Vec<Box<dyn Scene>> {
    vec![Box::new(scene)]
}

/// `scene` if it is wanted, else nothing.
pub fn when(wanted: bool, scene: impl SceneList) -> Box<dyn SceneList> {
    if wanted {
        Box::new(scene)
    } else {
        Box::new(Vec::<Box<dyn Scene>>::new())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn all_icons_are_drawn() {
        for name in ICONS {
            let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets/");
            let file = format!("{root}{}", icon_file(name));
            assert!(std::fs::exists(&file).unwrap(), "{file}");
        }
    }
}
