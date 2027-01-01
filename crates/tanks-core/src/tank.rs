//! A tank as its two files describe it: the exported shape and the stats.

use std::{collections::BTreeMap, sync::Arc};

use glam::Vec3;
use serde::{Deserialize, Serialize};

use crate::upgrades::Perks;

/// A playable tank: how it is built and how it plays.
#[derive(Clone, Debug)]
pub struct Tank {
    pub shape: TankShape,
    pub stats: TankStats,
    /// Too odd for an ordinary match: plays only where the rules allow it. Its class
    /// and stats are those of any other tank. Listed in `special.json`.
    pub special: bool,
    /// What upgrades change beside the shape and the stats.
    pub perks: Perks,
    /// Ids of the upgrades that made this tank from `stock`.
    pub upgrades: Vec<String>,
    /// The tank as it comes, if this one has upgrades.
    pub stock: Option<Arc<Tank>>,
}

impl Tank {
    pub fn new(shape: TankShape, stats: TankStats, special: bool) -> Self {
        Self {
            shape,
            stats,
            special,
            perks: Perks::default(),
            upgrades: Vec::new(),
            stock: None,
        }
    }

    /// Itself without upgrades.
    pub fn stock(&self) -> &Self {
        self.stock.as_deref().unwrap_or(self)
    }

    /// Whether a gun answers to the first trigger.
    pub fn is_main(&self, gun: usize) -> bool {
        let guns = &self.shape.guns;
        guns[gun].kind == guns[0].kind && guns[gun].caliber == guns[0].caliber
    }

    /// The middle of the guns that `which` picks, by where a gun is or what it has.
    pub fn middle(&self, which: impl Fn(usize) -> bool, at: impl Fn(usize) -> Vec3) -> Vec3 {
        let guns: Vec<Vec3> = (0..self.shape.guns.len())
            .filter(|i| which(*i))
            .map(at)
            .collect();
        guns.iter().sum::<Vec3>() / guns.len().max(1) as f32
    }
}

/// `<id>.json`, written by the exporter.
#[derive(Clone, Debug, Deserialize)]
pub struct TankShape {
    pub id: String,
    pub name: String,
    pub tier: u8,
    pub mass: f32,
    pub bounds: Bounds,
    pub tracks: Tracks,
    #[serde(default)]
    pub turrets: Vec<TurretShape>,
    pub guns: Vec<GunShape>,
    pub armor: Vec<Plates>,
    pub modules: Vec<ModuleBox>,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Bounds {
    pub min: Vec3,
    pub max: Vec3,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Tracks {
    pub gauge: f32,
    pub width: f32,
    pub length: f32,
    /// Metres of the narrowest circle it can drive, if it runs on wheels; 0 for tracks,
    /// which turn on the spot.
    #[serde(default)]
    pub turn: f32,
}

impl Tracks {
    pub fn wheeled(&self) -> bool {
        self.turn > 0.0
    }
}

#[derive(Clone, Debug, Deserialize)]
pub struct TurretShape {
    /// The turret it stands on, or -1 for the hull.
    pub parent: i32,
    pub pos: Vec3,
    /// Limits in degrees; positive turns left.
    pub yaw: [f32; 2],
}

impl TurretShape {
    /// The yaw it starts at, in radians: ahead if it can, else the middle of
    /// what it can reach.
    pub fn rest(&self) -> f32 {
        let [low, high] = self.yaw;
        if low <= 0.0 && high >= 0.0 {
            0.0
        } else {
            ((low + high) / 2.0).to_radians()
        }
    }
}

#[derive(Clone, Debug, Deserialize)]
pub struct GunShape {
    pub turret: i32,
    pub pos: Vec3,
    pub pitch: [f32; 2],
    #[serde(default)]
    pub yaw: [f32; 2],
    pub muzzle: Vec3,
    /// Of rockets, where each tube is from the muzzle if they are far apart, sideways and up.
    #[serde(default)]
    pub tubes: Vec<[f32; 2]>,
    pub caliber: f32,
    pub kind: GunKind,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum GunKind {
    Cannon,
    Lmg,
    Mmg,
    Hmg,
    /// Throws burning fuel, not far.
    Flame,
    Rocket,
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum Layer {
    /// The body: a shell through it hurts the tank.
    Main,
    /// Outside the body: costs a shell penetration only.
    Spaced,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Plates {
    pub node: String,
    pub layer: Layer,
    pub points: Vec<Vec3>,
    /// Three points and the thickness in mm.
    pub tris: Vec<(u32, u32, u32, f32)>,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[serde(rename_all = "kebab-case")]
pub enum ModuleKind {
    Engine,
    Ammo,
    Fuel,
    TurretRing,
    Gun,
    Optics,
    TrackL,
    TrackR,
}

impl ModuleKind {
    pub const ALL: [Self; 8] = [
        Self::Engine,
        Self::Ammo,
        Self::Fuel,
        Self::TurretRing,
        Self::Gun,
        Self::Optics,
        Self::TrackL,
        Self::TrackR,
    ];

    pub fn is_track(self) -> bool {
        matches!(self, Self::TrackL | Self::TrackR)
    }
}

#[derive(Clone, Debug, Deserialize)]
pub struct ModuleBox {
    pub kind: ModuleKind,
    pub node: String,
    pub min: Vec3,
    pub max: Vec3,
}

/// `<id>.stats.json`, written by `tools/balance.py`.
#[derive(Clone, Debug, Deserialize)]
pub struct TankStats {
    pub class: Class,
    pub hp: f32,
    /// km/h.
    pub speed: f32,
    pub reverse: f32,
    /// kW.
    pub power: f32,
    /// Degrees per second.
    pub hull_turn: f32,
    pub turret_turn: f32,
    /// How many times wider the aim is at top speed than at a stand.
    #[serde(default = "usual_moving_spread")]
    pub moving_spread: f32,
    pub view_range: f32,
    pub concealment: Concealment,
    pub guns: Vec<GunStats>,
    pub modules: BTreeMap<ModuleKind, f32>,
}

/// For stats written before this was one of them.
fn usual_moving_spread() -> f32 {
    4.2
}

/// The share of an enemy's view range that hides a tank: 0.3 means it is seen
/// from 70 % of that range.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Concealment {
    pub still: f32,
    pub moving: f32,
    /// For a few seconds after a shot, moving or not.
    pub fired: f32,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum Class {
    Light,
    Medium,
    Heavy,
    Td,
    Spg,
}

#[derive(Clone, Debug, Deserialize)]
pub struct GunStats {
    /// Seconds for the whole cycle, burst included.
    pub reload: f32,
    pub burst: u32,
    pub burst_gap: f32,
    pub aim_time: f32,
    /// Metres of radius at 100 m, fully aimed.
    pub dispersion: f32,
    pub gun_turn: f32,
    pub ammo: u32,
    pub shells: Vec<ShellStats>,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct ShellStats {
    pub kind: ShellKind,
    /// mm at 100 m and at 500 m.
    pub pen: [f32; 2],
    pub damage: f32,
    pub module_damage: f32,
    pub velocity: f32,
    #[serde(default)]
    pub radius: f32,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum ShellKind {
    Ap,
    Apcr,
    Heat,
    He,
    /// Burning fuel. Slopes do not matter to it; its `pen` is the plate behind
    /// which it still does all its harm.
    Flame,
    /// Armour piercing with a filling: it bursts inside, or on what stops it.
    Aphe,
    /// A squash head: high explosive that spreads on the plate before it goes off.
    Hesh,
}
