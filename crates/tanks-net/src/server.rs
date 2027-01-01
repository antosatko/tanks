//! The server: takes players in, runs the lobby and the battles, and tells
//! every client what its team can see. It alone decides what happens.

use std::{
    collections::{HashMap, VecDeque},
    net::{SocketAddr, UdpSocket},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    thread::JoinHandle,
    time::{Duration, Instant},
};

use renet::{RenetServer, ServerEvent};
use renet_netcode::{NetcodeServerTransport, ServerAuthentication};
use tanks_core::{Assets, Rules, Setup};
use tanks_sim::{Battle, DT, Event, Winner, geom::Dice, record};

use crate::{
    client::now,
    config::ServerConfig,
    lobby::{self, Pick},
    protocol::*,
};

/// Seconds the result is shown before the next lobby.
const RESULT: f32 = 20.0;
/// Inputs a client may have waiting. More come from cheating or a long hitch.
const QUEUE: usize = 6;
/// Wrong admin passwords before a player is thrown out.
const TRIES: u8 = 5;

struct Player {
    name: String,
    /// Has said the right password.
    joined: bool,
    admin: bool,
    tries: u8,
    pick: Option<String>,
    /// Of the tank picked, made clean.
    setup: Setup,
    ready: bool,
    seat: Option<usize>,
    inputs: VecDeque<InputMsg>,
    /// The fewest inputs left waiting in the last `steps` steps.
    spare: usize,
    steps: u32,
    number: u32,
}

enum Phase {
    Lobby {
        left: f32,
    },
    Battle {
        battle: Box<Battle>,
        start: MatchStart,
        over: Option<f32>,
    },
}

pub struct Server {
    link: RenetServer,
    transport: NetcodeServerTransport,
    config: ServerConfig,
    assets: Assets,
    players: HashMap<u64, Player>,
    phase: Phase,
    map: usize,
    tier: u8,
    tick: u32,
    dice: Dice,
    /// Clients on this machine are admins: the host plays on the server itself.
    host_is_admin: bool,
    log: bool,
}

/// Seconds until a match starts by itself: forever, if that is left to an admin.
fn wait(rules: &Rules) -> f32 {
    match rules.lobby_time {
        0 => f32::INFINITY,
        s => s as f32,
    }
}

impl Server {
    pub fn new(config: ServerConfig, assets: Assets, host_is_admin: bool) -> Result<Self, String> {
        let address = SocketAddr::from(([0, 0, 0, 0], config.port));
        let socket = UdpSocket::bind(address)
            .map_err(|e| format!("Port {} cannot be used: {e}", config.port))?;
        let setup = renet_netcode::ServerConfig {
            current_time: now(),
            max_clients: config.max_players.clamp(1, 64),
            protocol_id: PROTOCOL,
            public_addresses: vec![address],
            authentication: ServerAuthentication::Unsecure,
        };
        let transport = NetcodeServerTransport::new(setup, socket).map_err(|e| e.to_string())?;
        if assets.maps.is_empty() || assets.tanks.is_empty() {
            return Err("There are no maps or no tanks in the assets.".into());
        }
        let left = wait(&config.rules);
        let mut server = Self {
            link: RenetServer::new(channels()),
            transport,
            config,
            assets,
            players: HashMap::new(),
            phase: Phase::Lobby { left },
            map: 0,
            tier: 1,
            tick: 0,
            dice: Dice::new(now().as_nanos() as u64),
            host_is_admin,
            log: !host_is_admin,
        };
        // Not the same map first every time the game is started.
        server.map = server.dice.below(server.assets.maps.len() * 60);
        server.draw_tier();
        Ok(server)
    }

    fn say(&self, text: impl AsRef<str>) {
        if self.log {
            println!("{}", text.as_ref());
        }
    }

    /// Picks the tier of the next match among those that have tanks.
    fn draw_tier(&mut self) {
        let rules = &self.config.rules;
        let has = |t: u8| self.assets.tanks.iter().any(|k| rules.allows(t, k));
        let tiers: Vec<u8> = (rules.tier_min..=rules.tier_max)
            .filter(|t| has(*t))
            .collect();
        self.tier = match rules.tier {
            0 if !tiers.is_empty() => tiers[self.dice.below(tiers.len())],
            0 => rules.tier_min,
            t => t,
        };
    }

    fn map_id(&self) -> String {
        let known = |m: &&String| self.assets.maps.contains(*m);
        let chosen: Vec<&String> = self.config.rules.maps.iter().filter(known).collect();
        if chosen.is_empty() {
            return self.assets.maps[self.map % self.assets.maps.len()].clone();
        }
        chosen[self.map % chosen.len()].clone()
    }

    fn send(&mut self, client: u64, message: &ServerMsg) {
        self.link.send_message(client, SURE, pack(message));
    }

    fn tell_all(&mut self, message: &ServerMsg) {
        let bytes = pack(message);
        let joined: Vec<u64> = self
            .players
            .iter()
            .filter(|(_, p)| p.joined)
            .map(|(id, _)| *id)
            .collect();
        for id in joined {
            self.link.send_message(id, SURE, bytes.clone());
        }
    }

    /// Runs one step of [`DT`] seconds.
    pub fn step(&mut self) -> Result<(), String> {
        let dt = Duration::from_secs_f32(DT);
        self.link.update(dt);
        self.transport
            .update(dt, &mut self.link)
            .map_err(|e| e.to_string())?;
        while let Some(event) = self.link.get_event() {
            match event {
                ServerEvent::ClientConnected { client_id } => {
                    let player = Player {
                        name: String::new(),
                        joined: false,
                        admin: false,
                        tries: 0,
                        pick: None,
                        setup: Setup::default(),
                        ready: false,
                        seat: None,
                        inputs: VecDeque::new(),
                        spare: QUEUE,
                        steps: 0,
                        number: 0,
                    };
                    self.players.insert(client_id, player);
                }
                ServerEvent::ClientDisconnected { client_id, .. } => self.leave(client_id),
            }
        }
        for id in self.link.clients_id() {
            while let Some(bytes) = self.link.receive_message(id, SURE) {
                if let Some(message) = unpack_short(&bytes) {
                    self.hear(id, message);
                }
            }
            while let Some(bytes) = self.link.receive_message(id, QUICK) {
                let Some(p) = self.players.get_mut(&id) else {
                    continue;
                };
                for message in unpack_short::<Vec<InputMsg>>(&bytes).unwrap_or_default() {
                    if p.inputs.back().map_or(p.number, |i| i.number) < message.number {
                        p.inputs.push_back(message);
                    }
                }
            }
        }
        self.tick = self.tick.wrapping_add(1);
        self.play();
        self.transport.send_packets(&mut self.link);
        Ok(())
    }

    fn leave(&mut self, id: u64) {
        let Some(player) = self.players.remove(&id) else {
            return;
        };
        if !player.joined {
            return;
        }
        self.say(format!("{} left", player.name));
        if let (Some(seat), Phase::Battle { battle, .. }) = (player.seat, &mut self.phase) {
            battle.leave(seat);
        }
        self.tell_lobby();
    }

    fn hear(&mut self, id: u64, message: ClientMsg) {
        let Some(player) = self.players.get(&id) else {
            return;
        };
        let (joined, admin, name) = (player.joined, player.admin, player.name.clone());
        if let ClientMsg::Hello { name, password } = message {
            if !joined {
                self.join(id, &name, &password);
            }
            return;
        }
        if !joined {
            return;
        }
        match message {
            ClientMsg::Hello { .. } => {}
            ClientMsg::Pick(tank) => {
                if self.assets.tank(&tank).is_some()
                    && let Some(p) = self.players.get_mut(&id)
                {
                    if p.pick.as_ref() != Some(&tank) {
                        p.setup = Setup::default();
                    }
                    p.pick = Some(tank);
                }
                self.tell_lobby();
            }
            // There a tank is as it was built.
            ClientMsg::Setup(_) if self.config.trial => {}
            ClientMsg::Setup(setup) => {
                if let Some(p) = self.players.get_mut(&id) {
                    p.setup = setup.clean();
                }
            }
            ClientMsg::Ready(ready) => {
                if let Some(p) = self.players.get_mut(&id) {
                    p.ready = ready;
                }
                // Who has seen enough of the result need not wait for the others' time to run out.
                if self.players.values().all(|p| p.ready || !p.joined)
                    && let Phase::Battle {
                        over: Some(left), ..
                    } = &mut self.phase
                {
                    *left = 0.0;
                }
                self.tell_lobby();
            }
            ClientMsg::Chat(text) => {
                let text = tidy(&text, 200);
                if !text.is_empty() {
                    self.tell_all(&ServerMsg::Chat { from: name, text });
                }
            }
            ClientMsg::Admin(password) => self.promote(id, &password),
            ClientMsg::SetRules(rules) if admin && !self.config.trial => {
                self.config.rules = rules.sane();
                self.draw_tier();
                if let Phase::Lobby { left } = &mut self.phase {
                    // A clock turned on or off counts anew.
                    *left = match wait(&self.config.rules) {
                        all if all.is_finite() && left.is_finite() => left.max(10.0),
                        all => all,
                    };
                }
                self.say(format!("{name} changed the rules"));
                self.tell_lobby();
            }
            ClientMsg::StartNow if admin => {
                if let Phase::Lobby { left } = &mut self.phase {
                    *left = 0.0;
                }
            }
            ClientMsg::EndMatch if admin => {
                if let Phase::Battle { battle, .. } = &mut self.phase {
                    battle.winner.get_or_insert(Winner::Draw);
                }
            }
            ClientMsg::SetRules(_) | ClientMsg::StartNow | ClientMsg::EndMatch => {}
        }
    }

    fn join(&mut self, id: u64, name: &str, password: &str) {
        if self.config.password != password {
            self.send(id, &ServerMsg::Refused("The password is wrong.".into()));
            return;
        }
        let mut name = tidy(name, 20);
        if name.is_empty() {
            name = "Player".into();
        }
        let taken = |n: &str| self.players.values().any(|p| p.joined && p.name == n);
        if taken(&name) {
            let free = (2..).map(|i| format!("{name} {i}")).find(|n| !taken(n));
            name = free.unwrap_or(name);
        }
        let local = self
            .transport
            .client_addr(id)
            .is_some_and(|a| a.ip().is_loopback());
        let admin = self.host_is_admin && local;
        self.say(format!("{name} joined"));
        if let Some(p) = self.players.get_mut(&id) {
            (p.name, p.joined, p.admin) = (name.clone(), true, admin);
        }
        self.send(
            id,
            &ServerMsg::Welcome {
                server: self.config.name.clone(),
                name,
                admin,
            },
        );
        self.tell_lobby();
        self.take_over(id);
    }

    /// Someone who joins a battle under way gets a bot's tank.
    fn take_over(&mut self, id: u64) {
        let Phase::Battle {
            battle,
            start,
            over: None,
        } = &mut self.phase
        else {
            return;
        };
        let Some(player) = self.players.get_mut(&id) else {
            return;
        };
        let people = |t: u8| {
            battle
                .vehicles
                .iter()
                .filter(|v| v.team == t && !v.bot)
                .count()
        };
        let fewer = u8::from(people(1) < people(0));
        let free = |v: &tanks_sim::Vehicle| v.bot && v.alive();
        let seat = battle
            .vehicles
            .iter()
            .position(|v| free(v) && v.team == fewer)
            .or_else(|| battle.vehicles.iter().position(free));
        if let Some(seat) = seat {
            battle.set_bot(seat, false);
            battle.vehicles[seat].name = player.name.clone();
            start.roster[seat].name = player.name.clone();
            start.roster[seat].bot = false;
        }
        player.seat = seat;
        let mut start = start.clone();
        start.you = seat.map(|s| s as u8);
        start.crushed = battle.crushed.list.clone();
        self.send(id, &ServerMsg::Start(Box::new(start)));
    }

    fn promote(&mut self, id: u64, password: &str) {
        let right =
            !self.config.admin_password.is_empty() && self.config.admin_password == password;
        let Some(p) = self.players.get_mut(&id) else {
            return;
        };
        if right {
            p.admin = true;
            let name = p.name.clone();
            self.say(format!("{name} is an admin now"));
            self.send(
                id,
                &ServerMsg::Welcome {
                    server: self.config.name.clone(),
                    name,
                    admin: true,
                },
            );
            self.tell_lobby();
            return;
        }
        p.tries += 1;
        if p.tries >= TRIES {
            self.link.disconnect(id);
            return;
        }
        let text = "That is not the admin password.".into();
        self.send(
            id,
            &ServerMsg::Chat {
                from: "Server".into(),
                text,
            },
        );
    }

    fn lobby_state(&self) -> LobbyState {
        let mut players: Vec<LobbyPlayer> = self
            .players
            .values()
            .filter(|p| p.joined)
            .map(|p| LobbyPlayer {
                name: p.name.clone(),
                tank: p.pick.clone(),
                ready: p.ready,
                admin: p.admin,
            })
            .collect();
        players.sort_by(|a, b| a.name.cmp(&b.name));
        LobbyState {
            rules: self.config.rules.clone(),
            map: self.map_id(),
            tier: self.tier,
            starts_in: match &self.phase {
                Phase::Lobby { left } => Some(left.ceil().max(0.0) as u32),
                Phase::Battle { .. } => None,
            },
            players,
        }
    }

    fn tell_lobby(&mut self) {
        let state = self.lobby_state();
        self.tell_all(&ServerMsg::Lobby(state));
    }

    fn play(&mut self) {
        let people = self.players.values().filter(|p| p.joined).count();
        match &mut self.phase {
            Phase::Lobby { left } => {
                if people == 0 {
                    *left = wait(&self.config.rules);
                    return;
                }
                let before = left.ceil();
                *left -= DT;
                let everyone = self.players.values().all(|p| !p.joined || p.ready);
                if everyone && left.is_finite() {
                    *left = left.min(3.0);
                }
                let (left, second) = (*left, left.ceil() != before);
                if left <= 0.0 {
                    self.start();
                } else if second {
                    self.tell_lobby();
                }
            }
            Phase::Battle { .. } if people == 0 => self.back_to_lobby(),
            Phase::Battle { .. } => self.fight(),
        }
    }

    /// Saves what each tank did, unless that has been done.
    fn record(&self) {
        let Phase::Battle {
            battle,
            start,
            over: None,
        } = &self.phase
        else {
            return;
        };
        // Nothing worth knowing happens in the first seconds.
        if self.config.records.is_empty() || battle.time < 20.0 {
            return;
        }
        let folder = std::path::Path::new(&self.config.records);
        let source = if self.host_is_admin { "game" } else { "server" };
        if let Err(e) = record::save(battle, &start.map, self.tier, folder, source) {
            eprintln!("The battle's record could not be saved: {e}");
        }
    }

    fn back_to_lobby(&mut self) {
        self.record();
        self.phase = Phase::Lobby {
            left: wait(&self.config.rules),
        };
        self.map += 1;
        self.draw_tier();
        for p in self.players.values_mut() {
            p.ready = false;
            p.seat = None;
            p.inputs.clear();
        }
        self.tell_lobby();
    }

    fn start(&mut self) {
        let id = self.map_id();
        let map = match self.assets.map(&id) {
            Ok(map) => map,
            Err(e) => {
                eprintln!("{e}");
                self.back_to_lobby();
                return;
            }
        };
        let picks: Vec<Pick> = self
            .players
            .iter()
            .filter(|(_, p)| p.joined)
            .map(|(id, p)| Pick {
                client: *id,
                name: p.name.clone(),
                tank: p.pick.as_ref().and_then(|t| self.assets.tank(t).cloned()),
                setup: p.setup.clone(),
                free: self.config.trial,
            })
            .collect();
        let rules = self.config.rules.clone();
        let (entries, looks, clients) = lobby::teams(
            &rules,
            self.tier,
            &self.assets,
            &map.look,
            &picks,
            &mut self.dice,
        );
        if entries.is_empty() {
            let text = "No tank fits the tiers of this match. An admin has to change them.".into();
            self.tell_all(&ServerMsg::Chat {
                from: "Server".into(),
                text,
            });
            self.back_to_lobby();
            return;
        }
        let roster = entries.iter().zip(looks).map(|(e, (look, marks))| Seat {
            name: e.name.clone(),
            team: e.team,
            tank: e.tank.shape.id.clone(),
            setup: Setup {
                look,
                upgrades: e.tank.upgrades.clone(),
                marks,
            },
            bot: e.bot,
        });
        let start = MatchStart {
            map: id.clone(),
            rules: rules.clone(),
            roster: roster.collect(),
            you: None,
            crushed: Vec::new(),
        };
        self.say(format!(
            "Match on {id}, tier {}, {} tanks",
            self.tier,
            entries.len()
        ));
        let ids: Vec<u64> = picks.iter().map(|p| p.client).collect();
        for id in ids {
            let seat = clients.iter().position(|c| *c == Some(id));
            if let Some(p) = self.players.get_mut(&id) {
                p.seat = seat;
                p.inputs.clear();
                p.number = 0;
            }
            let mine = MatchStart {
                you: seat.map(|s| s as u8),
                ..start.clone()
            };
            self.send(id, &ServerMsg::Start(Box::new(mine)));
        }
        let seed = self.dice.next() as u64;
        let battle = Box::new(Battle::new(map, rules, entries, seed));
        self.phase = Phase::Battle {
            battle,
            start,
            over: None,
        };
    }

    fn fight(&mut self) {
        let Phase::Battle { battle, over, .. } = &mut self.phase else {
            return;
        };
        for p in self.players.values_mut() {
            let Some(seat) = p.seat else { continue };
            // One input per step, so that the client's prediction holds, but
            // never fall far behind.
            while p.inputs.len() > QUEUE {
                p.inputs.pop_front();
            }
            if let Some(mut m) = p.inputs.pop_front() {
                p.spare = p.spare.min(p.inputs.len());
                p.steps += 1;
                if p.steps >= 15 {
                    // What always waits here is only delay. One stays, for the
                    // unevenness of the way.
                    for _ in 1..p.spare {
                        let Some(next) = p.inputs.pop_front() else {
                            break;
                        };
                        let was = m.input;
                        m = next;
                        m.input.fire |= was.fire;
                        m.input.fire_second |= was.fire_second;
                        m.input.reload |= was.reload;
                    }
                    (p.spare, p.steps) = (QUEUE, 0);
                }
                p.number = m.number;
                battle.set_input(seat, m.input);
            }
        }
        battle.step(DT);
        let ends = over.is_none() && battle.winner.is_some();
        if ends {
            self.record();
        }
        let Phase::Battle { battle, over, .. } = &mut self.phase else {
            return;
        };
        let events = battle.take_events();
        let mut done = false;
        let mut result = None;
        if let Some(left) = over {
            *left -= DT;
            done = *left <= 0.0;
        } else if let Some(winner) = battle.winner {
            *over = Some(RESULT);
            self.players.values_mut().for_each(|p| p.ready = false);
            let score = |v: &tanks_sim::Vehicle| Score {
                damage: v.damage_done,
                kills: v.kills,
                alive: v.alive(),
                blocked: v.log.blocked,
                spotted: v.log.spotted,
            };
            let scores = battle.vehicles.iter().map(score).collect();
            result = Some(ServerMsg::Over { winner, scores });
        }

        // What each side may know is the same for all of its players.
        let views: [Vec<TankState>; 2] = [0, 1].map(|team| {
            let known = battle
                .vehicles
                .iter()
                .enumerate()
                .filter(|(i, _)| battle.known(*i, team));
            known
                .map(|(i, v)| TankState::new(i, v, v.team == team && v.seen > 0.0))
                .collect()
        });
        for (id, p) in self.players.iter().filter(|(_, p)| p.joined) {
            let mine = p.seat.map(|s| &battle.vehicles[s]);
            let snapshot = Snapshot {
                tick: self.tick,
                number: p.number,
                countdown: battle.countdown.max(0.0),
                time: battle.time,
                capture: battle.capture,
                tanks: views[mine.map_or(0, |v| v.team as usize)].clone(),
                you: mine.zip(p.seat).map(|(v, s)| Own::new(s, v)),
            };
            self.link.send_message(*id, QUICK, pack(&snapshot));
        }
        let died = |seat: usize| {
            events
                .iter()
                .any(|e| matches!(e, Event::Killed { tank, .. } if *tank as usize == seat))
        };
        let reports: Vec<(u64, Report)> = self
            .players
            .iter()
            .filter(|(_, p)| p.joined)
            .filter_map(|(id, p)| Some((*id, p.seat?)))
            .filter(|(_, seat)| result.is_some() || died(*seat))
            .map(|(id, seat)| (id, Report::of(battle, seat)))
            .collect();
        if !events.is_empty() {
            self.tell_all(&ServerMsg::Events(events));
        }
        for (id, report) in reports {
            self.send(id, &ServerMsg::Report(Box::new(report)));
        }
        if let Some(result) = result {
            self.tell_all(&result);
        }
        if done {
            self.back_to_lobby();
        }
    }

    /// Runs until `stop` is set, keeping pace with the clock.
    pub fn run(mut self, stop: Arc<AtomicBool>) -> Result<(), String> {
        let pace = Duration::from_secs_f32(DT);
        let mut next = Instant::now();
        while !stop.load(Ordering::Relaxed) {
            self.step()?;
            next += pace;
            let now = Instant::now();
            if next > now {
                std::thread::sleep(next - now);
            } else if now - next > Duration::from_millis(500) {
                // Too far behind to catch up: go on from here.
                next = now;
            }
        }
        self.record();
        self.transport.disconnect_all(&mut self.link);
        Ok(())
    }

    pub fn rules(&self) -> &Rules {
        &self.config.rules
    }
}

/// Cuts a player's text to size and takes out what does not print.
fn tidy(text: &str, long: usize) -> String {
    text.trim()
        .chars()
        .filter(|c| !c.is_control())
        .take(long)
        .collect()
}

/// A server on a thread of its own, for hosting from the game. Stops when dropped.
pub struct Host {
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<Result<(), String>>>,
}

impl Host {
    pub fn start(config: ServerConfig, assets: Assets) -> Result<Self, String> {
        let server = Server::new(config, assets, true)?;
        let stop = Arc::new(AtomicBool::new(false));
        let seen = stop.clone();
        let thread = std::thread::Builder::new()
            .name("server".into())
            .spawn(move || server.run(seen))
            .map_err(|e| e.to_string())?;
        Ok(Self {
            stop,
            thread: Some(thread),
        })
    }
}

impl Drop for Host {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}
