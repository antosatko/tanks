//! Playing over a network: what server and clients say to each other, the
//! server that runs matches, and a client's connection to it.

pub mod client;
pub mod config;
mod lobby;
pub mod protocol;
pub mod server;

pub use client::Client;
pub use config::ServerConfig;
pub use protocol::*;
pub use server::{Host, Server};
