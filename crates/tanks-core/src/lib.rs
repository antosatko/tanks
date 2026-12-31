//! Data shared by every crate: the asset formats of `docs/design/formats.md`,
//! read from disk, and the rules of a match.

pub mod economy;
pub mod files;
pub mod map;
pub mod paints;
pub mod rules;
pub mod setup;
pub mod tank;
pub mod tree;
pub mod upgrades;

pub use files::{Assets, LoadError};
pub use map::{BoxDef, GroundKind, Hide, MapDef, ObjectDef, ObjectKind};
pub use rules::{BotSkill, Rules};
pub use setup::{Look, Pattern, Setup};
pub use tank::{Class, GunKind, Layer, ModuleKind, ShellKind, Tank, TankShape, TankStats};
pub use upgrades::Upgrade;
