//! The client: draws the battle, takes the player's input, and shows menus.

mod account;
mod aim;
mod args;
mod camera;
mod controls;
mod deeds;
mod effects;
mod history;
mod land;
mod mine;
mod mips;
mod mood;
mod pace;
mod paint;
pub(crate) mod preferences;
mod rings;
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
            (paint::plugin, rings::plugin),
            tanks::plugin,
            camera::plugin,
            aim::plugin,
            effects::plugin,
            sounds::plugin,
            (ui::plugin, account::plugin, history::plugin),
        ));
}

#[cfg(test)]
pub(crate) mod tests {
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
    pub fn bare() -> App {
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

    pub fn until_true(app: &mut App, done: impl Fn(&mut World) -> bool) {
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
        until_true(app, |world| {
            let mut buttons = world.query_filtered::<Entity, With<Button>>();
            let all: Vec<Entity> = buttons.iter(world).collect();
            all.into_iter().any(|b| says(world, b, words))
        });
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
                rolls |= world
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

    fn page(app: &mut App, button: &str, words: &str) {
        press(app, button);
        until(app, words);
        fits(app, button);
    }

    fn fights(app: &mut App, seconds: f32) {
        until_true(app, |world| {
            // That of the last battle may still be there.
            let screen = world.resource::<State<Screen>>();
            let fights = *screen.get() == Screen::Battle;
            let field = world.get_resource::<session::Battlefield>();
            fights && field.is_some_and(|f| f.time > seconds)
        });
    }

    fn end(app: &mut App) {
        let mut session = app.world_mut().resource_mut::<session::Session>();
        session.send(tanks_net::ClientMsg::EndMatch);
        until(app, "To the garage");
        fits(app, "result");
    }

    /// From the garage through every page to a tank bought, and through a battle to
    /// its summary.
    #[test]
    fn a_tank_is_bought_and_a_battle_is_paid_for() {
        let mut app = bare();
        let pay = Sum {
            experience: 700,
            silver: 5_000,
        };
        let first = "t1-tancik-vz-33";
        let account = app.world().resource::<Account>().loose(pay, first, 0);
        app.insert_resource(account);
        // The garage is there at once, with a tank of the player's.
        until(&mut app, "Battle");
        assert_eq!(*app.world().resource::<State<Screen>>().get(), Screen::Menu);
        assert!(texts(&mut app).contains(&"7,000".into()));
        fits(&mut app, "garage");
        // The milestones are told in experience.
        let course = app.world().resource::<Account>().progress(first);
        let all = texts(&mut app);
        for (share, _) in tanks_core::economy::MILESTONES {
            assert!(
                all.contains(&account::number(course.at(share))),
                "{share}: {all:?}"
            );
        }

        page(&mut app, "Medals", "0 earned, 0 of 10 kinds.");
        page(&mut app, "Battles", "No battles yet");
        page(&mut app, "Play", "You need to change nothing here.");
        page(&mut app, "Ann", "Kept on this computer");
        press(&mut app, "Garage");
        page(&mut app, "Upgrades 0/0", "This tank has no place");
        press(&mut app, "Garage");
        page(&mut app, "Paint", "Paint is still closed");
        press(&mut app, "Garage");

        press(&mut app, "Yours");
        press(&mut app, "LT vz. 35");
        // Another tank leads to it than the one on show has experience for.
        until(&mut app, "Not yours yet. It costs 4,000 silver");
        fits(&mut app, "garage with a tank to buy");
        press(&mut app, "Tech tree");
        until(&mut app, "LT vz. 35: 4,000 silver");
        press(&mut app, "Buy it");
        let account = app.world().resource::<Account>();
        assert!(account.owns("t2-lt-vz-35"));
        assert_eq!(account.silver(), 3_000);
        assert_eq!(account.progress(first).experience, 700);
        for nation in ["Germany", "Turkey", "Other nations", "Czechoslovakia"] {
            page(&mut app, nation, "White: yours.");
        }
        press(&mut app, "Garage");

        // Paid by the second, as nothing is hit.
        press(&mut app, "Battle");
        fights(&mut app, 5.0);
        end(&mut app);
        press(&mut app, "To the garage");
        until(&mut app, "EARNED");
        fits(&mut app, "summary");
        let account = app.world().resource::<Account>();
        assert!(account.progress("t2-lt-vz-35").experience > 0 && account.silver() > 3_000);
        assert_eq!(account.deed("t2-lt-vz-35").unwrap().battles, 1);
        assert_eq!(account.progress(first).experience, 700);
        page(&mut app, "Shots", "Your shots (");
        press(&mut app, "Garage");
        until(&mut app, "Battle");
    }

    /// A shot is shown on the tank it struck, standing as it did.
    #[test]
    fn a_shot_is_seen_again() {
        use tanks_core::ShellKind;
        use tanks_sim::{
            Hit,
            record::{Shot, Strike},
        };

        let mut app = bare();
        let account = app
            .world()
            .resource::<Account>()
            .loose(default(), "t1-tks", 0);
        app.insert_resource(account);
        until(&mut app, "Battle");
        let shot = Shot {
            shell: 1,
            time: 65.0,
            by: 0,
            kind: ShellKind::Ap,
            caliber: 75.0,
            target: Some(1),
            hit: Some(Hit::Pierced),
            damage: 160.0,
            splash: 0.0,
            fatal: false,
            pen: 120.0,
            armor: 84.0,
            far: 150.0,
            modules: vec![tanks_core::ModuleKind::Engine],
            strike: Some(Strike {
                at: Vec3::new(0.3, 1.2, -2.0),
                way: Vec3::Z,
                turrets: vec![0.6],
                guns: vec![(0.0, 0.1)],
            }),
        };
        let miss = Shot {
            target: None,
            hit: Some(Hit::Ground),
            damage: 0.0,
            strike: None,
            modules: Vec::new(),
            ..shot.clone()
        };
        let back = Shot {
            by: 1,
            target: Some(0),
            hit: Some(Hit::Bounced),
            damage: 0.0,
            ..shot.clone()
        };
        let seat = |name: &str, team, tank: &str| history::Seat {
            name: name.into(),
            team,
            tank: tank.into(),
            upgrades: Vec::new(),
        };
        let past = history::Past {
            map: "fields".into(),
            winner: Some(0),
            why: "All enemies are destroyed.".into(),
            trial: false,
            seconds: 300.0,
            you: 0,
            team: 0,
            seats: vec![
                seat("Ann", 0, "t7-skoda-t-40"),
                seat("Bot", 1, "t5-skoda-t-17"),
            ],
            scores: Vec::new(),
            report: tanks_net::Report {
                shells: vec![miss, shot, back],
                ..default()
            },
            latest: deeds::Latest {
                medals: deeds::Medal::ALL.to_vec(),
                experience: 300,
                tokens: 14,
                after: 1_300,
                before: 1_000,
                whole: 1_000,
                ..default()
            },
        };
        app.world_mut()
            .resource_mut::<history::History>()
            .add("Ann", past);
        page(&mut app, "Battles", "Victory");
        press(&mut app, "Shots");
        // The first that struck something.
        until(&mut app, "Went through");
        until(&mut app, "engine");
        until(&mut app, "front of the");
        fits(&mut app, "shots");
        let struck = |app: &App| {
            let stage = app.world().resource::<ui::Stage>();
            stage.struck.as_ref().map(|s| (s.tank.clone(), s.pierced))
        };
        assert_eq!(struck(&app), Some(("t5-skoda-t-17".into(), true)));
        press(&mut app, "Shots at you (1)");
        until(&mut app, "Bounced off");
        assert_eq!(struck(&app), Some(("t7-skoda-t-40".into(), false)));
        press(&mut app, "Your shots (2)");
        press(&mut app, "Missed");
        until(&mut app, "There is nothing to show");
        assert_eq!(struck(&app), None);
    }

    /// Battles in a special tank take tokens, each time.
    #[test]
    fn a_special_tank_is_paid_in_tokens() {
        let mut app = bare();
        let account = app.world().resource::<Account>();
        let account = account.loose(default(), "t1-tks", 3);
        app.insert_resource(account);
        until(&mut app, "Battle");
        let files = app.world().resource::<session::Session>().files.clone();
        let tank = files.unwrap().tank("t8-cihla").unwrap().shape.name.clone();
        press(&mut app, &tank);
        until(&mut app, "2 tokens a battle");
        press(&mut app, "Battle");
        fights(&mut app, 1.0);
        assert_eq!(app.world().resource::<Account>().tokens(), 1);
        end(&mut app);
        press(&mut app, "To the garage");
        until(&mut app, "-2 tokens for this special tank");
        press(&mut app, "Garage");
        until(&mut app, "Hard medals bring tokens.");
        assert!(!texts(&mut app).contains(&"Battle".into()));
    }

    /// In a match with others the garage opens at once, while the server still shows
    /// the result.
    #[test]
    fn a_match_with_others_comes_back_to_the_garage() {
        let mut app = bare();
        let account = app
            .world()
            .resource::<Account>()
            .loose(default(), "t1-tks", 0);
        app.insert_resource(account);
        until(&mut app, "Battle");
        press(&mut app, "Play");
        press(&mut app, "Host a game");
        until(&mut app, "Others join at");
        fits(&mut app, "match");
        press(&mut app, "Garage");
        until(&mut app, "Next: ");
        fits(&mut app, "garage in a match");
        press(&mut app, "Start now");
        fights(&mut app, 1.0);
        end(&mut app);
        press(&mut app, "To the garage");
        until(&mut app, "EARNED");
        assert_eq!(
            *app.world().resource::<State<Screen>>().get(),
            Screen::Lobby
        );
        press(&mut app, "Garage");
        until(&mut app, "I am ready");
    }

    #[test]
    fn a_tank_is_tried_out_for_nothing() {
        let mut app = bare();
        let account = app
            .world()
            .resource::<Account>()
            .loose(default(), "t1-tks", 0);
        app.insert_resource(account);
        // What was made of the tank stays at home.
        let upgrades = vec!["rammer".to_string()];
        let mut setups = app.world_mut().resource_mut::<setups::Setups>();
        setups.change("t2-lt-vz-35", |s| s.upgrades = upgrades);
        until(&mut app, "Battle");
        press(&mut app, "Yours");
        press(&mut app, "LT vz. 35");
        until(&mut app, "Test battle");
        press(&mut app, "Test battle");
        fights(&mut app, 2.0);
        let field = app.world().resource::<session::Battlefield>();
        assert!(field.trial && field.start.roster.len() == 20);
        assert_eq!(field.start.rules.bot_skill, tanks_core::BotSkill::Hard);
        let seat = field.seat(field.you.unwrap());
        assert_eq!(
            (seat.tank.as_str(), &seat.setup),
            ("t2-lt-vz-35", &default())
        );
        end(&mut app);
        press(&mut app, "To the garage");
        until(&mut app, "A test battle earns nothing.");
        fits(&mut app, "summary of a test battle");
        press(&mut app, "Garage");
        until(&mut app, "Not yours yet.");
        let account = app.world().resource::<Account>();
        assert_eq!(account.silver(), 2_000);
        assert!(account.deed("t2-lt-vz-35").is_none() && !account.owns("t2-lt-vz-35"));
    }
}
