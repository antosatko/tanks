//! The game. Everything is in `crates/`.

// Players need no console window behind the game.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    tanks_game::run();
}
