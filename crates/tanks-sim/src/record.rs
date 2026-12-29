//! What each tank did in a battle, kept for balancing: one line of JSON per
//! battle. `tools/records.py` makes tables of them. No player is named.

use std::{
    fs,
    io::Write,
    path::Path,
    time::{SystemTime, UNIX_EPOCH},
};

use serde::Serialize;

use crate::{Battle, Winner};

/// Counted while the battle runs. Shots and hits are the main gun's.
#[derive(Clone, Debug, Default)]
pub struct Log {
    pub shots: u32,
    /// Shells that struck an enemy, and those of them that went through.
    pub hits: u32,
    pub pierced: u32,
    /// The same for what the enemy fired at it.
    pub struck: u32,
    pub holed: u32,
    pub taken: f32,
    /// When it was destroyed, and by whom.
    pub died: Option<f32>,
    pub killer: Option<u8>,
    /// A player and a bot both drove it.
    pub shared: bool,
}

#[derive(Serialize)]
struct Record<'a> {
    /// Seconds since 1970.
    when: u64,
    source: &'a str,
    map: &'a str,
    tier: u8,
    seconds: f32,
    /// Whether it was fought to its end.
    finished: bool,
    winner: Option<u8>,
    by_base: bool,
    skill: tanks_core::BotSkill,
    damage_scale: f32,
    tanks: Vec<TankRecord<'a>>,
}

#[derive(Serialize)]
struct TankRecord<'a> {
    id: &'a str,
    tier: u8,
    /// Changes with its stats or armour, so that old battles can be told apart.
    version: String,
    team: u8,
    upgrades: &'a [String],
    /// "player", "bot", or "both" if they changed over.
    driver: &'a str,
    hp: f32,
    alive: bool,
    /// Seconds it fought.
    lived: f32,
    damage: f32,
    taken: f32,
    kills: u32,
    shots: u32,
    hits: u32,
    pierced: u32,
    struck: u32,
    holed: u32,
    /// The tank that destroyed it.
    killer: Option<&'a str>,
}

/// Of the tank as it comes, whatever upgrades it had. FNV, which stays the same between builds.
fn version(tank: &tanks_core::Tank) -> String {
    let tank = tank.stock();
    let text = format!("{:?}{:?}", tank.stats, tank.shape.armor);
    let mix = |h: u64, b: u8| (h ^ b as u64).wrapping_mul(0x0100_0000_01b3);
    format!(
        "{:08x}",
        text.bytes().fold(0xcbf2_9ce4_8422_2325, mix) as u32
    )
}

/// The battle so far as one line of JSON.
fn line(battle: &Battle, map: &str, tier: u8, source: &str) -> String {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default();
    let round = |x: f32| (x * 10.0).round() / 10.0;
    let id = |i: u8| battle.vehicles[i as usize].tank.shape.id.as_str();
    let winner = match battle.winner {
        Some(Winner::Team(team)) => Some(team),
        _ => None,
    };
    let tanks = battle.vehicles.iter().map(|v| TankRecord {
        id: &v.tank.shape.id,
        tier: v.tank.shape.tier,
        version: version(&v.tank),
        team: v.team,
        upgrades: &v.tank.upgrades,
        driver: match (v.log.shared, v.bot) {
            (true, _) => "both",
            (_, true) => "bot",
            _ => "player",
        },
        hp: v.tank.stats.hp,
        alive: v.alive(),
        lived: round(v.log.died.unwrap_or(battle.time)),
        damage: round(v.damage_done),
        taken: round(v.log.taken),
        kills: v.kills,
        shots: v.log.shots,
        hits: v.log.hits,
        pierced: v.log.pierced,
        struck: v.log.struck,
        holed: v.log.holed,
        killer: v.log.killer.map(id),
    });
    let record = Record {
        when: now.as_secs(),
        source,
        map,
        tier,
        seconds: round(battle.time),
        finished: winner.is_some() || battle.time >= battle.rules.time_limit as f32,
        winner,
        by_base: battle.capture.iter().any(|c| *c >= 100.0),
        skill: battle.rules.bot_skill,
        damage_scale: battle.rules.damage_scale,
        tanks: tanks.collect(),
    };
    serde_json::to_string(&record).expect("a record holds nothing JSON lacks")
}

/// Adds the battle to `<folder>/<source>.jsonl`.
pub fn save(
    battle: &Battle,
    map: &str,
    tier: u8,
    folder: &Path,
    source: &str,
) -> std::io::Result<()> {
    let text = line(battle, map, tier, source) + "\n";
    fs::create_dir_all(folder)?;
    let path = folder.join(format!("{source}.jsonl"));
    // In one write, so that two programs do not mix their lines.
    fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(path)?
        .write_all(text.as_bytes())
}
