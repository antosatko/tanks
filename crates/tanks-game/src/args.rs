//! Command-line options, for starting straight into a match and for tests:
//!
//! - `--host` hosts and joins, `--join <address>` joins
//! - `--name <name>`, `--tank <id>`, `--map <id>`, `--tier <1-10>`, `--now`
//! - `--team <1-15>`, `--countdown <seconds>`, `--capture <seconds>` change those rules
//! - `--all-tanks` lets every tank be played, whatever the account owns
//! - `--press <words>` presses buttons one after another, for tests
//! - `--size <width>x<height>` sizes the window, for tests
//! - `--view <x>,<z>,<up>,<yaw>,<pitch>` takes the next screenshot from there, metres above the ground and
//!   in degrees; may be repeated, one for each screenshot
//! - `--boxes` draws what stops shells and what hides tanks
//! - `--felled` shows every tree lying as it would once run over
//! - `--shots <folder> <seconds>...` saves a screenshot at each time, driving
//!   ahead in a battle, and then quits. With `--now` time starts with the battle. The window stays hidden
//!   and silent

use std::path::PathBuf;

use bevy::{
    prelude::*,
    render::view::screenshot::{Screenshot, save_to_disk},
};
use tanks_net::{ClientMsg, ServerConfig};

use crate::{Screen, account::Account, session::Session};

const HELP: &str = "Options:
  --host            host a game and join it
  --join <address>  join a server
  --name <name>     your name
  --tank <id>       pick a tank, for example t7-skoda-t-40
  --map <id>        host this map only
  --tier <1-10>     host matches of this tier
  --team <1-15>     host matches with so many tanks a side
  --countdown <s>   seconds before a hosted battle begins
  --capture <s>     seconds one tank needs to take a base
  --plain           tanks of a hosted battle drive without springs
  --time <s>        seconds after which a hosted battle is a draw, 60 at least
  --now             start the match at once
  --all-tanks       play every tank, whatever your account owns
  --press <words>   press the button with these words; may be repeated
  --size <w>x<h>    size of the window, for example 2560x1440
  --view <x>,<z>,<up>,<yaw>,<pitch>
                    look from there on the next screenshot; may be repeated
  --boxes           draw the boxes that stop shells and those that hide tanks
  --felled          show every tree as if it had been run over
  --shots <folder> <seconds>...
                    save screenshots of the battle without showing a window";

#[derive(Resource, Default, Debug)]
pub struct Args {
    pub host: bool,
    pub join: Option<String>,
    pub name: Option<String>,
    pub tank: Option<String>,
    pub map: Option<String>,
    pub tier: Option<u8>,
    pub team: Option<u8>,
    pub countdown: Option<u32>,
    pub capture: Option<u32>,
    pub time: Option<u32>,
    pub plain: bool,
    pub now: bool,
    pub all_tanks: bool,
    /// Buttons to press, one a second, by their words.
    pub press: Vec<String>,
    pub size: Option<(u32, u32)>,
    /// Where the camera stands for each screenshot: x, z, metres above ground, yaw, pitch.
    pub views: Vec<[f32; 5]>,
    pub boxes: bool,
    pub felled: bool,
    pub shots: Option<(PathBuf, Vec<f32>)>,
    /// How many screenshots are taken.
    pub taken: usize,
}

impl Args {
    pub fn read() -> Self {
        let mut args = Self::default();
        let mut words = std::env::args().skip(1).peekable();
        while let Some(word) = words.next() {
            match word.as_str() {
                "--host" => args.host = true,
                "--press" => args.press.extend(words.next()),
                "--now" => args.now = true,
                "--all-tanks" => args.all_tanks = true,
                "--join" => args.join = words.next(),
                "--name" => args.name = words.next(),
                "--tank" => args.tank = words.next(),
                "--map" => args.map = words.next(),
                "--tier" => args.tier = words.next().and_then(|t| t.parse().ok()),
                "--team" => args.team = words.next().and_then(|t| t.parse().ok()),
                "--countdown" => args.countdown = words.next().and_then(|t| t.parse().ok()),
                "--plain" => args.plain = true,
                "--time" => args.time = words.next().and_then(|t| t.parse().ok()),
                "--capture" => args.capture = words.next().and_then(|t| t.parse().ok()),
                "--size" => {
                    let size = words.next().unwrap_or_default();
                    args.size = size
                        .split_once('x')
                        .and_then(|(w, h)| Some((w.parse().ok()?, h.parse().ok()?)));
                }
                "--view" => {
                    let words = words.next().unwrap_or_default();
                    let numbers: Vec<f32> =
                        words.split(',').filter_map(|w| w.parse().ok()).collect();
                    args.views.extend(<[f32; 5]>::try_from(numbers));
                }
                "--boxes" => args.boxes = true,
                "--felled" => args.felled = true,
                "--shots" => {
                    let folder = words.next().unwrap_or_else(|| "shots".into()).into();
                    let mut times = Vec::new();
                    while let Some(t) = words.peek().and_then(|w| w.parse().ok()) {
                        times.push(t);
                        words.next();
                    }
                    args.shots = Some((folder, times));
                }
                other => {
                    if other != "--help" {
                        eprintln!("Unknown option {other}");
                    }
                    println!("{HELP}");
                    std::process::exit(i32::from(other != "--help"));
                }
            }
        }
        args
    }
}

pub fn plugin(app: &mut App) {
    app.add_systems(Startup, begin)
        .add_systems(OnEnter(Screen::Lobby), ready)
        .add_systems(Update, (shoot, bare));
}

/// Only the land is of interest in a picture from a given place.
fn bare(args: Res<Args>, mut roots: Query<&mut Visibility, (With<Node>, Without<ChildOf>)>) {
    if !args.views.is_empty() {
        for mut v in &mut roots {
            v.set_if_neq(Visibility::Hidden);
        }
    }
}

fn begin(args: Res<Args>, account: Res<Account>, mut session: ResMut<Session>) {
    let name = account.name.clone();
    if args.host {
        let mut config = ServerConfig {
            name: format!("{name}'s game"),
            ..default()
        };
        if args.shots.is_some() {
            // Leaves the usual port to a real game on this computer.
            config.port += 100;
            // Nobody drives in a test.
            config.records.clear();
        }
        config.rules.maps = args.map.clone().into_iter().collect();
        let rules = &mut config.rules;
        rules.lobby_time = 0;
        rules.tier = args.tier.unwrap_or(rules.tier);
        rules.team_size = args.team.unwrap_or(rules.team_size);
        rules.countdown = args.countdown.unwrap_or(rules.countdown);
        rules.capture_time = args.capture.unwrap_or(rules.capture_time);
        rules.time_limit = args.time.unwrap_or(rules.time_limit);
        rules.sprung = !args.plain;
        // Who asks for a special tank by name means to drive it.
        let odd = tanks_core::Assets::specials(&tanks_core::Assets::folder()).unwrap_or_default();
        config.rules.special = args.tank.as_ref().is_some_and(|t| odd.contains(t));
        config.rules = config.rules.sane();
        session.host(config, &name);
    } else if let Some(address) = &args.join {
        session.join(address, &name, "");
    }
}

fn ready(args: Res<Args>, mut session: ResMut<Session>) {
    if let Some(tank) = &args.tank {
        session.send(ClientMsg::Pick(tank.clone()));
    }
    if args.now {
        session.send(ClientMsg::Ready(true));
        session.send(ClientMsg::StartNow);
    }
}

fn shoot(
    mut args: ResMut<Args>,
    screen: Res<State<Screen>>,
    time: Res<Time>,
    mut clock: Local<f32>,
    mut commands: Commands,
    mut exit: MessageWriter<AppExit>,
) {
    let Some((folder, times)) = &args.shots else {
        return;
    };
    // With `--now` it is the battle that matters, else what comes before.
    if args.now && *clock == 0.0 && *screen.get() != Screen::Battle {
        return;
    }
    *clock += time.delta_secs();
    let Some(next) = times.get(args.taken) else {
        // Leaves the last one time to be written.
        if times.last().is_none_or(|t| *clock > t + 1.5) {
            exit.write(AppExit::Success);
        }
        return;
    };
    if *clock >= *next {
        let _ = std::fs::create_dir_all(folder);
        let path = folder.join(format!("{:02}.png", args.taken));
        commands
            .spawn(Screenshot::primary_window())
            .observe(save_to_disk(path));
        args.taken += 1;
    }
}
