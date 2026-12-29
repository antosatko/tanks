//! The authoritative simulation of a battle. No engine and no network: the
//! server steps it, the client borrows its parts for prediction.

pub mod armor;
pub mod battle;
pub mod bots;
pub mod combat;
pub mod cover;
pub mod drive;
pub mod felled;
pub mod geom;
pub mod ground;
pub mod gunnery;
pub mod nav;
pub mod record;
mod sprung;
pub mod vehicle;

pub use battle::{Battle, Entry, Event, Hit, Reason, Winner};
pub use felled::{Down, Felled};
pub use ground::Ground;
pub use vehicle::{Input, Vehicle};

/// Steps of the simulation per second.
pub const RATE: u32 = 30;
pub const DT: f32 = 1.0 / RATE as f32;
