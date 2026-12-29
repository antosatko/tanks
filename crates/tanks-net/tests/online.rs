//! A server and its clients talking over the loopback.

use std::{
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    thread,
    time::{Duration, Instant},
};

use tanks_core::{Assets, Rules};
use tanks_net::{
    Client, ClientMsg, InputMsg, LobbyState, MatchStart, Server, ServerConfig, ServerMsg, Snapshot,
};
use tanks_sim::Input;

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
