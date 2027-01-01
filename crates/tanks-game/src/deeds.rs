//! What the player has done with each tank: battles, bests and medals. It is only
//! to be proud of. The end of a battle is reckoned here, too, with its pay.

use std::collections::BTreeMap;

use bevy::prelude::*;
use serde::{Deserialize, Serialize};
use tanks_core::economy::{Opens, Progress, Work};
use tanks_net::{Report, Score};
use tanks_sim::Winner;

use crate::{
    Screen, Step,
    account::Account,
    history::{History, Past},
    session::{Battlefield, Session},
};

pub fn plugin(app: &mut App) {
    app.init_resource::<Latest>()
        .add_systems(OnEnter(Screen::Battle), board)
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
    Unbreakable,
    Ace,
}

impl Medal {
    /// The hardest first.
    pub const ALL: [Self; 10] = [
        Self::Ace,
        Self::LastStanding,
        Self::Unbreakable,
        Self::Untouched,
        Self::GiantSlayer,
        Self::GreatGun,
        Self::Headhunter,
        Self::SteelWall,
        Self::EagleEye,
        Self::Sharpshooter,
    ];

    /// Experimental tokens that come with it. Bots get a medal that brings any in
    /// one or two of a hundred battles.
    pub fn tokens(self) -> u32 {
        match self {
            Self::Ace => 5,
            Self::LastStanding | Self::Unbreakable | Self::Untouched => 2,
            Self::GiantSlayer | Self::GreatGun | Self::Headhunter => 1,
            Self::SteelWall | Self::EagleEye | Self::Sharpshooter => 0,
        }
    }

    /// Its picture, drawn by `tools/medals.py`.
    pub fn file(self) -> String {
        let id = self.name().to_lowercase().replace(' ', "-");
        format!("medals/{id}.png")
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Headhunter => "Headhunter",
            Self::GreatGun => "Great gun",
            Self::SteelWall => "Steel wall",
            Self::EagleEye => "Eagle eye",
            Self::GiantSlayer => "Giant slayer",
            Self::Sharpshooter => "Sharpshooter",
            Self::Untouched => "Untouched",
            Self::LastStanding => "Last standing",
            Self::Unbreakable => "Unbreakable",
            Self::Ace => "Ace",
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
            Self::Unbreakable => "Stopped twice the tank's own health with its armour, and lived.",
            Self::Ace => "Destroyed six enemies or more.",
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

    /// The experience that its battles must have brought, from before it was noted.
    pub fn guess(&self, hp: f32) -> u32 {
        let battles = f64::from(self.battles);
        let done = self.damage / f64::from(hp.max(1.0)) + 0.25 * f64::from(self.kills);
        let won = 1.0 + 0.5 * f64::from(self.wins) / battles.max(1.0);
        ((60.0 * battles + 220.0 * done) * won).round() as u32
    }

    /// Adds a battle, and tells what in it was better than ever.
    /// `wears` is whether the tank may show marks on its gun.
    fn add(&mut self, f: &Feat, medals: &[Medal], wears: bool) -> Vec<String> {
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
        if wears && self.marks() > marks {
            news.push(format!("mark {} on the gun", self.marks()));
        }
        news
    }
}

/// What came of the battle that has just ended.
#[derive(Resource, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Latest {
    pub done: bool,
    pub medals: Vec<Medal>,
    /// What was better than ever before with this tank.
    pub news: Vec<String>,
    pub experience: u32,
    pub silver: u32,
    pub tokens: u32,
    /// Tokens that the battle cost.
    pub fare: u32,
    /// The tank's experience before and after, and what counts as the whole.
    pub before: u32,
    pub after: u32,
    pub whole: u32,
}

/// A battle in a special tank is paid for when it begins, if the player chose it.
fn board(
    field: Res<Battlefield>,
    session: Res<Session>,
    mut latest: ResMut<Latest>,
    mut account: ResMut<Account>,
) {
    *latest = default();
    if let Some(tank) = field.you.map(|i| &field.seat(i).tank)
        && !field.trial
        && session.chose(tank)
    {
        latest.fare = account.board(tank);
    }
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
        (Medal::Unbreakable, own.alive && own.blocked >= hp * 2.0),
        (Medal::Ace, own.kills >= 6),
    ];
    all.into_iter().filter(|m| m.1).map(|m| m.0).collect()
}

fn reckon(
    field: Res<Battlefield>,
    mut latest: ResMut<Latest>,
    mut account: ResMut<Account>,
    mut history: ResMut<History>,
) {
    let Some((winner, scores)) = &field.over else {
        return;
    };
    if latest.done {
        return;
    }
    latest.done = true;
    if !field.trial {
        pay(&field, *winner, scores, &mut latest, &mut account);
    }
    if field.report.is_some() {
        let past = Past::of(&field, *winner, scores, latest.clone());
        history.add(&account.name, past);
    }
}

fn pay(
    field: &Battlefield,
    winner: Winner,
    scores: &[Score],
    latest: &mut Latest,
    account: &mut Account,
) {
    let (Some(you), Some(report)) = (field.you, &field.report) else {
        return;
    };
    let tank = &field.tanks[you].0;
    let won = winner == Winner::Team(field.team);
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
    let health: f32 = field.tanks.iter().map(|t| t.0.stock().stats.hp).sum();
    let work = Work {
        tier: tank.shape.tier,
        damage: own.damage,
        spotted: own.spotted,
        blocked: own.blocked,
        kills: own.kills,
        health: health / field.tanks.len().max(1) as f32,
        won,
        bots: field.start.rules.bot_skill,
        seconds: field.time,
    };
    let id = &tank.shape.id;
    let sum = work.pay();
    let before = account.progress(id);
    (latest.experience, latest.silver) = (sum.experience, sum.silver);
    latest.tokens = latest.medals.iter().map(|m| m.tokens()).sum();
    (latest.before, latest.whole) = (before.experience, before.whole);
    latest.after = before.experience.saturating_add(sum.experience);
    let wears = Progress {
        experience: latest.after,
        ..before
    };
    let wears = wears.has(Opens::Marks);
    latest.news = account.earn(sum, latest.tokens, id, |deed| {
        deed.add(&feat, &latest.medals, wears)
    });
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
        // Six destroyed, and a wall of a tank.
        let mut best = scores.clone();
        (best[0].kills, best[0].blocked) = (6, 2000.0);
        let hard = [
            Medal::Headhunter,
            Medal::SteelWall,
            Medal::Unbreakable,
            Medal::Ace,
        ];
        let got_ = got(&best, &report, 0);
        assert!(hard.iter().all(|m| got_.contains(m)));
        // Another did more, a friend lives, and a shell got through.
        (scores[2].damage, scores[1].alive, report.taken) = (2600.0, true, 1.0);
        (report.shots, report.killed) = (20, vec![1]);
        assert!(got(&scores, &report, 0).is_empty());
    }

    #[test]
    fn every_medal_has_a_picture() {
        for medal in Medal::ALL {
            let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets/");
            let file = format!("{root}{}", medal.file());
            assert!(std::fs::exists(&file).unwrap(), "{file}");
        }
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
        assert!(deed.add(&feat(1400.0), &[Medal::GreatGun], true).is_empty());
        for _ in 0..3 {
            assert!(deed.add(&feat(1400.0), &[], true).is_empty());
        }
        assert_eq!(deed.marks(), 0);
        let news = deed.add(&feat(1500.0), &[Medal::GreatGun], true);
        assert_eq!(news, ["most damage so far: 1500", "mark 2 on the gun"]);
        assert_eq!((deed.battles, deed.wins), (5, 5));
        assert_eq!(deed.medals[&Medal::GreatGun], 2);
        let text = serde_json::to_string(&deed).unwrap();
        assert_eq!(serde_json::from_str::<Deed>(&text).unwrap(), deed);
    }
}
