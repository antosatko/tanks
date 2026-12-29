//! The dedicated server: `tanks-server [settings file]`.

use std::{
    path::PathBuf,
    process::ExitCode,
    sync::{Arc, atomic::AtomicBool},
};

use tanks_core::Assets;
use tanks_net::{Server, ServerConfig};

fn main() -> ExitCode {
    let path = std::env::args_os()
        .nth(1)
        .map_or_else(|| "server.toml".into(), PathBuf::from);
    match run(&path) {
        Ok(()) => ExitCode::SUCCESS,
        Err(why) => {
            eprintln!("{why}");
            ExitCode::FAILURE
        }
    }
}

fn run(path: &std::path::Path) -> Result<(), String> {
    let config = ServerConfig::read(path)?;
    let assets = Assets::load(Assets::folder()).map_err(|e| e.to_string())?;
    println!(
        "{} on UDP port {}: {} tanks, {} maps, settings in {}. Ctrl+C stops it.",
        config.name,
        config.port,
        assets.tanks.len(),
        assets.maps.len(),
        path.display()
    );
    Server::new(config, assets, false)?.run(Arc::new(AtomicBool::new(false)))
}
