//! A server and its clients talking over the loopback.

use std::{
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    thread,
    time::{Duration, Instant},
};

use glam::Vec2;
use tanks_core::{Assets, Look, Rules, Setup, Tank};
use tanks_net::{
    Client, ClientMsg, InputMsg, LobbyState, MatchStart, Own, Server, ServerConfig, ServerMsg,
    Snapshot, Sums,
};
use tanks_sim::{DT, Ground, Input, Vehicle, armor::Armor};

/// A client and what it has been told.
struct Player {
    client: Client,
    lobby: Option<LobbyState>,
    start: Option<Box<MatchStart>>,
    last: Option<Snapshot>,
    admin: bool,
    over: bool,
    number: u32,
    input: Input,
}

impl Player {
    fn join(port: u16, name: &str) -> Self {
        let client = Client::connect(&format!("127.0.0.1:{port}"), name, "").unwrap();
        Self {
            client,
            lobby: None,
            start: None,
            last: None,
            admin: false,
            over: false,
            number: 0,
            input: Input::default(),
        }
    }

    fn update(&mut self) {
        let got = self.client.update(Duration::from_millis(16)).unwrap();
        for m in got.messages {
            match m {
                ServerMsg::Welcome { admin, .. } => self.admin = admin,
                ServerMsg::Lobby(l) => self.lobby = Some(l),
                ServerMsg::Start(s) => self.start = Some(s),
                ServerMsg::Over { .. } => self.over = true,
                ServerMsg::Refused(why) => panic!("{why}"),
                _ => {}
            }
        }
        if let Some(s) = got.snapshots.into_iter().last() {
            self.last = Some(s);
        }
        self.number += 1;
        self.client.send_inputs(&[InputMsg {
            number: self.number,
            input: self.input,
        }]);
        self.client.flush();
    }
}

fn wait(players: &mut [&mut Player], what: &str, done: impl Fn(&[&mut Player]) -> bool) {
    let begun = Instant::now();
    while !done(players) {
        assert!(
            begun.elapsed() < Duration::from_secs(12),
            "waited in vain: {what}"
        );
        players.iter_mut().for_each(|p| p.update());
        thread::sleep(Duration::from_millis(16));
    }
}

#[test]
fn a_match_from_the_lobby_to_its_end() {
    let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
    let assets = Assets::load(root).unwrap();
    let port = 27391;
    let config = ServerConfig {
        port,
        admin_password: "test-admin".into(),
        records: String::new(),
        rules: Rules {
            countdown: 0,
            team_size: 2,
            ..Rules::default()
        },
        ..ServerConfig::default()
    };
    let stop = Arc::new(AtomicBool::new(false));
    let server = Server::new(config, assets, false).unwrap();
    let running = thread::spawn({
        let stop = stop.clone();
        move || server.run(stop)
    });

    let mut a = Player::join(port, "Ann");
    let mut b = Player::join(port, "Ann");
    wait(&mut [&mut a, &mut b], "both in the lobby", |p| {
        p.iter()
            .all(|p| p.lobby.as_ref().is_some_and(|l| l.players.len() == 2))
    });
    let names: Vec<_> = a
        .lobby
        .as_ref()
        .unwrap()
        .players
        .iter()
        .map(|p| p.name.clone())
        .collect();
    assert_ne!(names[0], names[1], "two players share a name");
    assert!(!a.admin && !b.admin);

    // Only an admin changes the rules.
    let rules = Rules {
        tier: 7,
        team_size: 3,
        countdown: 0,
        ..Rules::default()
    };
    b.client.send(&ClientMsg::SetRules(rules.clone()));
    b.client.send(&ClientMsg::StartNow);
    a.client.send(&ClientMsg::Admin("wrong".into()));
    for _ in 0..20 {
        a.update();
        b.update();
        thread::sleep(Duration::from_millis(16));
    }
    assert!(
        !a.admin && a.start.is_none(),
        "a player without rights got their way"
    );
    assert_eq!(a.lobby.as_ref().unwrap().rules.team_size, 2);
    a.client.send(&ClientMsg::Admin("test-admin".into()));
    wait(&mut [&mut a, &mut b], "admin rights", |p| p[0].admin);
    a.client.send(&ClientMsg::SetRules(rules));
    wait(&mut [&mut a, &mut b], "new rules", |p| {
        p[1].lobby
            .as_ref()
            .is_some_and(|l| l.rules.team_size == 3 && l.tier == 7)
    });

    a.client.send(&ClientMsg::Pick("t7-skoda-t-40".into()));
    // Not of an allowed tier, so the server must not take it.
    b.client.send(&ClientMsg::Pick("t1-ah-iv-r1".into()));
    a.client.send(&ClientMsg::StartNow);
    wait(&mut [&mut a, &mut b], "the start", |p| {
        p.iter().all(|p| p.start.is_some())
    });
    let start = a.start.clone().unwrap();
    assert_eq!(start.roster.len(), 6);
    assert_eq!(start.roster.iter().filter(|s| s.bot).count(), 4);
    assert_eq!(
        start.roster[start.you.unwrap() as usize].tank,
        "t7-skoda-t-40"
    );
    assert!(start.roster.iter().all(|s| s.tank != "t1-ah-iv-r1"));

    // Driving works, and the enemy far away is kept secret.
    wait(&mut [&mut a, &mut b], "snapshots", |p| {
        p.iter().all(|p| p.last.is_some())
    });
    let from = a.last.as_ref().unwrap().you.as_ref().unwrap().pos;
    let team = start.roster[start.you.unwrap() as usize].team;
    let secret = |s: &Snapshot| {
        s.tanks
            .iter()
            .all(|t| start.roster[t.tank as usize].team == team)
    };
    assert!(
        secret(a.last.as_ref().unwrap()),
        "enemies are shown before anyone sees them"
    );
    a.input.throttle = 1.0;
    wait(&mut [&mut a, &mut b], "driving 8 m", |p| {
        let you = p[0].last.as_ref().and_then(|s| s.you.as_ref());
        you.is_some_and(|y| y.pos.distance(from) > 8.0)
    });

    // A latecomer takes over a bot.
    let mut c = Player::join(port, "Late");
    wait(&mut [&mut a, &mut b, &mut c], "the latecomer's tank", |p| {
        p[2].start.as_ref().is_some_and(|s| s.you.is_some())
    });

    a.client.send(&ClientMsg::EndMatch);
    wait(&mut [&mut a, &mut b, &mut c], "the end", |p| {
        p.iter().all(|p| p.over)
    });
    stop.store(true, Ordering::Relaxed);
    running.join().unwrap().unwrap();
}

#[test]
fn without_a_clock_only_an_admin_starts() {
    let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
    let port = 27396;
    let config = ServerConfig {
        port,
        records: String::new(),
        rules: Rules {
            lobby_time: 0,
            ..Rules::default()
        },
        ..ServerConfig::default()
    };
    let stop = Arc::new(AtomicBool::new(false));
    let server = Server::new(config, Assets::load(root).unwrap(), true).unwrap();
    let running = thread::spawn({
        let stop = stop.clone();
        move || server.run(stop)
    });
    let mut a = Player::join(port, "Ann");
    wait(&mut [&mut a], "admin rights", |p| p[0].admin);
    // All are ready, which makes a server with a clock start after 3 s.
    a.client.send(&ClientMsg::Ready(true));
    let begun = Instant::now();
    while begun.elapsed() < Duration::from_secs(4) {
        a.update();
        thread::sleep(Duration::from_millis(16));
    }
    assert!(a.lobby.as_ref().unwrap().players[0].ready && a.start.is_none());
    a.client.send(&ClientMsg::StartNow);
    wait(&mut [&mut a], "the start", |p| p[0].start.is_some());
    stop.store(true, Ordering::Relaxed);
    running.join().unwrap().unwrap();
}

/// Runs a server with one player and one bot until the player has a tank.
fn duel(
    port: u16,
    upgrades: bool,
    setup: Setup,
    during: impl FnOnce(&mut Player, &MatchStart, &Assets),
) {
    let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
    let assets = Assets::load(root).unwrap();
    let config = ServerConfig {
        port,
        records: String::new(),
        rules: Rules {
            countdown: 0,
            team_size: 1,
            tier: 7,
            tier_spread: 0,
            upgrades,
            ..Rules::default()
        },
        ..ServerConfig::default()
    };
    let stop = Arc::new(AtomicBool::new(false));
    let server = Server::new(config, assets.clone(), true).unwrap();
    let running = thread::spawn({
        let stop = stop.clone();
        move || server.run(stop)
    });
    let mut a = Player::join(port, "Ann");
    wait(&mut [&mut a], "admin rights", |p| p[0].admin);
    a.client.send(&ClientMsg::Pick("t7-skoda-t-40".into()));
    a.client.send(&ClientMsg::Setup(setup));
    a.client.send(&ClientMsg::StartNow);
    wait(&mut [&mut a], "the first snapshot", |p| {
        p[0].start.is_some() && p[0].last.as_ref().is_some_and(|s| s.you.is_some())
    });
    let start = a.start.clone().unwrap();
    during(&mut a, &start, &assets);
    stop.store(true, Ordering::Relaxed);
    running.join().unwrap().unwrap();
}

fn wild_setup() -> Setup {
    let wanted = [
        "nonsense",
        "rocket-motor",
        "supercharger",
        "supercharger",
        "reversing-gearbox",
        "welded-plates",
        "ready-rack",
        "repair-kit",
    ];
    Setup {
        look: Some(Look {
            dirt: 77.0,
            number: "12345678".into(),
            ..Look::default()
        }),
        upgrades: wanted.map(String::from).to_vec(),
        marks: 9,
    }
}

#[test]
fn the_server_drops_what_does_not_fit_and_the_client_gets_the_same_tank() {
    let mut setup = wild_setup();
    // `Setup::clean` keeps three ids; let the last two be good ones.
    setup.upgrades.drain(1..2);
    duel(27392, true, setup, |a, start, assets| {
        let seat = &start.roster[start.you.unwrap() as usize];
        assert_eq!(seat.setup.upgrades, ["supercharger"]);
        let look = seat.setup.look.as_ref().unwrap();
        assert_eq!((look.dirt, look.number.as_str()), (1.0, "1234"));
        assert_eq!(seat.setup.marks, 3);
        assert!(start.roster.iter().all(|s| !s.bot || s.setup.marks == 0));
        let bot = start.roster.iter().find(|s| s.bot).unwrap();
        assert!(!bot.setup.upgrades.is_empty(), "a bot without upgrades");

        // Full throttle: the client's own reckoning must come to the same place.
        a.input.throttle = 1.0;
        wait(&mut [&mut *a], "driving", |p| {
            let you = p[0].last.as_ref().and_then(|s| s.you.as_ref());
            you.is_some_and(|y| y.speed > 1.0)
        });
        let first = a.last.clone().unwrap();
        wait(&mut [&mut *a], "driving on", |p| {
            p[0].last.as_ref().is_some_and(|s| s.tick > first.tick + 45)
        });
        let last = a.last.clone().unwrap();
        let end = last.you.unwrap().body();
        let ground = Ground::new(assets.map(&start.map).unwrap());
        let stock = assets.tank(&seat.tank).unwrap();
        let reckon = |tank: Arc<Tank>| {
            let armor = Arc::new(Armor::new(&tank.shape));
            let own = first.you.as_ref().unwrap();
            let at = Vec2::new(own.pos.x, own.pos.z);
            let mut v = Vehicle::new(&ground, tank, armor, String::new(), 0, false, at, own.yaw);
            v.sprung = start.rules.sprung;
            own.apply(&mut v);
            v.input = a.input;
            for _ in first.tick..last.tick {
                v.step(&ground, DT);
            }
            (
                v.body.pos.distance(end.pos),
                (v.body.speed - end.speed).abs(),
            )
        };
        let same = reckon(assets.equip(stock, &seat.setup.upgrades));
        let other = reckon(stock.clone());
        assert!(
            same.0 < 0.01 && same.1 < 0.01,
            "client and server differ: {same:?}"
        );
        assert!(other.0 > 0.05, "the upgrade does nothing: {other:?}");
    });
}

#[test]
fn without_the_rule_looks_stay_and_upgrades_do_not() {
    let mut setup = wild_setup();
    setup.upgrades = vec!["welded-plates".into()];
    duel(27393, false, setup, |a, start, assets| {
        assert!(start.roster.iter().all(|s| s.setup.upgrades.is_empty()));
        let me = start.you.unwrap();
        assert!(start.roster[me as usize].setup.look.is_some());
        let tanks = &a.last.as_ref().unwrap().tanks;
        let state = tanks.iter().find(|t| t.tank == me).unwrap();
        let stock = assets.tank("t7-skoda-t-40").unwrap();
        assert_eq!(state.hp as f32, stock.stats.hp);
    });
}

#[test]
fn the_totals_outlast_the_clients_own_reckoning() {
    let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
    let assets = Assets::load(root).unwrap();
    let ground = Ground::new(assets.map(&assets.maps[0]).unwrap());
    let tank = assets.tank("t7-skoda-t-40").unwrap().clone();
    let armor = Arc::new(Armor::new(&tank.shape));
    let fresh = || {
        let (tank, armor) = (tank.clone(), armor.clone());
        Vehicle::new(
            &ground,
            tank,
            armor,
            String::new(),
            0,
            false,
            Vec2::ZERO,
            0.0,
        )
    };
    let mut server = fresh();
    (server.damage_done, server.kills, server.log.blocked) = (812.0, 2, 640.0);
    let mut client = fresh();
    Own::new(0, &server).apply(&mut client);
    client.step(&ground, DT);
    let sums = Sums {
        damage: 812.0,
        blocked: 640.0,
        kills: 2,
    };
    assert_eq!(Own::new(0, &client).sums, sums);
}

#[test]
fn nothing_can_be_changed_in_a_test_battle() {
    let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
    let assets = Assets::load(root).unwrap();
    let odd = assets.tanks.iter().find(|t| t.special).unwrap().clone();
    let port = 27397;
    let rules = Rules::trial(odd.shape.tier);
    let config = ServerConfig {
        port,
        records: String::new(),
        rules: rules.clone(),
        trial: true,
        ..ServerConfig::default()
    };
    let stop = Arc::new(AtomicBool::new(false));
    let server = Server::new(config, assets, true).unwrap();
    let running = thread::spawn({
        let stop = stop.clone();
        move || server.run(stop)
    });
    let mut a = Player::join(port, "Ann");
    wait(&mut [&mut a], "admin rights", |p| p[0].admin);
    a.client.send(&ClientMsg::SetRules(Rules::default()));
    a.client.send(&ClientMsg::Pick(odd.shape.id.clone()));
    a.client.send(&ClientMsg::Setup(wild_setup()));
    a.client.send(&ClientMsg::StartNow);
    wait(&mut [&mut a], "the start", |p| p[0].start.is_some());
    let start = a.start.clone().unwrap();
    assert_eq!((&start.rules, start.roster.len()), (&rules, 20));
    let seat = &start.roster[start.you.unwrap() as usize];
    assert_eq!(
        (&seat.tank, &seat.setup),
        (&odd.shape.id, &Setup::default())
    );
    stop.store(true, Ordering::Relaxed);
    running.join().unwrap().unwrap();
}
