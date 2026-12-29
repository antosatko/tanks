//! What each tank did in a battle, kept for balancing: one line of JSON per
//! battle. `tools/records.py` makes tables of them. No player is named.

use std::{
    fs,
    io::Write,
    path::Path,
    time::{SystemTime, UNIX_EPOCH},
};

use glam::Vec3;
use serde::{Deserialize, Serialize};
use tanks_core::ShellKind;

use crate::{Battle, Hit, Winner};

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
    /// What the shells that its armour stopped would have done.
    pub blocked: f32,
    /// The damage friends did to enemies that they did not see and it did.
    pub spotted: f32,
    pub blows: Vec<Blow>,
    /// Whom it destroyed.
    pub killed: Vec<u8>,
}

/// A shell that struck a tank, or a burst of small ones.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Blow {
    pub time: f32,
    pub by: u8,
    pub kind: ShellKind,
    /// In millimetres.
    pub caliber: f32,
    pub hit: Hit,
    /// With what blew up because of it.
    pub damage: f32,
    pub fatal: bool,
    /// Where on the tank, and the way it flew, both as seen from the hull.
    pub at: Vec3,
    pub way: Vec3,
    /// Metres it had flown.
    pub far: f32,
    /// Millimetres it could go through, and those it had to.
    pub pen: f32,
    pub armor: f32,
}

/// Blows kept for each tank.
const BLOWS: usize = 60;
/// Seconds within which small shells count as one burst.
const BURST: f32 = 2.0;

impl Log {
    pub(crate) fn strike(&mut self, blow: Blow) {
        let small = blow.kind == ShellKind::Flame || blow.caliber < 20.0;
        let same = |b: &&mut Blow| {
            (b.by, b.kind, b.caliber) == (blow.by, blow.kind, blow.caliber)
                && blow.time - b.time < BURST
        };
        // Several may fire at once.
        if small && let Some(burst) = self.blows.iter_mut().rev().find(same) {
            let damage = burst.damage;
            // The burst shows where one of its shells went in.
            if blow.hit == Hit::Pierced || burst.hit != Hit::Pierced {
                *burst = blow;
            }
            (burst.time, burst.damage) = (blow.time, damage);
        } else {
            if self.blows.len() >= BLOWS {
                self.blows.remove(0);
            }
            self.blows.push(blow);
        }
    }

    /// Damage right after a blow belongs to it.
    pub(crate) fn suffer(&mut self, time: f32, by: u8, amount: f32, fatal: bool) {
        let its = |b: &&mut Blow| (b.time, b.by) == (time, by);
        if let Some(blow) = self.blows.iter_mut().rev().find(its) {
            blow.damage += amount;
            blow.fatal |= fatal;
        }
    }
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn small_shells_are_one_blow_and_large_ones_are_not() {
        let blow = |time, by, caliber| Blow {
            time,
            by,
            kind: ShellKind::Ap,
            caliber,
            hit: Hit::Pierced,
            damage: 0.0,
            fatal: false,
            at: Vec3::ZERO,
            way: Vec3::NEG_Z,
            far: 100.0,
            pen: 100.0,
            armor: 50.0,
        };
        let mut log = Log::default();
        for (time, by, caliber) in [
            (1.0, 3, 7.9),
            (1.5, 4, 7.9),
            (1.6, 3, 7.9),
            (2.0, 3, 75.0),
            (2.1, 3, 75.0),
        ] {
            log.strike(blow(time, by, caliber));
            log.suffer(time, by, 10.0, false);
        }
        // Fire later on is not the shell's own doing.
        log.suffer(5.0, 3, 99.0, true);
        let got: Vec<_> = log.blows.iter().map(|b| (b.by, b.damage)).collect();
        assert_eq!(got, [(3, 20.0), (4, 10.0), (3, 10.0), (3, 10.0)]);
        assert!(log.blows.iter().all(|b| !b.fatal));
    }
}
