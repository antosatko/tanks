//! The client: draws the battle, takes the player's input, and shows menus.

mod aim;
mod args;
mod camera;
mod controls;
mod deeds;
mod effects;
mod land;
mod mine;
mod mips;
mod mood;
mod pace;
mod paint;
pub(crate) mod preferences;
mod session;
mod setups;
mod sounds;
mod tanks;
mod ui;
mod world;

use std::num::NonZeroU32;

use bevy::{
    prelude::*,
    render::{
        RenderPlugin,
        settings::{InstanceFlags, RenderCreation, WgpuSettings},
    },
    window::{PresentMode, PrimaryWindow, WindowResolution},
};
use tanks_sim::RATE;

/// Which screen the game is on.
#[derive(States, Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub enum Screen {
    #[default]
    Menu,
    /// Connected, choosing a tank for the next match.
    Lobby,
    Battle,
}

/// The order things happen in within a frame.
#[derive(SystemSet, Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Step {
    /// Packets in, input read.
    Read,
    /// Tanks and shells placed.
    Place,
    /// The camera follows, and the aim is taken through it.
    Look,
    /// The interface shows the result.
    Show,
}

/// Whether the window is to fill the screen: not in tests, nor at a size asked for.
fn in_front(args: Res<args::Args>) -> bool {
    args.shots.is_none() && args.size.is_none()
}

/// Maximizes the window at the start and brings it before all others, also when
/// it was started from a terminal.
fn come_forward(mut window: Single<&mut Window, With<PrimaryWindow>>, mut frame: Local<u32>) {
    match *frame {
        0 => window.set_maximized(true),
        // Only a change of this asks the system for the focus.
        5 => window.focused = false,
        6 => window.focused = true,
        7.. => return,
        _ => {}
    }
    *frame += 1;
}

pub fn run() {
    let args = args::Args::read();
    let assets = tanks_core::Assets::folder();
    let folder = std::path::absolute(&assets).unwrap_or(assets);
    // A test's picture has the size asked for, whatever the screen's scale.
    let resolution = match args.size {
        Some((w, h)) => WindowResolution::new(w, h).with_scale_factor_override(1.0),
        None => WindowResolution::default(),
    };
    App::new()
        .add_plugins(
            DefaultPlugins
                .set(WindowPlugin {
                    primary_window: Some(Window {
                        title: "Tanks".into(),
                        resolution,
                        // A test must not get in the way of whoever uses the computer.
                        visible: args.shots.is_none(),
                        focused: args.shots.is_none(),
                        // Always the newest picture, without tearing: waiting for the
                        // screen would show it two or three pictures late.
                        present_mode: PresentMode::Mailbox,
                        desired_maximum_frame_latency: NonZeroU32::new(1),
                        ..default()
                    }),
                    ..default()
                })
                .set(RenderPlugin {
                    // A development build would have the graphics driver check
                    // each call, which makes a frame five times as long.
                    render_creation: RenderCreation::Automatic(Box::new(WgpuSettings {
                        instance_flags: InstanceFlags::empty().with_env(),
                        ..default()
                    })),
                    ..default()
                })
                .set(AssetPlugin {
                    file_path: folder.to_string_lossy().into_owned(),
                    ..default()
                }),
        )
        .add_systems(Update, come_forward.run_if(in_front))
        .insert_resource(args)
        .insert_resource(ClearColor(world::SKY))
        .insert_resource(Time::<Fixed>::from_hz(RATE as f64))
        .init_state::<Screen>()
        .configure_sets(
            Update,
            (Step::Read, Step::Place, Step::Look, Step::Show).chain(),
        )
        .add_plugins((
            args::plugin,
            session::plugin,
            deeds::plugin,
            controls::plugin,
            mips::plugin,
            pace::plugin,
            land::plugin,
            world::plugin,
            paint::plugin,
            tanks::plugin,
            camera::plugin,
            aim::plugin,
            effects::plugin,
            sounds::plugin,
            ui::plugin,
        ))
        .run();
}
