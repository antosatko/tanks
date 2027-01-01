//! The rules of a match: everything a server's admin may change.

use serde::{Deserialize, Serialize};

use crate::Tank;

/// Up to this tier, matches are of a single tier unless the rules mix more than usual.
/// Down there one tier more makes a far stronger tank.
const APART: u8 = 3;

#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum BotSkill {
    Easy,
    #[default]
    Normal,
    Hard,
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(default, deny_unknown_fields)]
pub struct Rules {
    /// Maps in the order they are played. Empty plays all of them.
    pub maps: Vec<String>,
    /// The lowest and highest tier ever allowed.
    pub tier_min: u8,
    pub tier_max: u8,
    /// The tier matches are built around; 0 draws one for every match.
    pub tier: u8,
    /// How far from that tier a tank may be. 9 allows everything, and 1 nothing
    /// else in the lowest tiers. No bot is further above the lowest player's tank.
    pub tier_spread: u8,
    /// Whether special tanks may play, for players and bots.
    pub special: bool,
    /// Whether the tanks' upgrades count. How tanks look stays either way.
    pub upgrades: bool,
    /// Tanks per side, 1 to 15.
    pub team_size: u8,
    /// Whether bots take the places no player has.
    pub bots: bool,
    pub bot_skill: BotSkill,
    /// Seconds.
    pub time_limit: u32,
    /// Until the next match starts by itself. 0 leaves it to an admin.
    pub lobby_time: u32,
    pub countdown: u32,
    /// Seconds one tank needs to capture a base; up to three are quicker.
    pub capture_time: u32,
    pub friendly_fire: bool,
    /// Whether tanks drive on springs, with weight and sliding, or the plain way.
    pub sprung: bool,
    /// Whether enemies are hidden until someone on the team sees them.
    pub spotting: bool,
    /// Multiplies all damage and all repair times.
    pub damage_scale: f32,
    pub repair_scale: f32,
    /// Multiplies the damage of ramming; 0 turns it off.
    pub ram_scale: f32,
}

impl Default for Rules {
    fn default() -> Self {
        Self {
            maps: Vec::new(),
            tier_min: 1,
            tier_max: 10,
            tier: 0,
            tier_spread: 1,
            special: false,
            upgrades: true,
            team_size: 7,
            bots: true,
            bot_skill: BotSkill::Normal,
            time_limit: 900,
            lobby_time: 30,
            countdown: 10,
            capture_time: 100,
            friendly_fire: false,
            sprung: true,
            spotting: true,
            damage_scale: 1.0,
            repair_scale: 1.0,
            ram_scale: 1.0,
        }
    }
}

impl Rules {
    /// Those of a test battle: hard bots, ten a side, and every tank as it was built.
    pub fn trial(tier: u8) -> Self {
        Self {
            tier,
            special: false,
            upgrades: false,
            team_size: 10,
            bot_skill: BotSkill::Hard,
            lobby_time: 0,
            ..Self::default()
        }
    }

    /// Brings every value into the range the game can play.
    pub fn sane(mut self) -> Self {
        self.tier_min = self.tier_min.clamp(1, 10);
        self.tier_max = self.tier_max.clamp(self.tier_min, 10);
        if self.tier != 0 {
            self.tier = self.tier.clamp(self.tier_min, self.tier_max);
        }
        self.tier_spread = self.tier_spread.min(9);
        self.team_size = self.team_size.clamp(1, 15);
        self.time_limit = self.time_limit.clamp(60, 3600);
        if self.lobby_time != 0 {
            self.lobby_time = self.lobby_time.clamp(5, 600);
        }
        self.countdown = self.countdown.clamp(0, 60);
        self.capture_time = self.capture_time.clamp(10, 600);
        let scale = |v: f32| {
            if v.is_finite() {
                v.clamp(0.1, 10.0)
            } else {
                1.0
            }
        };
        self.damage_scale = scale(self.damage_scale);
        self.repair_scale = scale(self.repair_scale);
        self.ram_scale = if self.ram_scale == 0.0 {
            0.0
        } else {
            scale(self.ram_scale)
        };
        self
    }

    /// The tiers that may play in a match built around `tier`.
    pub fn tiers(&self, tier: u8) -> std::ops::RangeInclusive<u8> {
        let spread = match self.tier_spread {
            1 if tier <= APART => 0,
            s => s,
        };
        let low = tier.saturating_sub(spread).max(self.tier_min);
        low..=(tier + spread).min(self.tier_max)
    }

    /// Whether a tank may play in a match built around `tier`.
    pub fn allows(&self, tier: u8, tank: &Tank) -> bool {
        self.tiers(tier).contains(&tank.shape.tier) && (self.special || !tank.special)
    }
}
