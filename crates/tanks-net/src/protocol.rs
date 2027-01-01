//! The messages, and how they are packed. Change [`VERSION`] with any of them.

use std::time::Duration;

use glam::{Vec2, Vec3};
use renet::{ChannelConfig, ConnectionConfig, SendType};
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use tanks_core::{Rules, Setup};
use tanks_sim::{
    Battle, Event, Felled, Input, Vehicle, Winner,
    drive::Body,
    record::{Blow, Shot},
    vehicle::Shape,
};

pub const VERSION: u32 = 15;
/// Tells this game's packets from others, and one version's from another's.
pub const PROTOCOL: u64 = 0x7A4E_4B53_0000_0000 | VERSION as u64;
pub const DEFAULT_PORT: u16 = 27020;

/// Channel for what may get lost: inputs and snapshots.
pub(crate) const QUICK: u8 = 0;
/// Channel for what must arrive, in order.
pub(crate) const SURE: u8 = 1;

pub(crate) fn channels() -> ConnectionConfig {
    let of = |channel_id, send_type| ChannelConfig {
        channel_id,
        max_memory_usage_bytes: 4 << 20,
        send_type,
    };
    let list = vec![
        of(QUICK, SendType::Unreliable),
        of(
            SURE,
            SendType::ReliableOrdered {
                resend_time: Duration::from_millis(150),
            },
        ),
    ];
    ConnectionConfig {
        available_bytes_per_tick: 60_000,
        client_channels_config: list.clone(),
        server_channels_config: list,
    }
}

pub(crate) fn pack<T: Serialize>(message: &T) -> Vec<u8> {
    postcard::to_stdvec(message).expect("messages hold nothing postcard cannot pack")
}

pub(crate) fn unpack<T: DeserializeOwned>(bytes: &[u8]) -> Option<T> {
    postcard::from_bytes(bytes).ok()
}

/// The most bytes a server reads as one message of a client.
pub(crate) const LONGEST: usize = 4096;

/// Reads a message from a client, whom nobody needs to trust.
pub(crate) fn unpack_short<T: DeserializeOwned>(bytes: &[u8]) -> Option<T> {
    (bytes.len() <= LONGEST).then(|| unpack(bytes)).flatten()
}

/// From a client, in order.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub enum ClientMsg {
    Hello {
        name: String,
        password: String,
    },
    /// The tank to play next, by id.
    Pick(String),
    /// The look and the upgrades of the tank picked last.
    Setup(Setup),
    /// Before a battle, or after it to leave the result behind.
    Ready(bool),
    Chat(String),
    /// Asks for the rights to change the rules.
    Admin(String),
    /// Admins only, as are the next two.
    SetRules(Rules),
    StartNow,
    EndMatch,
}

/// A client's latest wishes, with a number that the snapshots answer.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct InputMsg {
    pub number: u32,
    pub input: Input,
}

/// To a client, in order.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub enum ServerMsg {
    Welcome {
        server: String,
        name: String,
        admin: bool,
    },
    Refused(String),
    Lobby(LobbyState),
    Start(Box<MatchStart>),
    Events(Vec<Event>),
    Over {
        winner: Winner,
        scores: Vec<Score>,
    },
    /// About the receiver's own tank: when it is destroyed, and at the end.
    Report(Box<Report>),
    Chat {
        from: String,
        text: String,
    },
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct LobbyState {
    pub rules: Rules,
    /// The next map, and the tier drawn for it.
    pub map: String,
    pub tier: u8,
    /// Seconds until the match starts, or none while one is being played. Means nothing
    /// if the rules leave the start to an admin.
    pub starts_in: Option<u32>,
    pub players: Vec<LobbyPlayer>,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct LobbyPlayer {
    pub name: String,
    pub tank: Option<String>,
    pub ready: bool,
    pub admin: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct MatchStart {
    pub map: String,
    pub rules: Rules,
    pub roster: Vec<Seat>,
    /// The receiver's place in the roster, or none for a spectator.
    pub you: Option<u8>,
    /// Objects already flattened when joining late.
    pub crushed: Vec<Felled>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Seat {
    pub name: String,
    pub team: u8,
    pub tank: String,
    /// How it looks, and the upgrades that count in this battle: none where the
    /// rules leave them out. `Assets::equip` makes the tank.
    pub setup: Setup,
    pub bot: bool,
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct Score {
    pub damage: f32,
    pub kills: u32,
    pub alive: bool,
    /// What its armour stopped.
    pub blocked: f32,
    /// What friends did to enemies that only it saw.
    pub spotted: f32,
}

/// What a player learns about the battle of their tank.
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Report {
    /// Shells of the main gun that were fired, struck an enemy, and went through.
    pub shots: u32,
    pub hits: u32,
    pub pierced: u32,
    pub taken: f32,
    /// What struck it, in order.
    pub blows: Vec<Blow>,
    /// What its main guns fired, and what others' struck or hurt it with, in order of time.
    pub shells: Vec<Shot>,
    /// Whom it destroyed.
    pub killed: Vec<u8>,
    pub killer: Option<u8>,
    /// Seconds into the battle.
    pub died: Option<f32>,
}

impl Report {
    pub fn of(battle: &Battle, seat: usize) -> Self {
        let log = &battle.vehicles[seat].log;
        Self {
            shots: log.shots,
            hits: log.hits,
            pierced: log.pierced,
            taken: log.taken,
            blows: log.blows.clone(),
            shells: battle.shots_of(seat),
            killed: log.killed.clone(),
            killer: log.killer,
            died: log.died,
        }
    }
}

/// Where everything is that the receiver may know of.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Snapshot {
    pub tick: u32,
    /// The last of the receiver's inputs that this includes.
    pub number: u32,
    pub countdown: f32,
    pub time: f32,
    pub capture: [f32; 2],
    pub tanks: Vec<TankState>,
    pub you: Option<Own>,
}

/// One tank, in few bytes.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct TankState {
    pub tank: u8,
    pos: [i16; 3],
    yaw: i16,
    up: [i16; 2],
    /// Decimetres per second.
    speed: i16,
    spin: i8,
    turrets: Vec<i16>,
    guns: Vec<(i16, i16)>,
    pub hp: u16,
    pub burning: bool,
    /// Whether the enemy sees it. Only told to its own team.
    pub seen: bool,
}

/// A tank as unpacked from a [`TankState`].
#[derive(Clone, Debug)]
pub struct Pose {
    pub body: Body,
    pub turrets: Vec<f32>,
    pub guns: Vec<(f32, f32)>,
}

/// i16 steps in a metre: maps up to a kilometre across fit.
const GRAIN: f32 = 60.0;
/// Fine enough to show how a tank rocks.
const LEAN: f32 = 2000.0;
const ANGLE: f32 = 32767.0 / std::f32::consts::PI;

impl TankState {
    pub fn new(tank: usize, v: &Vehicle, seen: bool) -> Self {
        let b = &v.body;
        let angle = |a: f32| (a * ANGLE) as i16;
        Self {
            tank: tank as u8,
            pos: (b.pos * GRAIN).to_array().map(|c| c.round() as i16),
            yaw: angle(b.yaw),
            up: [b.up.x, b.up.z].map(|c| (c * LEAN) as i16),
            speed: (b.speed * 10.0) as i16,
            spin: (b.spin * 50.0) as i8,
            turrets: v.turrets.iter().map(|y| angle(*y)).collect(),
            guns: v
                .guns
                .iter()
                .map(|g| (angle(g.yaw), angle(g.pitch)))
                .collect(),
            hp: v.hp.ceil() as u16,
            burning: v.fire > 0.0 && v.alive(),
            seen,
        }
    }

    pub fn pose(&self) -> Pose {
        let angle = |a: i16| a as f32 / ANGLE;
        let up = Vec2::new(self.up[0] as f32, self.up[1] as f32) / LEAN;
        let y = (1.0 - up.length_squared()).max(0.01).sqrt();
        Pose {
            body: Body {
                pos: Vec3::from(self.pos.map(|c| c as f32)) / GRAIN,
                yaw: angle(self.yaw),
                speed: self.speed as f32 / 10.0,
                spin: self.spin as f32 / 50.0,
                up: Vec3::new(up.x, y, up.y).normalize(),
                rise: 0.0,
                slide: 0.0,
                tilt: Vec2::ZERO,
            },
            turrets: self.turrets.iter().map(|y| angle(*y)).collect(),
            guns: self
                .guns
                .iter()
                .map(|(y, p)| (angle(*y), angle(*p)))
                .collect(),
        }
    }
}

/// What only the tank's own player learns: its exact motion, to predict from,
/// and the state of guns and modules.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Own {
    pub tank: u8,
    pub pos: Vec3,
    pub yaw: f32,
    pub speed: f32,
    pub spin: f32,
    pub up: Vec3,
    pub rise: f32,
    pub slide: f32,
    pub tilt: Vec2,
    pub turrets: Vec<f32>,
    /// Seconds since its last shot.
    pub quiet: f32,
    pub guns: Vec<OwnGun>,
    /// In the order of `ModuleKind::ALL`, leaving out those it lacks.
    pub modules: Vec<Shape>,
    /// What it has done in this battle.
    pub sums: Sums,
}

/// A tank's running totals.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Sums {
    pub damage: f32,
    /// What the shells that its armour stopped would have done.
    pub blocked: f32,
    pub kills: u32,
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct OwnGun {
    pub yaw: f32,
    pub pitch: f32,
    /// How many times wider than fully aimed.
    pub bloom: f32,
    pub reload: f32,
    pub ammo: u16,
    /// Rounds left before a gun with a belt or a clip has to load.
    pub belt: u16,
    pub shell: u8,
    /// Radius of the aim at 100 m, in metres.
    pub spread: f32,
}

impl Own {
    pub fn new(tank: usize, v: &Vehicle) -> Self {
        let b = &v.body;
        let guns = v.guns.iter().enumerate().map(|(i, g)| OwnGun {
            yaw: g.yaw,
            pitch: g.pitch,
            bloom: g.bloom,
            reload: g.reload,
            ammo: g.ammo as u16,
            belt: g.burst_left.min(g.ammo) as u16,
            shell: g.shell,
            spread: v.spread(i),
        });
        Self {
            tank: tank as u8,
            pos: b.pos,
            yaw: b.yaw,
            speed: b.speed,
            spin: b.spin,
            up: b.up,
            rise: b.rise,
            slide: b.slide,
            tilt: b.tilt,
            turrets: v.turrets.clone(),
            quiet: v.quiet,
            guns: guns.collect(),
            modules: v.modules.iter().map(|m| m.shape()).collect(),
            sums: Sums {
                damage: v.damage_done,
                blocked: v.log.blocked,
                kills: v.kills,
            },
        }
    }

    /// Puts a vehicle into this state.
    pub fn apply(&self, v: &mut Vehicle) {
        v.body = self.body();
        v.turrets.clone_from(&self.turrets);
        v.quiet = self.quiet;
        (v.damage_done, v.kills) = (self.sums.damage, self.sums.kills);
        v.log.blocked = self.sums.blocked;
        for (g, own) in v.guns.iter_mut().zip(&self.guns) {
            (g.yaw, g.pitch, g.bloom) = (own.yaw, own.pitch, own.bloom);
            (g.reload, g.shell) = (own.reload, own.shell);
            (g.ammo, g.burst_left) = (own.ammo as u32, own.belt as u32);
        }
        for (m, shape) in v.modules.iter_mut().zip(&self.modules) {
            m.broken = *shape == Shape::Broken;
            m.hp = m.full
                * match shape {
                    Shape::Whole => 1.0,
                    Shape::Damaged => 0.3,
                    Shape::Broken => 0.0,
                };
        }
        v.place();
    }

    pub fn body(&self) -> Body {
        let Self {
            pos,
            yaw,
            speed,
            spin,
            up,
            rise,
            slide,
            tilt,
            ..
        } = *self;
        Body {
            pos,
            yaw,
            speed,
            spin,
            up,
            rise,
            slide,
            tilt,
        }
    }
}

#[cfg(test)]
mod tests {
    use renet::{RenetClient, RenetServer};
    use tanks_core::{ModuleKind, ShellKind};
    use tanks_sim::{Hit, record::Strike};

    use super::*;

    /// As many shots as can be told of one tank, each as long as it gets.
    #[test]
    fn a_long_report_gets_through() {
        let shot = Shot {
            shell: u32::MAX,
            time: 600.0,
            by: 200,
            kind: ShellKind::Aphe,
            caliber: 76.2,
            target: Some(201),
            hit: Some(Hit::Pierced),
            damage: 200.0,
            splash: 1.0,
            fatal: true,
            pen: 150.0,
            armor: 90.0,
            far: 300.0,
            modules: ModuleKind::ALL.to_vec(),
            strike: Some(Strike {
                at: Vec3::ONE,
                way: Vec3::ONE,
                turrets: vec![1.0; 3],
                guns: vec![(1.0, 1.0); 8],
            }),
        };
        let report = Report {
            shells: vec![shot; 800],
            ..Report::default()
        };
        let bytes = pack(&ServerMsg::Report(Box::new(report.clone())));
        assert!(bytes.len() < 400_000, "{} bytes", bytes.len());

        let mut server = RenetServer::new(channels());
        let mut client = RenetClient::new(channels());
        client.set_connected();
        server.add_connection(1);
        server.send_message(1, SURE, bytes);
        let step = Duration::from_millis(33);
        let mut got = None;
        for n in 0..90 {
            for (i, p) in server.get_packets_to_send(1).unwrap().iter().enumerate() {
                // Some get lost on the way.
                if (i + n) % 10 != 0 {
                    client.process_packet(p);
                }
            }
            for p in client.get_packets_to_send() {
                server.process_packet_from(&p, 1).unwrap();
            }
            server.update(step);
            client.update(step);
            assert!(server.is_connected(1) && client.is_connected());
            got = client.receive_message(SURE);
            if got.is_some() {
                break;
            }
        }
        let got = got.expect("the report arrives within three seconds");
        let Some(ServerMsg::Report(got)) = unpack(&got) else {
            panic!("not a report");
        };
        assert_eq!(got.shells, report.shells);
    }
}
