//! The connection to a server, and what it has told us.

use std::sync::Arc;

use bevy::prelude::*;
use tanks_core::{Assets as GameFiles, MapDef, Setup, Tank};
use tanks_net::{
    Client, ClientMsg, Host, InputMsg, LobbyState, MatchStart, Report, Score, Seat, ServerConfig,
    ServerMsg, Snapshot, client::Received,
};
use tanks_sim::{Event, Ground, Winner, armor::Armor};

use crate::{Screen, Step, account::Account, mine::Mine, setups::Setups};

pub fn plugin(app: &mut App) {
    let files = GameFiles::load(GameFiles::folder());
    app.insert_resource(match files {
        Ok(files) => Session {
            files: Some(files),
            ..default()
        },
        Err(e) => Session {
            notice: Some(format!("The game's files are broken. {e}")),
            ..default()
        },
    })
    .add_message::<Happened>()
    .add_message::<Confirmed>()
    .add_message::<Arrived>()
    .add_systems(Update, (receive, enter_battle).chain().in_set(Step::Read))
    .add_systems(PostUpdate, (tell_setup, flush).chain());
}

/// An event of the battle, for effects, sounds and the HUD.
#[derive(Message, Clone, Copy)]
pub struct Happened(pub Event);

/// The server's word on a shot already shown under another number.
#[derive(Message, Clone, Copy)]
pub struct Confirmed {
    pub shown: u32,
    pub shell: u32,
    pub pos: Vec3,
    pub vel: Vec3,
}

#[derive(Message, Clone)]
pub struct Arrived(pub Snapshot);

/// Everything about the current connection.
#[derive(Resource, Default)]
pub struct Session {
    pub files: Option<GameFiles>,
    client: Option<Client>,
    /// Dropped after the client, so that it says goodbye first.
    host: Option<Host>,
    /// Shown in the menu: why the last connection ended.
    pub notice: Option<String>,
    pub admin: bool,
    /// A test battle, which earns nothing.
    pub trial: bool,
    pub server: String,
    /// Our name, which the server may have changed to a free one.
    pub name: String,
    pub lobby: Option<LobbyState>,
    pub chat: Vec<(String, String)>,
    pending: Option<Box<MatchStart>>,
    /// The tank picked, and the setup the server knows for it.
    picked: Option<(String, Option<Setup>)>,
}

/// The battle being played. Exists only in [`Screen::Battle`].
#[derive(Resource)]
pub struct Battlefield {
    pub ground: Arc<Ground>,
    pub start: MatchStart,
    /// The tank and its armour in each seat.
    pub tanks: Vec<(Arc<Tank>, Arc<Armor>)>,
    pub you: Option<usize>,
    /// A test battle, which earns nothing.
    pub trial: bool,
    pub team: u8,
    pub countdown: f32,
    pub time: f32,
    pub capture: [f32; 2],
    pub over: Option<(Winner, Vec<Score>)>,
    /// About the own tank, once it is destroyed or all is over.
    pub report: Option<Box<Report>>,
}

impl Battlefield {
    pub fn seat(&self, i: usize) -> &Seat {
        &self.start.roster[i]
    }
}

impl Session {
    pub fn host(&mut self, config: ServerConfig, name: &str) {
        self.leave();
        let Some(files) = self.files.clone() else {
            return;
        };
        let address = format!("127.0.0.1:{}", config.port);
        let (password, trial) = (config.password.clone(), config.trial);
        match Host::start(config, files) {
            Ok(host) => {
                self.host = Some(host);
                self.trial = trial;
                self.join_kept(&address, name, &password);
            }
            Err(why) => self.notice = Some(why),
        }
    }

    pub fn join(&mut self, address: &str, name: &str, password: &str) {
        self.leave();
        self.join_kept(address, name, password);
    }

    fn join_kept(&mut self, address: &str, name: &str, password: &str) {
        match Client::connect(address, name, password) {
            Ok(client) => {
                self.client = Some(client);
                self.notice = Some("Connecting...".into());
            }
            Err(why) => {
                self.host = None;
                self.notice = Some(why);
            }
        }
    }

    pub fn leave(&mut self) {
        self.client = None;
        self.host = None;
        self.admin = false;
        self.trial = false;
        self.lobby = None;
        self.pending = None;
        self.picked = None;
        self.chat.clear();
        self.notice = None;
    }

    pub fn hosting(&self) -> bool {
        self.host.is_some()
    }

    pub fn ping(&self) -> u32 {
        self.client.as_ref().map_or(0, Client::ping)
    }

    pub fn send(&mut self, message: ClientMsg) {
        if let Some(client) = &mut self.client {
            client.send(&message);
            if let ClientMsg::Pick(tank) = message {
                self.picked = Some((tank, None));
            }
        }
    }

    /// Picks a tank with its setup at once, for a battle that starts right after.
    pub fn pick(&mut self, tank: &str, setup: Setup) {
        self.send(ClientMsg::Pick(tank.to_string()));
        self.send(ClientMsg::Setup(setup.clone()));
        self.picked = self
            .client
            .as_ref()
            .map(|_| (tank.to_string(), Some(setup)));
    }

    /// Whether the player picked this tank, and was not just given it.
    pub fn chose(&self, tank: &str) -> bool {
        self.picked.as_ref().is_some_and(|p| p.0 == tank)
    }

    pub fn send_inputs(&mut self, messages: &[InputMsg]) {
        if let Some(client) = &mut self.client {
            client.send_inputs(messages);
        }
    }
}

/// Tells the server how the tank picked is set up: at once after the pick, and
/// again when a change to it has rested, as a slider changes it every frame.
fn tell_setup(
    time: Res<Time<Real>>,
    setups: Res<Setups>,
    account: Res<Account>,
    mut session: ResMut<Session>,
    mut rest: Local<f32>,
) {
    *rest = if setups.is_changed() {
        0.0
    } else {
        *rest + time.delta_secs()
    };
    let session = session.bypass_change_detection();
    let (Some(client), Some((tank, told))) = (&mut session.client, &mut session.picked) else {
        return;
    };
    if told.is_some() && *rest < 0.2 {
        return;
    }
    let setup = account.allowed(tank, setups.of(tank));
    if told.as_ref() != Some(&setup) {
        client.send(&ClientMsg::Setup(setup.clone()));
        *told = Some(setup);
    }
}

fn flush(mut session: ResMut<Session>) {
    if let Some(client) = &mut session.bypass_change_detection().client {
        client.flush();
    }
}

#[allow(clippy::too_many_arguments)]
fn receive(
    time: Res<Time>,
    mut session: ResMut<Session>,
    mut field: Option<ResMut<Battlefield>>,
    screen: Res<State<Screen>>,
    mut next: ResMut<NextState<Screen>>,
    mut happened: MessageWriter<Happened>,
    mut arrived: MessageWriter<Arrived>,
    mut confirmed: MessageWriter<Confirmed>,
    mut mine: ResMut<Mine>,
) {
    let Some(client) = &mut session.bypass_change_detection().client else {
        if *screen.get() != Screen::Menu {
            next.set(Screen::Menu);
        }
        return;
    };
    let got = match client.update(time.delta()) {
        Ok(got) => got,
        Err(why) => {
            session.leave();
            session.notice = Some(why);
            next.set(Screen::Menu);
            return;
        }
    };
    let Received {
        messages,
        snapshots,
    } = got;
    for message in messages {
        match message {
            ServerMsg::Welcome {
                server,
                name,
                admin,
            } => {
                session.name = name;
                session.server = server;
                session.admin = admin;
                session.notice = None;
                if *screen.get() == Screen::Menu {
                    next.set(Screen::Lobby);
                }
            }
            ServerMsg::Refused(why) => {
                session.leave();
                session.notice = Some(why);
                return;
            }
            ServerMsg::Lobby(lobby) => {
                // The result has been shown: back to choosing a tank.
                if lobby.starts_in.is_some() && *screen.get() == Screen::Battle {
                    next.set(Screen::Lobby);
                }
                session.lobby = Some(lobby);
            }
            ServerMsg::Start(start) => session.pending = Some(start),
            ServerMsg::Events(events) => {
                let you = field.as_ref().and_then(|f| f.you).map(|i| i as u8);
                for event in events {
                    if let Event::Fired {
                        tank,
                        gun,
                        shell,
                        pos,
                        vel,
                        ..
                    } = event
                        && Some(tank) == you
                        && let Some(shown) = mine.confirm(gun)
                    {
                        confirmed.write(Confirmed {
                            shown,
                            shell,
                            pos,
                            vel,
                        });
                    } else {
                        happened.write(Happened(event));
                    }
                }
            }
            ServerMsg::Report(report) => {
                if let Some(field) = &mut field {
                    field.report = Some(report);
                }
            }
            ServerMsg::Over { winner, scores } => {
                if let Some(field) = &mut field {
                    field.over = Some((winner, scores));
                }
            }
            ServerMsg::Chat { from, text } => {
                session.chat.push((from, text));
                if session.chat.len() > 50 {
                    session.chat.remove(0);
                }
            }
        }
    }
    for snapshot in snapshots {
        if let Some(field) = &mut field {
            field.countdown = snapshot.countdown;
            field.time = snapshot.time;
            field.capture = snapshot.capture;
        }
        arrived.write(Arrived(snapshot));
    }
}

/// Loads what a match needs once the server has started one.
fn enter_battle(
    mut session: ResMut<Session>,
    screen: Res<State<Screen>>,
    mut next: ResMut<NextState<Screen>>,
    mut commands: Commands,
) {
    // The last battle has to be cleared away first.
    if session.pending.is_none() || *screen.get() != Screen::Lobby {
        return;
    }
    let Some(start) = session.pending.take() else {
        return;
    };
    let Some(files) = &session.files else { return };
    let map: Result<MapDef, _> = files.map(&start.map);
    let tank = |s: &Seat| {
        // The same tank as on the server, or predictions would fail.
        let tank = files.equip(files.tank(&s.tank)?, &s.setup.upgrades);
        if tank.upgrades != s.setup.upgrades {
            return None;
        }
        let armor = Arc::new(Armor::new(&tank.shape));
        Some((tank, armor))
    };
    let tanks: Option<Vec<_>> = start.roster.iter().map(tank).collect();
    let (Ok(map), Some(tanks)) = (map, tanks) else {
        session.leave();
        session.notice =
            Some("The server uses maps, tanks or upgrades that this game lacks.".into());
        return;
    };
    let you = start.you.map(usize::from);
    commands.insert_resource(Battlefield {
        ground: Arc::new(Ground::new(map)),
        team: you.map_or(0, |i| start.roster[i].team),
        you,
        trial: session.trial,
        tanks,
        countdown: start.rules.countdown as f32,
        time: 0.0,
        capture: [0.0; 2],
        over: None,
        report: None,
        start: *start,
    });
    next.set(Screen::Battle);
}
