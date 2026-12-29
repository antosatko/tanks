//! Presses the buttons named on the command line, one a second, for tests.
//! `Esc` opens the battle menu or goes back, `key:Tab`, `key:PageDown` press keys, `find:<words>` types into the search and
//! `tip:<words>` points at a term.

use bevy::{
    input::{
        ButtonState, InputSystems,
        keyboard::{Key, KeyboardInput, NativeKey},
    },
    prelude::*,
    ui_widgets::Activate,
    window::PrimaryWindow,
};

use super::{
    Act, Typed,
    tips::{Pinned, Tip},
};
use crate::{Screen, args::Args, controls::Paused};

pub fn plugin(app: &mut App) {
    app.add_systems(PreUpdate, press.before(InputSystems));
}

#[allow(clippy::too_many_arguments)]
fn press(
    args: Res<Args>,
    time: Res<Time>,
    screen: Res<State<Screen>>,
    mut done: Local<(usize, f32)>,
    buttons: Query<Entity, With<Act>>,
    terms: Query<Entity, With<Tip>>,
    texts: Query<&Text>,
    children: Query<&Children>,
    mut typed: ResMut<Typed>,
    mut paused: ResMut<Paused>,
    window: Single<Entity, With<PrimaryWindow>>,
    mut keys: MessageWriter<KeyboardInput>,
    mut commands: Commands,
) {
    let Some(words) = args.press.get(done.0) else {
        return;
    };
    if time.elapsed_secs() < done.1 + 1.0 {
        return;
    }
    let says = |e: Entity, words: &str| {
        children
            .iter_descendants(e)
            .any(|t| texts.get(t).is_ok_and(|t| t.0 == words))
    };
    let key = match words.as_str() {
        "Esc" if *screen.get() != Screen::Battle => Some(KeyCode::Escape),
        "key:Tab" => Some(KeyCode::Tab),
        "key:Enter" => Some(KeyCode::Enter),
        "key:Right" => Some(KeyCode::ArrowRight),
        "key:PageDown" => Some(KeyCode::PageDown),
        _ => None,
    };
    let found = if let Some(key_code) = key {
        // As if from the keyboard, down and up again.
        for state in [ButtonState::Pressed, ButtonState::Released] {
            keys.write(KeyboardInput {
                key_code,
                logical_key: Key::Unidentified(NativeKey::Unidentified),
                state,
                text: None,
                repeat: false,
                window: *window,
            });
        }
        true
    } else if words == "Esc" {
        paused.0 = *screen.get() == Screen::Battle;
        paused.0
    } else if let Some(name) = words.strip_prefix("find:") {
        typed.search = name.into();
        true
    } else if let Some(term) = words.strip_prefix("tip:") {
        let at = terms.iter().find(|e| says(*e, term));
        if let Some(e) = at {
            commands.entity(e).insert(Pinned);
        }
        at.is_some()
    } else {
        let at = buttons.iter().find(|e| says(*e, words));
        at.map(|entity| commands.trigger(Activate { entity }))
            .is_some()
    };
    if found {
        *done = (done.0 + 1, time.elapsed_secs());
    }
}
