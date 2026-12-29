//! What the player has done with each tank, kept on this computer: battles, bests
//! and medals. It is only to be proud of; nothing depends on it.

use std::{collections::BTreeMap, fs, path::PathBuf};

use bevy::prelude::*;
use serde::{Deserialize, Serialize};
use tanks_net::{Report, Score};
use tanks_sim::Winner;

use crate::{Screen, Step, args::Args, preferences, session::Battlefield, setups};

pub fn plugin(app: &mut App) {
    // Tests neither depend on what the player has done nor add to it.
    let test = app.world().resource::<Args>().shots.is_some();
    let file = preferences::folder().map(|f| f.join("deeds.json"));
    let deeds = file.filter(|_| !test).map(Deeds::open).unwrap_or_default();
    app.insert_resource(deeds)
        .init_resource::<Latest>()
        .add_systems(OnEnter(Screen::Battle), |mut latest: ResMut<Latest>| {
            *latest = default();
        })
        .add_systems(
            Update,
            reckon.in_set(Step::Look).run_if(in_state(Screen::Battle)),
        );
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Medal {
    Headhunter,
    GreatGun,
    SteelWall,
    EagleEye,
    GiantSlayer,
    Sharpshooter,
    Untouched,
    LastStanding,
}

impl Medal {
    pub fn name(self) -> &'static str {
        match self {
            Self::Headhunter => "Headhunter",
            Self::GreatGun => "Great gun",
            Self::SteelWall => "Steel wall",
            Self::EagleEye => "Eagle eye",
            Self::GiantSlayer => "Giant slayer",
            Self::Sharpshooter => "Sharpshooter",
            Self::Untouched => "Untouched",
            Self::LastStanding => "Last one standing",
        }
    }

    pub fn about(self) -> &'static str {
        match self {
            Self::Headhunter => "Destroyed four enemies or more.",
            Self::GreatGun => {
                "Did more damage than anybody else, and twice the tank's own health or more."
            }
            Self::SteelWall => {
                "Stopped more with its armour than anybody else, and more than the tank's own health."
            }
            Self::EagleEye => {
                "Friends did damage worth the tank's own health to enemies that only it saw."
            }
            Self::GiantSlayer => "Destroyed an enemy two tiers above.",
            Self::Sharpshooter => "Hit with nine of ten shots, and at least eight times.",
            Self::Untouched => "Fought hard and did not lose any health.",
            Self::LastStanding => "Won as the last tank of the team.",
        }
    }
}

/// Battles that the marks on the gun look at, and how many it takes for any.
const RECENT: (usize, usize) = (20, 5);
/// The mean damage, as a share of the tank's health, for one, two and three marks.
const MARKS: [f32; 3] = [0.8, 1.3, 1.9];

/// With one tank.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Deed {
    pub battles: u32,
    pub wins: u32,
    pub survived: u32,
    pub kills: u32,
    pub damage: f64,
    pub best_damage: f32,
    pub best_kills: u32,
    pub best_blocked: f32,
    pub best_spotted: f32,
    pub medals: BTreeMap<Medal, u32>,
    /// The damage in the last battles, as a share of the tank's health.
    recent: Vec<f32>,
}

/// One battle, as far as it counts here.
#[derive(Default)]
struct Feat {
    won: bool,
    alive: bool,
    kills: u32,
    damage: f32,
    blocked: f32,
    spotted: f32,
    hp: f32,
}

impl Deed {
    pub fn marks(&self) -> usize {
        if self.recent.len() < RECENT.1 {
            return 0;
        }
        let mean = self.recent.iter().sum::<f32>() / self.recent.len() as f32;
        MARKS.iter().filter(|m| mean >= **m).count()
    }

    /// Adds a battle, and tells what in it was better than ever.
    fn add(&mut self, f: &Feat, medals: &[Medal]) -> Vec<String> {
        let (first, marks) = (self.battles == 0, self.marks());
        self.battles += 1;
        self.wins += u32::from(f.won);
        self.survived += u32::from(f.alive);
        self.kills += f.kills;
        self.damage += f64::from(f.damage);
        for medal in medals {
            *self.medals.entry(*medal).or_default() += 1;
        }
        let mut news = Vec::new();
        let mut best = |name: &str, old: &mut f32, new: f32| {
            if new > *old {
                *old = new;
                if !first {
                    news.push(format!("most {name} so far: {new:.0}"));
                }
            }
        };
        let mut kills = self.best_kills as f32;
        best("damage", &mut self.best_damage, f.damage);
        best("kills", &mut kills, f.kills as f32);
        best("blocked", &mut self.best_blocked, f.blocked);
        best("spotted", &mut self.best_spotted, f.spotted);
        self.best_kills = kills as u32;
        self.recent.push(f.damage / f.hp.max(1.0));
        if self.recent.len() > RECENT.0 {
            self.recent.remove(0);
        }
        if self.marks() > marks {
            news.push(format!("mark {} on the gun", self.marks()));
        }
        news
    }
}

#[derive(Resource, Clone, Debug, Default)]
pub struct Deeds {
    /// By the tank's id.
    tanks: BTreeMap<String, Deed>,
    file: Option<PathBuf>,
}

impl Deeds {
    pub fn of(&self, tank: &str) -> Option<&Deed> {
        self.tanks.get(tank)
    }

    /// A damaged file is set aside, as that with the setups is.
    fn open(file: PathBuf) -> Self {
        let tanks = match fs::read(&file) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => default(),
            Err(e) => {
                warn!("{} cannot be read: {e}", file.display());
                return default();
            }
            Ok(text) => match serde_json::from_slice(&text) {
                Ok(tanks) => tanks,
                Err(_) if setups::set_aside(&file).is_ok() => default(),
                Err(_) => return default(),
            },
        };
        Self {
            tanks,
            file: Some(file),
        }
    }

    fn save(&self) {
        let Some(file) = &self.file else { return };
        let text = serde_json::to_string_pretty(&self.tanks).unwrap_or_default();
        if let Err(e) = setups::save(file, &text) {
            warn!("{} cannot be written: {e}", file.display());
        }
    }
}

/// What came of the battle that has just ended.
#[derive(Resource, Clone, Debug, Default)]
pub struct Latest {
    pub done: bool,
    pub medals: Vec<Medal>,
    /// What was better than ever before with this tank.
    pub news: Vec<String>,
}

/// `tiers` and `teams` are those of all tanks, in the order of `scores`.
fn earned(
    you: usize,
    won: bool,
    hp: f32,
    scores: &[Score],
    report: &Report,
    tiers: &[u8],
    teams: &[u8],
) -> Vec<Medal> {
    let own = &scores[you];
    let most = |of: fn(&Score) -> f32| scores.iter().all(|s| of(s) <= of(own));
    let above = |i: &u8| {
        tiers
            .get(*i as usize)
            .is_some_and(|t| *t >= tiers[you].saturating_add(2))
    };
    let others = |s: &usize| *s != you && teams[*s] == teams[you];
    let friends: Vec<usize> = (0..scores.len()).filter(others).collect();
    let alone = !friends.is_empty() && friends.iter().all(|f| !scores[*f].alive);
    let all = [
        (Medal::Headhunter, own.kills >= 4),
        (
            Medal::GreatGun,
            own.damage >= hp * 2.0 && most(|s| s.damage),
        ),
        (Medal::SteelWall, own.blocked > hp && most(|s| s.blocked)),
        (Medal::EagleEye, own.spotted >= hp),
        (Medal::GiantSlayer, report.killed.iter().any(above)),
        (
            Medal::Sharpshooter,
            report.hits >= 8 && report.hits * 10 >= report.shots * 9,
        ),
        (
            Medal::Untouched,
            own.alive && report.taken <= 0.0 && own.damage >= hp,
        ),
        (Medal::LastStanding, won && own.alive && alone),
    ];
    all.into_iter().filter(|m| m.1).map(|m| m.0).collect()
}

fn reckon(field: Res<Battlefield>, mut latest: ResMut<Latest>, mut deeds: ResMut<Deeds>) {
    let Some((winner, scores)) = &field.over else {
        return;
    };
    if latest.done {
        return;
    }
    latest.done = true;
    let (Some(you), Some(report)) = (field.you, &field.report) else {
        return;
    };
    let tank = &field.tanks[you].0;
    let won = *winner == Winner::Team(field.team);
    let tiers: Vec<u8> = field.tanks.iter().map(|t| t.0.shape.tier).collect();
    let teams: Vec<u8> = field.start.roster.iter().map(|s| s.team).collect();
    let hp = tank.stock().stats.hp;
    latest.medals = earned(you, won, hp, scores, report, &tiers, &teams);
    let own = &scores[you];
    let feat = Feat {
        won,
        alive: own.alive,
        kills: own.kills,
        damage: own.damage,
        blocked: own.blocked,
        spotted: own.spotted,
        hp,
    };
    let deed = deeds.tanks.entry(tank.shape.id.clone()).or_default();
    latest.news = deed.add(&feat, &latest.medals);
    deeds.save();
}

#[cfg(test)]
mod tests {
    use super::*;

    fn score(damage: f32, alive: bool) -> Score {
        Score {
            damage,
            kills: 0,
            alive,
            blocked: 0.0,
            spotted: 0.0,
        }
    }

    #[test]
    fn medals_are_for_those_who_earn_them() {
        let mut scores = vec![
            score(2500.0, true),
            score(900.0, false),
            score(1500.0, false),
        ];
        let mut report = Report {
            shots: 9,
            hits: 9,
            killed: vec![2],
            ..Report::default()
        };
        let teams = [0, 0, 1];
        let got =
            |s: &[Score], r: &Report, you| earned(you, true, 1000.0, s, r, &[5, 5, 7], &teams);
        let all = got(&scores, &report, 0);
        let wanted = [
            Medal::GreatGun,
            Medal::GiantSlayer,
            Medal::Sharpshooter,
            Medal::Untouched,
            Medal::LastStanding,
        ];
        assert_eq!(all, wanted);
        // Another did more, a friend lives, and a shell got through.
        (scores[2].damage, scores[1].alive, report.taken) = (2600.0, true, 1.0);
        (report.shots, report.killed) = (20, vec![1]);
        assert!(got(&scores, &report, 0).is_empty());
    }

    #[test]
    fn a_tank_keeps_its_bests_and_marks() {
        let mut deed = Deed::default();
        let feat = |damage| Feat {
            damage,
            hp: 1000.0,
            won: true,
            ..Feat::default()
        };
        assert!(deed.add(&feat(1400.0), &[Medal::GreatGun]).is_empty());
        for _ in 0..3 {
            assert!(deed.add(&feat(1400.0), &[]).is_empty());
        }
        assert_eq!(deed.marks(), 0);
        let news = deed.add(&feat(1500.0), &[Medal::GreatGun]);
        assert_eq!(news, ["most damage so far: 1500", "mark 2 on the gun"]);
        assert_eq!((deed.battles, deed.wins), (5, 5));
        assert_eq!(deed.medals[&Medal::GreatGun], 2);
        let text = serde_json::to_string(&deed).unwrap();
        assert_eq!(serde_json::from_str::<Deed>(&text).unwrap(), deed);
    }
}
