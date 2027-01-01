//! The client: draws the battle, takes the player's input, and shows menus.

mod account;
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
        .add_plugins(game)
        .run();
}

/// All but the engine. It needs the resource `Args`.
fn game(app: &mut App) {
    app.insert_resource(ClearColor(world::SKY))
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
            (ui::plugin, account::plugin),
        ));
}

#[cfg(test)]
mod tests {
    use std::time::{Duration, Instant};

    use bevy::{
        render::settings::Backends,
        ui::UiGlobalTransform,
        ui_widgets::{Activate, Button},
        winit::WinitPlugin,
    };
    use tanks_core::economy::Sum;

    use super::*;
    use crate::account::Account;

    /// Everything but a window, sound and a graphics card.
    fn bare() -> App {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
        // The game looks for its files from here.
        std::env::set_current_dir(concat!(env!("CARGO_MANIFEST_DIR"), "/../..")).unwrap();
        let mut app = App::new();
        app.add_plugins(
            DefaultPlugins
                .set(RenderPlugin {
                    render_creation: RenderCreation::Automatic(Box::new(WgpuSettings {
                        backends: None::<Backends>,
                        ..default()
                    })),
                    ..default()
                })
                .set(AssetPlugin {
                    file_path: root.into(),
                    ..default()
                })
                .disable::<WinitPlugin>()
                .disable::<bevy::audio::AudioPlugin>()
                .disable::<bevy::log::LogPlugin>(),
        );
        // As for screenshots: neither the player's files nor their usual port are touched.
        app.insert_resource(args::Args {
            shots: Some(default()),
            ..default()
        });
        // What the sounds need of the plugin left out.
        app.init_resource::<GlobalVolume>()
            .init_asset::<AudioSource>();
        app.add_plugins(game);
        // Parts of the engine that draw a battle miss the graphics card.
        app.set_error_handler(|error, context| {
            let text = error.to_string();
            let missing = text.contains("Resource does not exist");
            assert!(missing, "{context}: {text}");
        });
        app.finish();
        app.cleanup();
        app
    }

    fn texts(app: &mut App) -> Vec<String> {
        let mut all = app.world_mut().query::<&Text>();
        let all = all.iter(app.world()).map(|t| t.0.clone());
        all.filter(|t| !t.is_empty()).collect()
    }

    fn until_true(app: &mut App, done: impl Fn(&mut World) -> bool) {
        let start = Instant::now();
        while !done(app.world_mut()) {
            let late = start.elapsed() > Duration::from_secs(40);
            assert!(!late, "it does not come: {:#?}", texts(app));
            app.update();
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    /// Runs until a text begins with these words.
    fn until(app: &mut App, words: &str) {
        until_true(app, |world| {
            let mut all = world.query::<&Text>();
            all.iter(world).any(|t| t.0.starts_with(words))
        });
    }

    fn says(world: &World, e: Entity, words: &str) -> bool {
        let below = world.get::<Children>(e);
        world.get::<Text>(e).is_some_and(|t| t.0 == words)
            || below.is_some_and(|c| c.iter().any(|c| says(world, c, words)))
    }

    /// Presses the newest button with these words, as that lies on top.
    fn press(app: &mut App, words: &str) {
        let world = app.world_mut();
        let mut buttons = world.query_filtered::<Entity, With<Button>>();
        let all: Vec<Entity> = buttons.iter(world).collect();
        let entity = all.into_iter().rfind(|b| says(world, *b, words));
        let entity = entity.unwrap_or_else(|| panic!("no button {words}"));
        world.trigger(Activate { entity });
        app.update();
        app.update();
    }

    /// Lets the fonts load, then finds words that stand outside the window or on others.
    fn fits(app: &mut App, page: &str) {
        for _ in 0..60 {
            app.update();
            std::thread::sleep(Duration::from_millis(5));
        }
        let world = app.world_mut();
        let mut windows = world.query::<&Window>();
        let room = windows.single(world).unwrap().size();
        // The names over tanks go where those are.
        let mut all = world.query_filtered::<(
            &Text,
            &ComputedNode,
            &UiGlobalTransform,
            &InheritedVisibility,
            Option<&ChildOf>,
        ), Without<ui::MarkerName>>();
        for (text, node, at, seen, parent) in all.iter(world) {
            // What scrolls may lie outside.
            let mut up = parent;
            let mut rolls = false;
            while let Some(p) = up {
                rolls |= world.get::<ScrollPosition>(p.parent()).is_some()
                    && world
                        .get::<bevy::ui_widgets::ScrollArea>(p.parent())
                        .is_some();
                up = world.get::<ChildOf>(p.parent());
            }
            if text.0.is_empty() || rolls || node.is_empty() || !seen.get() {
                continue;
            }
            let half = node.size() / 2.0 * node.inverse_scale_factor;
            let at = at.translation * node.inverse_scale_factor;
            let (from, to) = (at - half, at + half);
            let inside = from.min_element() >= -1.0 && to.x <= room.x + 1.0 && to.y <= room.y + 1.0;
            assert!(inside, "{page}: \"{}\" at {from} to {to} of {room}", text.0);
        }
    }

    /// From the menu through the tech tree to a tank unlocked and picked, and through a
    /// battle to its pay.
    #[test]
    fn a_tank_is_unlocked_and_a_battle_is_paid_for() {
        let mut app = bare();
        let pay = Sum {
            experience: 700,
            silver: 5_000,
        };
        let account = app.world().resource::<Account>().loose(pay);
        app.insert_resource(account);
        until(&mut app, "Ann");
        assert!(texts(&mut app).contains(&"7,000 silver · 700 experience".into()));
        fits(&mut app, "menu");

        press(&mut app, "Play against bots");
        until(&mut app, "Start the battle");
        until(&mut app, "Can be unlocked");
        assert!(texts(&mut app).contains(&"Locked".into()));
        press(&mut app, "LT vz. 35");
        until(
            &mut app,
            "Not yours yet. It costs 600 experience and 4,000 silver.",
        );

        fits(&mut app, "lobby");

        press(&mut app, "Tech tree");
        until(&mut app, "LT vz. 35: 600 experience and 4,000 silver");
        let texts_ = texts(&mut app);
        for theme in ["Raptors", "Siege", "Casemates"] {
            assert!(!texts_.iter().any(|t| t == theme));
        }
        press(&mut app, "Unlock it");
        until(&mut app, "Your tank: LT vz. 35");
        let account = app.world().resource::<Account>();
        assert!(account.owns("t2-lt-vz-35"));
        assert_eq!((account.silver(), account.experience()), (3_000, 100));

        // Each nation's page, and then back out.
        for nation in ["Germany", "Turkey", "Other nations", "Czechoslovakia"] {
            press(&mut app, nation);
            until(&mut app, "White: yours.");
            fits(&mut app, nation);
        }
        press(&mut app, "To the garage");
        press(&mut app, "My garage");
        until(&mut app, "Back to the lobby");
        fits(&mut app, "my garage");
        press(&mut app, "Back to the lobby");
        until(&mut app, "Start the battle");

        // Paid by the second, as nothing is hit.
        press(&mut app, "Start the battle");
        until_true(&mut app, |world| {
            let field = world.get_resource::<session::Battlefield>();
            field.is_some_and(|f| f.time > 5.0)
        });
        let mut session = app.world_mut().resource_mut::<session::Session>();
        session.send(tanks_net::ClientMsg::EndMatch);
        until(&mut app, "Earned: ");
        let account = app.world().resource::<Account>();
        assert!(account.experience() > 100 && account.silver() > 3_000);
        assert_eq!(account.deed("t2-lt-vz-35").unwrap().battles, 1);
        fits(&mut app, "result");
    }

    /// Starts a test battle from the tank on show, ends it, and waits for `after`.
    fn try_out(app: &mut App, tank: &str, after: &str) {
        press(app, "Test battle");
        until_true(app, |world| {
            // That of the last battle may still be there.
            let screen = world.resource::<State<Screen>>();
            let fights = *screen.get() == Screen::Battle;
            let field = world.get_resource::<session::Battlefield>();
            fights && field.is_some_and(|f| f.time > 2.0)
        });
        let field = app.world().resource::<session::Battlefield>();
        assert!(field.trial && field.start.roster.len() == 20);
        assert_eq!(field.start.rules.bot_skill, tanks_core::BotSkill::Hard);
        let seat = field.seat(field.you.unwrap());
        assert_eq!((seat.tank.as_str(), &seat.setup), (tank, &default()));
        let mut session = app.world_mut().resource_mut::<session::Session>();
        session.send(tanks_net::ClientMsg::EndMatch);
        until(app, "A test battle earns nothing.");
        fits(app, "result of a test battle");
        assert!(!texts(app).iter().any(|t| t.starts_with("Earned")));
        press(app, "Back to the garage");
        until(app, after);
        until(app, "Not yours yet.");
    }

    /// From the own garage and from the lobby, and back to where it began.
    #[test]
    fn a_tank_is_tried_out_for_nothing() {
        let mut app = bare();
        let account = app.world().resource::<Account>().loose(default());
        app.insert_resource(account);
        // What was made of the tank stays at home.
        let upgrades = vec!["rammer".to_string()];
        let mut setups = app.world_mut().resource_mut::<setups::Setups>();
        setups.change("t2-lt-vz-35", |s| s.upgrades = upgrades);
        until(&mut app, "Ann");
        press(&mut app, "My garage");
        until(&mut app, "Back to the menu");
        press(&mut app, "LT vz. 35");
        until(&mut app, "Test battle");
        fits(&mut app, "my garage");
        try_out(&mut app, "t2-lt-vz-35", "Back to the menu");

        press(&mut app, "Back to the menu");
        until(&mut app, "Play against bots");
        press(&mut app, "Play against bots");
        until(&mut app, "Start the battle");
        press(&mut app, "LT vz. 35");
        press(&mut app, "Tech tree");
        until(&mut app, "LT vz. 35: ");
        fits(&mut app, "tech tree");
        try_out(&mut app, "t2-lt-vz-35", "Start the battle");

        let account = app.world().resource::<Account>();
        assert_eq!((account.silver(), account.experience()), (2_000, 0));
        assert!(account.deed("t2-lt-vz-35").is_none() && !account.owns("t2-lt-vz-35"));
    }
}
