//! The help: keys, how a battle goes, and the game's words. It lies over the
//! garage or a battle.

use bevy::prelude::*;

use super::{Act, theme::*, tips};
use crate::{Screen, controls::Paused};

pub fn plugin(app: &mut App) {
    app.init_resource::<Help>()
        .add_systems(Update, (close, show).chain());
}

/// Whether the help is open.
#[derive(Resource, Default)]
pub struct Help(pub bool);

#[derive(Component, Clone, Copy, Debug, Default)]
struct Page;

pub const KEYS: [(&str, &str); 11] = [
    ("W A S D", "drive"),
    ("Mouse", "look and aim"),
    ("Left button", "fire the gun"),
    ("Space", "machine guns, second guns"),
    ("Shift, wheel", "gun sight, and zoom"),
    ("1 2 3", "choose the shell"),
    ("R", "reload a magazine"),
    ("Right button", "keep the turret still"),
    ("Tab", "names and health of all"),
    ("H", "short hints on or off"),
    ("Esc", "menu"),
];

const BATTLE: [&str; 11] = [
    "Two teams, one life each. You win by destroying all enemies, or by standing in their base until it is taken. A hit on you takes away what you had captured.",
    "Look at a target with the cross. The turret follows, and the ring shows where the shot will land. Wait until it has shrunk.",
    "The ring's colour is your chance to pierce: green good, yellow even, red poor.",
    "If a shell bounces, aim at a flatter or thinner place: the sides and the rear are weaker than the front.",
    "\"Blocked\" means that something nearer stops the shell. Move, or aim higher.",
    "While you load, go back behind cover. Turn your front to the enemy, not your side.",
    "Ramming hurts both tanks: the faster you meet, the more, and the lighter tank suffers most. Hit with your front, into a side.",
    "Stand still to be hard to see. Leafy bushes hide what is behind them, better the darker they are: pale, green, dark with red berries. Grass, fences and tree trunks hide nothing.",
    "Bushes you can see through are close to you. They hide you until you fire; one 15 m or more ahead hides you even then.",
    "On the map, the white circle is how far you see, the yellow one how close enemies must come to see you in the open.",
    "Damage, kills, spotting and blocked shells bring silver for you and experience for the tank, and half as much again if you win. A tank's experience opens places for upgrades, its paint, the next tank and marks on the gun; silver buys tanks. Hard medals bring tokens for battles in special tanks.",
];

const WORDS: [&str; 9] = [
    tips::TIER,
    tips::PIERCE,
    tips::AP,
    tips::APCR,
    tips::HEAT,
    tips::HE,
    tips::APHE,
    tips::HESH,
    tips::VIEW,
];

/// `Esc` closes it; in a battle, going back to driving does.
fn close(
    keys: Res<ButtonInput<KeyCode>>,
    screen: Res<State<Screen>>,
    paused: Res<Paused>,
    mut help: ResMut<Help>,
) {
    let fighting = *screen.get() == Screen::Battle && !paused.0;
    if help.0 && (keys.just_pressed(KeyCode::Escape) || fighting) {
        help.0 = false;
    }
}

pub fn keys(size: f32, wide: f32) -> Vec<Box<dyn Scene>> {
    KEYS.into_iter()
        .map(|(key, what)| -> Box<dyn Scene> {
            Box::new(bsn! {
                Node { column_gap: px(8) }
                Pickable::IGNORE
                Children [
                    Node { width: px(wide), flex_shrink: 0.0 }
                    Pickable::IGNORE
                    Children [ @words(key, size, ACCENT) ]
                    --
                    @words(what, size, INK)
                ]
            })
        })
        .collect()
}

fn show(help: Res<Help>, pages: Query<Entity, With<Page>>, mut commands: Commands) {
    if !help.is_changed() || help.0 != pages.is_empty() {
        return;
    }
    if !help.0 {
        for page in &pages {
            commands.entity(page).despawn();
        }
        return;
    }
    let lines = |lines: &[&'static str]| -> Vec<Box<dyn Scene>> {
        lines
            .iter()
            .map(|l| Box::new(words(*l, 15.0, INK)) as Box<dyn Scene>)
            .collect()
    };
    let (battle, terms) = (lines(&BATTLE), lines(&WORDS));
    let keys = keys(16.0, 104.0);
    commands.spawn_scene(bsn! {
        Page
        Node {
            position_type: PositionType::Absolute,
            width: percent(100),
            height: percent(100),
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            justify_content: JustifyContent::Center,
            row_gap: px(16),
        }
        GlobalZIndex(50)
        BackgroundColor(BACK)
        Children [
            @words("How to play", 34.0, ACCENT)
            --
            Node { column_gap: px(16), align_items: AlignItems::Stretch }
            Children [
                @panel("Keys", bsn_list! { {keys} })
                Node { width: px(330) }
                --
                @panel("In a battle", bsn_list! { {battle} })
                Node { width: px(420) }
                --
                @panel("Words", bsn_list! { {terms} })
                Node { width: px(400) }
            ]
            --
            @main_button("Got it", Act::Help(false))
        ]
    });
}
