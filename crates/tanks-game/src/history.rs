//! The last battles of each account, with every shell of the main guns that had to
//! do with the player. They are kept beside the accounts, in a file of their own:
//! if it cannot be read, nothing but these is lost.

use std::{collections::BTreeMap, fs, path::PathBuf};

use bevy::prelude::*;
use serde::{Deserialize, Serialize};
use tanks_net::{Report, Score};
use tanks_sim::Winner;

use crate::{args::Args, deeds::Latest, preferences, session::Battlefield, setups};

/// Battles kept for each account.
const KEPT: usize = 10;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Past {
    pub map: String,
    pub winner: Option<u8>,
    /// How it was won, in words.
    pub why: String,
    pub trial: bool,
    pub seconds: f32,
    /// The player's seat and team.
    pub you: usize,
    pub team: u8,
    pub seats: Vec<Seat>,
    pub scores: Vec<Score>,
    pub report: Report,
    pub latest: Latest,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Seat {
    pub name: String,
    pub team: u8,
    pub tank: String,
    /// They may change the armour.
    pub upgrades: Vec<String>,
}

impl Past {
    /// Only for battles that the player fought in.
    pub fn of(field: &Battlefield, winner: Winner, scores: &[Score], latest: Latest) -> Self {
        let seats = field.start.roster.iter().map(|s| Seat {
            name: s.name.clone(),
            team: s.team,
            tank: s.tank.clone(),
            upgrades: s.setup.upgrades.clone(),
        });
        Self {
            map: field.start.map.clone(),
            winner: match winner {
                Winner::Team(team) => Some(team),
                Winner::Draw => None,
            },
            why: why(field, scores).into(),
            trial: field.trial,
            seconds: field.time,
            you: field.you.unwrap_or(0),
            team: field.team,
            seats: seats.collect(),
            scores: scores.to_vec(),
            report: field.report.as_deref().cloned().unwrap_or_default(),
            latest,
        }
    }
}

/// How a match was won, as far as the players can tell.
pub fn why(field: &Battlefield, scores: &[Score]) -> &'static str {
    let left = |friend: bool| {
        let on = |i: &usize| (field.seat(*i).team == field.team) == friend;
        (0..scores.len()).filter(on).any(|i| scores[i].alive)
    };
    let base = |team: u8| field.capture[team as usize] >= 99.0;
    match (left(true), left(false)) {
        (true, false) => "All enemies are destroyed.",
        (false, true) => "Your whole team is destroyed.",
        (false, false) => "Nobody is left.",
        _ if base(field.team) => "Your team took the enemy base.",
        _ if base(1 - field.team) => "The enemy took your base.",
        _ if field.time >= field.start.rules.time_limit as f32 - 1.0 => "The time is up.",
        _ => "The match was ended.",
    }
}

/// By account, the newest first.
#[derive(Resource, Default)]
pub struct History {
    all: BTreeMap<String, Vec<Past>>,
    file: Option<PathBuf>,
}

pub fn plugin(app: &mut App) {
    let test = app.world().resource::<Args>().shots.is_some();
    let file = preferences::folder().map(|f| f.join("battles.json"));
    app.insert_resource(History::open(file.filter(|_| !test)));
}

impl History {
    fn open(file: Option<PathBuf>) -> Self {
        let text = file.as_ref().and_then(|f| fs::read(f).ok());
        let all = text.map(|t| serde_json::from_slice(&t));
        let all = all.transpose().unwrap_or_else(|e| {
            warn!("The last battles cannot be read: {e}");
            None
        });
        Self {
            all: all.unwrap_or_default(),
            file,
        }
    }

    pub fn of(&self, account: &str) -> &[Past] {
        self.all.get(account).map_or(&[], Vec::as_slice)
    }

    pub fn add(&mut self, account: &str, past: Past) {
        let list = self.all.entry(account.to_string()).or_default();
        list.insert(0, past);
        list.truncate(KEPT);
        self.save();
    }

    pub fn rename(&mut self, old: &str, new: &str) {
        if old != new
            && let Some(list) = self.all.remove(old)
        {
            self.all.insert(new.to_string(), list);
            self.save();
        }
    }

    fn save(&self) {
        let Some(file) = &self.file else { return };
        let text = serde_json::to_string(&self.all).map_err(std::io::Error::other);
        if let Err(e) = text.and_then(|t| setups::save(file, &t)) {
            warn!("{} cannot be written: {e}", file.display());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_last_battles_are_kept() {
        let folder = std::env::temp_dir().join(format!("tanks-history-{}", std::process::id()));
        let file = folder.join("battles.json");
        let past = |seconds| Past {
            map: "fields".into(),
            winner: Some(0),
            why: String::new(),
            trial: false,
            seconds,
            you: 0,
            team: 0,
            seats: Vec::new(),
            scores: Vec::new(),
            report: default(),
            latest: default(),
        };
        let mut history = History::open(Some(file.clone()));
        for i in 0..=KEPT {
            history.add("Ann", past(i as f32));
        }
        history.rename("Ann", "Eve");
        let again = History::open(Some(file));
        assert!(again.of("Ann").is_empty());
        let times: Vec<f32> = again.of("Eve").iter().map(|p| p.seconds).collect();
        assert_eq!(
            (times.len(), times[0], times[KEPT - 1]),
            (KEPT, KEPT as f32, 1.0)
        );
        fs::remove_dir_all(folder).unwrap();
    }
}
