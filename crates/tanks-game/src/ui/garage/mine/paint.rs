//! The paint page: ready-made paints on the left, and on the right everything
//! that makes a look, free to change.

use std::sync::OnceLock;

use bevy::{
    color::Hsva,
    input_focus::tab_navigation::TabIndex,
    picking::hover::Hovered,
    prelude::*,
    text::EditableText,
    ui_widgets::{
        Button, Slider, SliderPrecision, SliderRange, SliderStep, SliderThumb, SliderValue,
        TrackClick, ValueChange,
    },
};
use tanks_core::{Look, Pattern, Setup};

use crate::{
    Screen,
    setups::Setups,
    ui::{
        Act, Field,
        garage::{
            Garage,
            paints::{self, GROUPS, PALETTE, PATTERNS},
        },
        theme::*,
        tips,
    },
};

type Scenes = Vec<Box<dyn Scene>>;

/// A look has a base colour and up to three more.
const COLORS: usize = 4;

pub fn plugin(app: &mut App) {
    app.init_resource::<Mixed>()
        .add_observer(slide)
        .add_systems(
            Update,
            (number, sliders, marks, blocks)
                .chain()
                .after(super::refresh)
                .run_if(super::open)
                .run_if(not(in_state(Screen::Battle))),
        );
}

/// What a button here does to the look of the tank on show.
#[derive(Clone, Debug, PartialEq)]
pub enum Change {
    /// Back to the tank's own paint.
    Own,
    /// Something to begin with.
    Begin,
    /// A ready-made paint, by its group and its place in it.
    Ready(usize, usize),
    Random,
    Copy,
    Paste,
    /// Which colour the sliders and the palette change.
    Slot(usize),
    Color([u8; 3]),
    AddColor,
    DropColor,
    Pattern(Pattern),
    Emblem(String),
}

pub fn perform(change: Change, garage: &mut Garage, setups: &mut Setups) {
    let Some(tank) = garage.viewed.clone() else {
        return;
    };
    let old = setups.of(&tank).look;
    let put = |setups: &mut Setups, look: Option<Look>| setups.change(&tank, |s| s.look = look);
    match change {
        Change::Own => put(setups, None),
        Change::Begin => put(setups, Some(old.unwrap_or_default())),
        Change::Ready(group, place) => {
            let paint = &GROUPS[group].1[place];
            put(setups, Some(paint.over(old)));
            garage.slot = 0;
        }
        Change::Random => {
            put(setups, Some(paints::random(old)));
            garage.slot = 0;
        }
        Change::Copy => garage.copied = Some((tank, old)),
        Change::Paste => {
            if let Some((_, look)) = garage.copied.clone() {
                put(setups, look);
                garage.pasted += 1;
                garage.slot = 0;
            }
        }
        Change::Slot(slot) => garage.slot = slot,
        _ => {
            let Some(mut look) = old else { return };
            let slot = garage.slot.min(look.colors.len() - 1);
            match change {
                Change::Color(color) => look.colors[slot] = color,
                Change::AddColor => garage.slot = add(&mut look),
                Change::DropColor if look.colors.len() > 1 => {
                    look.colors.remove(slot);
                    garage.slot = slot.min(look.colors.len() - 1);
                }
                Change::Pattern(pattern) => {
                    look.pattern = pattern;
                    // A pattern in the base colour alone would not be seen.
                    if pattern != Pattern::Plain && look.colors.len() == 1 {
                        garage.slot = add(&mut look);
                    }
                }
                Change::Emblem(id) => look.emblem = id,
                _ => {}
            }
            put(setups, Some(look));
        }
    }
}

/// Adds a colour that is not there yet, and tells its place.
fn add(look: &mut Look) -> usize {
    if look.colors.len() < COLORS {
        let first = if look.pattern == Pattern::Winter {
            15
        } else {
            5
        };
        let others = PALETTE.iter().map(|p| p.1);
        let new = std::iter::once(PALETTE[first].1)
            .chain(others)
            .find(|c| !look.colors.contains(c));
        look.colors.extend(new);
    }
    look.colors.len() - 1
}

/// What the right side is made from. Colours and sliders change in place, so
/// that one can go on dragging.
pub fn key(id: &str, setup: &Setup, garage: &Garage) -> String {
    let look = setup.look.as_ref();
    let colors = look.map(|l| (l.colors.len(), l.pattern == Pattern::Plain));
    let copied = garage.copied.as_ref().map(|c| &c.0);
    format!("paint{id}{colors:?}{copied:?}{}", garage.pasted)
}

/// Ids and names of the emblems there are.
fn emblems() -> &'static [(String, String)] {
    #[derive(serde::Deserialize)]
    struct Emblem {
        id: String,
        name: String,
    }
    static ALL: OnceLock<Vec<(String, String)>> = OnceLock::new();
    ALL.get_or_init(|| {
        let file = tanks_core::Assets::folder().join("emblems/index.json");
        let read = || serde_json::from_slice::<Vec<Emblem>>(&std::fs::read(&file).ok()?).ok();
        let all = read().unwrap_or_default().into_iter();
        all.map(|e| (e.id, e.name)).collect()
    })
}

/// A small button that shows a colour or a picture instead of words.
fn tile(contents: impl SceneList, change: Change, tip: &'static str, size: Vec2) -> Box<dyn Scene> {
    Box::new(bsn! {
        Button
        Hovered(false)
        TabIndex(0)
        Chosen(false)
        Weight::Usual
        tips::Tip(tip)
        template(move |_| Ok(Act::Paint(change.clone())))
        Node {
            width: px(size.x),
            height: px(size.y),
            padding: UiRect::all(px(4)),
            justify_content: JustifyContent::Center,
            align_items: AlignItems::Center,
            border_radius: BorderRadius::all(px(3)),
            flex_shrink: 0.0,
        }
        BackgroundColor(PANEL)
        Children [ {contents} ]
    })
}

fn wrapped(contents: Scenes) -> Box<dyn Scene> {
    Box::new(bsn! {
        Node {
            column_gap: px(4),
            row_gap: px(4),
            flex_wrap: FlexWrap::Wrap,
            align_items: AlignItems::Center,
            flex_shrink: 0.0,
        }
        Pickable::IGNORE
        Children [ {contents} ]
    })
}

fn heading(text: &'static str) -> Box<dyn Scene> {
    Box::new(bsn! {
        @words(text, 16.0, ACCENT)
        Node { margin: UiRect::top(px(4)) }
    })
}

/// The left side.
pub fn ready_made() -> Scenes {
    let mut all: Scenes = vec![
        Box::new(words("Ready-made paints", 20.0, ACCENT)),
        Box::new(words(
            "Click one to put it on. You can change it on the right.",
            15.0,
            QUIET,
        )),
        Box::new(small(
            "The tank's own paint",
            Act::Paint(Change::Own),
            false,
        )),
    ];
    for (g, (name, paints)) in GROUPS.iter().enumerate() {
        all.push(heading(name));
        let cards = paints.iter().enumerate();
        let cards = cards.map(|(p, paint)| -> Box<dyn Scene> {
            // The base covers the most.
            let strips = paint.colors.iter().enumerate();
            let strips = strips.map(|(i, [r, g, b])| -> Box<dyn Scene> {
                let (grow, color) = (
                    if i == 0 { 1.6f32 } else { 1.0 },
                    Color::srgb_u8(*r, *g, *b),
                );
                Box::new(bsn! {
                    Node { flex_grow: grow, flex_basis: px(0), height: percent(100) }
                    BackgroundColor(color)
                    Pickable::IGNORE
                })
            });
            let strips: Scenes = strips.collect();
            Box::new(bsn! {
                Button
                Hovered(false)
                TabIndex(0)
                Chosen(false)
                Weight::Usual
                template(move |_| Ok(Act::Paint(Change::Ready(g, p))))
                Node {
                    width: px(153),
                    padding: UiRect::all(px(5)),
                    flex_direction: FlexDirection::Column,
                    row_gap: px(3),
                    border_radius: BorderRadius::all(px(3)),
                }
                BackgroundColor(PANEL)
                Children [
                    Node { width: percent(100), height: px(18) }
                    Pickable::IGNORE
                    Children [ {strips} ]
                    --
                    @words(paint.name, 14.0, INK)
                ]
            })
        });
        all.push(wrapped(cards.collect()));
    }
    all
}

/// The right side.
pub fn controls(
    id: &str,
    setup: &Setup,
    garage: &Garage,
    name_of: impl Fn(&str) -> String,
) -> Scenes {
    let mut all: Scenes = vec![Box::new(words("Your paint", 20.0, ACCENT))];
    let mut others: Scenes = vec![
        Box::new(small("Random", Act::Paint(Change::Random), false)),
        Box::new(small("Copy this paint", Act::Paint(Change::Copy), false)),
    ];
    if let Some((tank, _)) = garage.copied.as_ref().filter(|c| c.0 != id) {
        let text = format!("Paste from {}", name_of(tank));
        others.push(Box::new(small(text, Act::Paint(Change::Paste), false)));
    }
    let Some(look) = &setup.look else {
        all.push(Box::new(words(
            "The tank wears its own paint. Click a ready-made one on the left, or mix your own.",
            15.0,
            INK,
        )));
        all.push(Box::new(bsn! {
            @button("Mix my own", Act::Paint(Change::Begin), false)
            Node { align_self: AlignSelf::FlexStart }
        }));
        all.push(wrapped(others));
        return all;
    };
    others.push(Box::new(small(
        "Back to its own paint",
        Act::Paint(Change::Own),
        false,
    )));
    all.push(wrapped(others));

    all.push(heading("Colours"));
    let mut slots: Scenes = (0..look.colors.len())
        .map(|i| {
            let block = bsn_list! {
                Block(i)
                Node { width: percent(100), height: percent(100) }
                BackgroundColor(INK)
                Pickable::IGNORE
            };
            let tip = if i == 0 {
                "The base colour. Click to change it below."
            } else {
                "A colour of the pattern. Click to change it below."
            };
            tile(block, Change::Slot(i), tip, Vec2::new(48.0, 32.0))
        })
        .collect();
    if look.colors.len() < COLORS {
        slots.push(Box::new(small("Add", Act::Paint(Change::AddColor), false)));
    }
    if look.colors.len() > 1 {
        slots.push(Box::new(small(
            "Remove",
            Act::Paint(Change::DropColor),
            false,
        )));
    }
    all.push(wrapped(slots));
    let mixers = [
        ("Hue", Knob::Hue),
        ("Strength", Knob::Strength),
        ("Brightness", Knob::Light),
    ];
    all.extend(mixers.map(|(text, knob)| slider(text, knob)));
    let palette = PALETTE.iter().map(|(name, color)| {
        let [r, g, b] = *color;
        let block = bsn_list! {
            Node { width: percent(100), height: percent(100) }
            BackgroundColor(Color::srgb_u8(r, g, b))
            Pickable::IGNORE
        };
        tile(block, Change::Color(*color), name, Vec2::new(35.0, 26.0))
    });
    all.push(wrapped(palette.collect()));

    all.push(heading("Pattern"));
    let patterns = PATTERNS
        .into_iter()
        .map(|(name, pattern)| -> Box<dyn Scene> {
            Box::new(small(name, Act::Paint(Change::Pattern(pattern)), false))
        });
    all.push(wrapped(patterns.collect()));
    if look.pattern != Pattern::Plain {
        all.push(slider("Size", Knob::Size));
    }

    all.push(heading("Condition"));
    let condition = [
        ("Wear", Knob::Wear),
        ("Dirt", Knob::Dirt),
        ("Shine", Knob::Shine),
    ];
    all.extend(condition.map(|(text, knob)| slider(text, knob)));

    all.push(heading("Number and emblem"));
    let owner = id.to_string();
    let number = look.number.clone();
    all.push(Box::new(row(bsn_list! {
        @input(Field::Number, number, 80.0)
        template(move |_| Ok(NumberOf(owner.clone())))
        --
        @words("up to four letters or digits", 14.0, QUIET)
    })));
    let none = tile(
        bsn_list! { @words("None", 13.0, INK) },
        Change::Emblem(String::new()),
        "No emblem",
        Vec2::splat(48.0),
    );
    let mut tiles = vec![none];
    for (id, name) in emblems() {
        let file = format!("emblems/{id}.png");
        let picture = bsn_list! {
            Node { width: percent(100), height: percent(100) }
            template(move |ctx| Ok(ImageNode::new(ctx.resource::<AssetServer>().load(file.clone()))))
            Pickable::IGNORE
        };
        tiles.push(tile(
            picture,
            Change::Emblem(id.clone()),
            name,
            Vec2::splat(48.0),
        ));
    }
    all.push(wrapped(tiles));
    all
}

/// The tank whose number a field holds.
#[derive(Component, Clone, Debug, Default)]
struct NumberOf(String);

/// Takes over the number as it is typed.
fn number(
    fields: Query<(&NumberOf, &EditableText), Changed<EditableText>>,
    mut setups: ResMut<Setups>,
) {
    for (NumberOf(tank), text) in &fields {
        let Some(old) = setups.of(tank).look else {
            continue;
        };
        if !text.pending_edits.is_empty() {
            continue;
        }
        let new = Look {
            number: text.value().to_string(),
            ..old.clone()
        };
        let new = new.clean();
        if new != old {
            setups.change(tank, |s| s.look = Some(new));
        }
    }
}

/// A block that shows one of the look's colours.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Block(usize);

/// What a slider changes.
#[derive(Component, Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Knob {
    #[default]
    Hue,
    Strength,
    Light,
    Size,
    Wear,
    Dirt,
    Shine,
}

/// The chosen colour as hue, strength and brightness: a grey or a black alone
/// would forget its hue.
#[derive(Resource, Default)]
struct Mixed(Hsva);

fn rgb(color: Hsva) -> [u8; 3] {
    let c = Srgba::from(color);
    [c.red, c.green, c.blue].map(|v| (v.clamp(0.0, 1.0) * 255.0).round() as u8)
}

fn hsv([r, g, b]: [u8; 3]) -> Hsva {
    Hsva::from(Srgba::rgb_u8(r, g, b))
}

impl Mixed {
    /// Follows a colour that was changed by other means.
    fn follow(&mut self, color: [u8; 3]) {
        if rgb(self.0) != color {
            self.0 = hsv(color);
        }
    }
}

impl Knob {
    fn range(self) -> (f32, f32) {
        match self {
            Self::Hue => (0.0, 360.0),
            Self::Size => (0.3, 3.0),
            _ => (0.0, 1.0),
        }
    }

    fn read(self, look: &Look, mixed: Hsva) -> f32 {
        match self {
            Self::Hue => mixed.hue,
            Self::Strength => mixed.saturation,
            Self::Light => mixed.value,
            Self::Size => look.scale,
            Self::Wear => look.wear,
            Self::Dirt => look.dirt,
            Self::Shine => look.gloss,
        }
    }

    fn text(self, value: f32) -> String {
        match self {
            Self::Hue => format!("{value:.0}°"),
            Self::Size => format!("x {value:.1}"),
            _ => format!("{:.0}%", value * 100.0),
        }
    }

    /// Which colours lie along the slider.
    fn colors(self, mixed: Hsva) -> Vec<Color> {
        let with = |f: &dyn Fn(&mut Hsva)| {
            let mut c = mixed;
            f(&mut c);
            Color::from(c)
        };
        match self {
            Self::Hue => (0..=6)
                .map(|i| Hsva::new(i as f32 * 60.0, 0.75, 0.8, 1.0).into())
                .collect(),
            Self::Strength => vec![with(&|c| c.saturation = 0.0), with(&|c| c.saturation = 1.0)],
            Self::Light => vec![with(&|c| c.value = 0.0), with(&|c| c.value = 1.0)],
            _ => Vec::new(),
        }
    }
}

#[derive(Component, Clone, Copy, Debug, Default)]
struct Thumb(Knob);

#[derive(Component, Clone, Copy, Debug, Default)]
struct Readout(Knob);

const THUMB: f32 = 8.0;

fn slider(label: &'static str, knob: Knob) -> Box<dyn Scene> {
    let (low, high) = knob.range();
    let step = (high - low) / 50.0;
    // Fine enough for the hue's degrees and the others' percents.
    let digits = if knob == Knob::Hue { 0 } else { 2 };
    Box::new(bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(8), flex_shrink: 0.0 }
        Pickable::IGNORE
        Children [
            Node { width: px(72), flex_shrink: 0.0 }
            Pickable::IGNORE
            Children [ @words(label, 15.0, INK) ]
            --
            template(move |_| Ok(knob))
            template(|_| Ok(Slider { track_click: TrackClick::Snap, ..default() }))
            // Out of range, so that it is set at once.
            template(move |_| Ok(SliderValue(-1.0)))
            template(move |_| Ok(SliderRange::new(low, high)))
            template(move |_| Ok(SliderStep(step)))
            template(move |_| Ok(SliderPrecision(digits)))
            TabIndex(0)
            Node { flex_grow: 1.0, height: px(18), border_radius: BorderRadius::all(px(3)) }
            BackgroundColor(HOLLOW)
            Children [
                Node {
                    position_type: PositionType::Absolute,
                    left: px(0),
                    right: px(THUMB),
                    top: px(0),
                    bottom: px(0),
                }
                Pickable::IGNORE
                Children [
                    SliderThumb
                    Thumb(knob)
                    Node {
                        position_type: PositionType::Absolute,
                        top: px(-2),
                        width: px(THUMB),
                        height: px(22),
                        border: UiRect::all(px(1)),
                        border_radius: BorderRadius::all(px(2)),
                    }
                    template(|_| Ok(BorderColor::all(BACK)))
                    BackgroundColor(INK)
                    Pickable::IGNORE
                ]
            ]
            --
            Node { width: px(42), flex_shrink: 0.0 }
            Pickable::IGNORE
            Children [
                @words("", 14.0, QUIET)
                Readout(knob)
            ]
        ]
    })
}

fn slide(
    change: On<ValueChange<f32>>,
    knobs: Query<&Knob>,
    garage: Res<Garage>,
    mut mixed: ResMut<Mixed>,
    mut setups: ResMut<Setups>,
) {
    let (Ok(knob), Some(tank)) = (knobs.get(change.source), &garage.viewed) else {
        return;
    };
    let Some(mut look) = setups.of(tank).look else {
        return;
    };
    let (low, high) = knob.range();
    let value = change.value.clamp(low, high);
    let slot = garage.slot.min(look.colors.len() - 1);
    mixed.follow(look.colors[slot]);
    match knob {
        Knob::Hue => mixed.0.hue = value,
        Knob::Strength => mixed.0.saturation = value,
        Knob::Light => mixed.0.value = value,
        Knob::Size => look.scale = value,
        Knob::Wear => look.wear = value,
        Knob::Dirt => look.dirt = value,
        Knob::Shine => look.gloss = value,
    }
    look.colors[slot] = rgb(mixed.0);
    setups.change(tank, |s| s.look = Some(look));
}

/// Sets the sliders to what the look says.
#[allow(clippy::too_many_arguments)]
fn sliders(
    garage: Res<Garage>,
    setups: Res<Setups>,
    mut mixed: ResMut<Mixed>,
    knobs: Query<(Entity, &Knob, &SliderValue)>,
    new: Query<(), Added<Knob>>,
    mut thumbs: Query<(&Thumb, &mut Node)>,
    mut readouts: Query<(&Readout, &mut Text)>,
    mut commands: Commands,
) {
    if !(garage.is_changed() || setups.is_changed() || !new.is_empty()) {
        return;
    }
    let look = garage.viewed.as_ref().and_then(|id| setups.of(id).look);
    let Some(look) = look else { return };
    mixed.follow(look.colors[garage.slot.min(look.colors.len() - 1)]);
    for (entity, knob, old) in &knobs {
        let value = knob.read(&look, mixed.0);
        if old.0 != value {
            commands.entity(entity).insert(SliderValue(value));
        }
        let colors = knob.colors(mixed.0);
        if !colors.is_empty() {
            let stops = colors.into_iter().map(ColorStop::auto).collect();
            let gradient = LinearGradient::to_right(stops);
            commands
                .entity(entity)
                .insert(BackgroundGradient::from(gradient));
        }
    }
    for (Thumb(knob), mut node) in &mut thumbs {
        let (low, high) = knob.range();
        node.left = percent(100.0 * (knob.read(&look, mixed.0) - low) / (high - low));
    }
    for (Readout(knob), mut text) in &mut readouts {
        let now = knob.text(knob.read(&look, mixed.0));
        if text.0 != now {
            text.0 = now;
        }
    }
}

/// Shows on the buttons what the look has.
fn marks(garage: Res<Garage>, setups: Res<Setups>, mut buttons: Query<(&Act, &mut Chosen)>) {
    let look = garage.viewed.as_ref().and_then(|id| setups.of(id).look);
    for (act, mut chosen) in &mut buttons {
        let Act::Paint(change) = act else { continue };
        let now = match (change, &look) {
            (Change::Own, look) => look.is_none(),
            (Change::Ready(g, p), Some(look)) => GROUPS[*g].1[*p].is(look),
            (Change::Slot(i), Some(look)) => *i == garage.slot.min(look.colors.len() - 1),
            (Change::Color(c), Some(look)) => {
                look.colors[garage.slot.min(look.colors.len() - 1)] == *c
            }
            (Change::Pattern(p), Some(look)) => look.pattern == *p,
            (Change::Emblem(id), Some(look)) => look.emblem == *id,
            _ => false,
        };
        if chosen.0 != now {
            chosen.0 = now;
        }
    }
}

/// Fills the blocks with the look's colours.
fn blocks(
    garage: Res<Garage>,
    setups: Res<Setups>,
    mut blocks: Query<(&Block, &mut BackgroundColor)>,
) {
    let look = garage.viewed.as_ref().and_then(|id| setups.of(id).look);
    let Some(look) = look else { return };
    for (Block(i), mut back) in &mut blocks {
        if let Some([r, g, b]) = look.colors.get(*i) {
            back.set_if_neq(BackgroundColor(Color::srgb_u8(*r, *g, *b)));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn painted() -> (Garage, Setups) {
        let garage = Garage {
            viewed: Some("a".into()),
            ..default()
        };
        (garage, Setups::default())
    }

    #[test]
    fn a_paint_is_changed_and_copied_to_another_tank() {
        let (mut garage, mut setups) = painted();
        let on = |garage: &mut Garage, setups: &mut Setups, c| perform(c, garage, setups);
        on(&mut garage, &mut setups, Change::Ready(0, 0));
        assert_eq!(setups.of("a").look.unwrap().colors.len(), 3);
        on(&mut garage, &mut setups, Change::Slot(2));
        on(&mut garage, &mut setups, Change::DropColor);
        assert_eq!(garage.slot, 1);
        on(&mut garage, &mut setups, Change::Color([1, 2, 3]));
        assert_eq!(setups.of("a").look.unwrap().colors[1], [1, 2, 3]);
        on(&mut garage, &mut setups, Change::Copy);
        garage.viewed = Some("b".into());
        on(&mut garage, &mut setups, Change::Paste);
        assert_eq!(setups.of("a").look, setups.of("b").look);
        on(&mut garage, &mut setups, Change::Own);
        assert_eq!(setups.of("b"), Setup::default());
    }

    #[test]
    fn sliders_change_the_chosen_colour() {
        let (mut garage, mut setups) = painted();
        perform(Change::Ready(0, 0), &mut garage, &mut setups);
        garage.slot = 1;
        let mut app = App::new();
        app.insert_resource(garage)
            .insert_resource(setups)
            .init_resource::<Mixed>()
            .add_observer(slide);
        for (knob, value) in [
            (Knob::Strength, 0.0f32),
            (Knob::Light, 0.4),
            (Knob::Dirt, 7.0),
        ] {
            let source = app.world_mut().spawn(knob).id();
            app.world_mut().trigger(ValueChange {
                source,
                value,
                is_final: true,
            });
        }
        let look = app.world().resource::<Setups>().of("a").look.unwrap();
        let ready = GROUPS[0].1[0].colors;
        assert_eq!(look.colors, [ready[0], [102; 3], ready[2]]);
        assert_eq!(look.dirt, 1.0);
    }

    #[test]
    fn a_pattern_brings_a_second_colour() {
        let (mut garage, mut setups) = painted();
        for change in [Change::Begin, Change::Pattern(Pattern::Winter)] {
            perform(change, &mut garage, &mut setups);
        }
        let look = setups.of("a").look.unwrap();
        assert_eq!((look.pattern, look.colors.len()), (Pattern::Winter, 2));
    }

    #[test]
    fn a_grey_keeps_its_hue_while_it_is_mixed() {
        let mut mixed = Mixed(Hsva::new(200.0, 0.0, 0.5, 1.0));
        mixed.follow([128, 128, 128]);
        assert_eq!(mixed.0.hue, 200.0);
        for color in PALETTE.map(|p| p.1) {
            assert_eq!(rgb(hsv(color)), color);
        }
    }
}
