//! What the keys and the mouse do in a battle.

use bevy::{
    input::{
        InputSystems,
        mouse::{AccumulatedMouseMotion, AccumulatedMouseScroll},
    },
    prelude::*,
    window::{CursorGrabMode, CursorOptions, PrimaryWindow},
};
use tanks_sim::Input;

use crate::{
    Screen, Step,
    aim::Aim,
    args::Args,
    mine::Mine,
    preferences::Saved,
    session::{Battlefield, Happened, Session},
};

pub fn plugin(app: &mut App) {
    app.init_resource::<Wishes>()
        .init_resource::<Paused>()
        .add_systems(
            OnEnter(Screen::Battle),
            |mut w: ResMut<Wishes>, mut p: ResMut<Paused>| {
                *w = default();
                p.0 = false;
            },
        )
        .add_systems(OnExit(Screen::Battle), free_cursor)
        .add_systems(
            Update,
            grab_cursor
                .in_set(Step::Read)
                .run_if(in_state(Screen::Battle)),
        )
        // Before the fixed step, which would else send the last frame's keys.
        .add_systems(
            PreUpdate,
            read.after(InputSystems).run_if(in_state(Screen::Battle)),
        )
        .add_systems(FixedUpdate, send.run_if(in_state(Screen::Battle)));
}

/// What the player wants right now, gathered every frame.
#[derive(Resource, Default)]
pub struct Wishes {
    pub input: Input,
    /// Triggers pulled and `R` pressed since the last step, however briefly.
    clicked: [bool; 3],
    /// Mouse motion and wheel turns of this frame, for the camera.
    pub look: Vec2,
    pub wheel: f32,
    pub sniper: bool,
    /// Held to see everyone's name and the full lists.
    pub details: bool,
}

/// Whether the in-battle menu is open: the pointer is free and the tank idles.
#[derive(Resource, Default, PartialEq)]
pub struct Paused(pub bool);

fn read(
    keys: Res<ButtonInput<KeyCode>>,
    buttons: Res<ButtonInput<MouseButton>>,
    motion: Res<AccumulatedMouseMotion>,
    scroll: Res<AccumulatedMouseScroll>,
    args: Res<Args>,
    saved: Res<Saved>,
    time: Res<Time>,
    mut paused: ResMut<Paused>,
    mut wishes: ResMut<Wishes>,
) {
    if keys.just_pressed(KeyCode::Escape) {
        paused.0 = !paused.0;
    }
    let shell = wishes.input.shell;
    if paused.0 {
        wishes.input = Input {
            aim: wishes.input.aim,
            shell,
            hold: true,
            ..default()
        };
        (wishes.look, wishes.wheel) = (Vec2::ZERO, 0.0);
        return;
    }
    let axis = |plus: [KeyCode; 2], minus: [KeyCode; 2]| {
        keys.any_pressed(plus) as i32 as f32 - keys.any_pressed(minus) as i32 as f32
    };
    let input = &mut wishes.input;
    input.throttle = axis(
        [KeyCode::KeyW, KeyCode::ArrowUp],
        [KeyCode::KeyS, KeyCode::ArrowDown],
    );
    let turn = axis(
        [KeyCode::KeyA, KeyCode::ArrowLeft],
        [KeyCode::KeyD, KeyCode::ArrowRight],
    );
    // Backwards, the tank goes where the keys say, like a car.
    input.turn = if input.throttle < 0.0 { -turn } else { turn };
    input.fire = buttons.pressed(MouseButton::Left);
    input.fire_second = keys.pressed(KeyCode::Space);
    input.hold = buttons.pressed(MouseButton::Right);
    for (i, key) in [KeyCode::Digit1, KeyCode::Digit2, KeyCode::Digit3]
        .into_iter()
        .enumerate()
    {
        if keys.just_pressed(key) {
            input.shell = i as u8;
        }
    }
    if args.shots.is_some() {
        // Weaves about, to try the prediction.
        let t = time.elapsed_secs();
        input.throttle = 1.0;
        input.turn = (t * 0.7).sin().signum() * f32::from((t * 0.45).sin() > 0.0);
        if (t % 8.0 > 4.0) != wishes.sniper {
            wishes.sniper = !wishes.sniper;
        }
        let input = &mut wishes.input;
        (input.fire, input.fire_second) = (true, true);
        wishes.look = Vec2::new((t * 0.5).sin() * 6.0, 0.0);
        return;
    }
    wishes.clicked[0] |= buttons.just_pressed(MouseButton::Left);
    wishes.clicked[1] |= keys.just_pressed(KeyCode::Space);
    wishes.clicked[2] |= keys.just_pressed(KeyCode::KeyR);
    wishes.look = motion.delta * saved.sensitivity();
    if saved.invert_look {
        wishes.look.y = -wishes.look.y;
    }
    wishes.wheel = scroll.delta.y;
    if keys.just_pressed(KeyCode::ShiftLeft) {
        wishes.sniper = !wishes.sniper;
    }
    wishes.details = keys.pressed(KeyCode::Tab);
}

/// Sends the input 30 times a second and drives the own tank ahead by it.
fn send(
    mut wishes: ResMut<Wishes>,
    aim: Res<Aim>,
    field: Option<Res<Battlefield>>,
    mut mine: ResMut<Mine>,
    mut session: ResMut<Session>,
    mut happened: MessageWriter<Happened>,
) {
    let Some(field) = field else { return };
    if field.you.is_none() {
        return;
    }
    wishes.input.aim = aim.point;
    let shells = field
        .you
        .map_or(1, |i| field.tanks[i].0.stats.guns[0].shells.len());
    wishes.input.shell = wishes.input.shell.min(shells as u8 - 1);
    let [first, second, reload] = std::mem::take(&mut wishes.clicked);
    let mut input = wishes.input;
    input.fire |= first;
    input.fire_second |= second;
    input.reload = reload;
    let (shots, messages) = mine.predict(input, &field);
    session.bypass_change_detection().send_inputs(&messages);
    happened.write_batch(shots.into_iter().map(Happened));
}

/// Holds the pointer while the player drives. The system forgets the hold when
/// another window comes to the front, so it is taken anew a few times a second.
fn grab_cursor(
    time: Res<Time<Real>>,
    paused: Res<Paused>,
    field: Option<Res<Battlefield>>,
    args: Res<Args>,
    mut since: Local<f32>,
    window: Single<(&Window, &mut CursorOptions), With<PrimaryWindow>>,
) {
    let (window, mut cursor) = window.into_inner();
    let over = field.is_none_or(|f| f.over.is_some());
    let free = paused.0 || over || args.shots.is_some() || !window.focused;
    set_cursor(&mut cursor, free);
    *since += time.delta_secs();
    if !free && *since > 0.25 {
        *since = 0.0;
        cursor.set_changed();
    }
}

fn free_cursor(mut cursor: Single<&mut CursorOptions, With<PrimaryWindow>>) {
    set_cursor(&mut cursor, true);
}

fn set_cursor(cursor: &mut Mut<CursorOptions>, free: bool) {
    // Confined and hidden, it stays in the middle of the window. `Locked` would
    // pin it wherever it is, even outside.
    let mode = if free {
        CursorGrabMode::None
    } else {
        CursorGrabMode::Confined
    };
    if cursor.visible != free || cursor.grab_mode != mode {
        cursor.visible = free;
        cursor.grab_mode = mode;
    }
}
